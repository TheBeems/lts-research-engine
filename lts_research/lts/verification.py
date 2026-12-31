"""Idempotent projection of scoped observations. Local or reader text has no vote."""
from dataclasses import dataclass
import re

from lts_research.config import check, choice, fields, fingerprint

UPSTREAM = "lefttosolve2/open-math-agents"
SOURCES = {"proof": "official_ci", "independent": "reviewer", "merge": "github",
           "attribution": "lts", "points": "lts"}
UNRESOLVED = {"conflict", "unconfirmed", "checker_fault", "infrastructure", "timed_out"}


def positive(value):
    return type(value) is int and value > 0


def valid_path(path):
    return isinstance(path, str) and re.fullmatch(r"(proofs|reductions|statements)/[A-Za-z0-9_.-]+\.lean", path)


@dataclass(frozen=True)
class Scope:
    pr: int
    head: str
    path: str
    repository: str = UPSTREAM

    def __post_init__(self):
        check(self.repository == UPSTREAM and positive(self.pr) and re.fullmatch("[a-f0-9]{40}", self.head)
              and valid_path(self.path),
              "Invalid upstream scope.")


def interpret(event, path):
    if event["status"] in ("queued", "in_progress", "pending", "waiting", "requested"):
        return "pending", None
    if event["status"] != "completed":
        return "unconfirmed", None
    result = event["conclusion"]
    if result in ("skipped", "cancelled", "timed_out"):
        return result, None
    if result in ("startup_failure", "runner_shutdown", "action_required", "stale"):
        return "infrastructure", None
    if result not in ("failure", "success"):
        return "unconfirmed", None
    rows = [r for r in event["files"] if path in [r.get(k) for k in ("path", "file", "filename")]]
    if not rows:
        return "unconfirmed", None
    row = rows[0]
    if len(rows) != 1 or any(row.get(k, path) != path for k in ("path", "file", "filename")):
        return "conflict", None
    verdict = row.get("verdict")
    message = row.get("reason", row.get("diagnostic"))
    check(message is None or isinstance(message, str), "Invalid diagnostic.")
    verdict = {"accepted":"accepted", "rejected":"rejected", "fault":"checker_fault",
               "missing_prerequisite":"missing_prerequisite", "timeout":"timed_out"}.get(verdict, "unconfirmed")
    if verdict == "rejected" and re.search(r"timed? out|timeout|time limit", message or "", re.I):
        verdict = "timed_out"
    if not event.get("batch", False) and ((verdict == "accepted" and result != "success")
                                          or (verdict == "rejected" and result == "success")):
        verdict = "conflict"
    return verdict, message


class Outcomes:
    """One exact file and head. Only adapters establish provenance. Replay is hypothetical."""
    def __init__(self, scope, reader=None, author=None, reviewer=None):
        self.scope = scope
        self.reader = reader
        if reader:
            check(author and reviewer and len({reader, author, reviewer}) == 3, "Separate CI reader required.")
        self.latest = {}
        self.sent = set()
        self.events = []

    def observe(self, event):
        kind = event["kind"]
        if (kind not in SOURCES or event.get("source") != SOURCES[kind]
                or event["scope"] != vars(self.scope)):
            return None
        check(isinstance(event["evidence"], str) and event["evidence"].strip(), "Missing evidence.")
        if kind == "proof":
            run, attempt = event["run"], event["attempt"]
            check(positive(run) and positive(attempt), "Missing official attempt.")
            value, message = interpret(event, self.scope.path)
            order = (run, attempt, int(event["status"] == "completed"),
                     int(event["status"] == "completed" and bool(event["files"])))
            note = dict(value=value, diagnostic=message, run=run, attempt=attempt, evidence=event["evidence"])
        else:
            check(positive(event["sequence"]), "Missing sequence.")
            order = (event["sequence"],)
            value = event["value"]
            if kind == "points":
                check(value is None or type(value) is int and value >= 0, "Invalid award.")
            else:
                choice(value, {"independent": ("checked", "withdrawn"), "merge": ("merged", "reverted"),
                               "attribution": ("credited", "withdrawn")}[kind], kind)
            note = dict(value=value, evidence=event["evidence"])
        old = self.latest.get(kind)
        if old:
            if order < old[0] or order == old[0] and (note == old[1] or old[1]["value"] == "conflict"):
                return None
            if order == old[0]:
                note = dict(note, value="conflict", diagnostic=None)
        self.latest[kind] = (order, note)
        self.events.append(dict(kind=kind, **note))
        if (kind != "proof" or not self.reader or note["value"] in ("pending", "skipped", "cancelled")
                or note["value"] not in UNRESOLVED and not note["diagnostic"]):
            return None
        brief = dict(role="ci_reader", scope=vars(self.scope), **note)
        key = fingerprint(brief)
        if key in self.sent:
            return None
        self.sent.add(key)
        return brief

    def explain(self):
        state = {k: v[1] for k, v in self.latest.items()}
        verdict = state.get("proof", {}).get("value", "unconfirmed")
        return dict(scope=vars(self.scope), state=state, verdict=verdict,
                    acceptedFiles=int(verdict == "accepted"), rootClosure="unconfirmed",
                    interpretation="unresolved" if verdict in UNRESOLVED else "none")


def replay(document, **roles):
    fields(document, ("scope", "events"))
    ledger = Outcomes(Scope(**document["scope"]), **roles)
    briefs = [b for e in document["events"] if (b := ledger.observe(e))]
    return dict(ledger.explain(), provenance="offline-replay", briefs=briefs, events=len(ledger.events))


def backoff(unchanged):
    check(type(unchanged) is int and unchanged >= 0, "Invalid poll count.")
    return min(300, 15 * (2 ** min(unchanged, 5)))
