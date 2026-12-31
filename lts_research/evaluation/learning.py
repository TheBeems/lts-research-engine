"""Observe a frozen choice and project later receipts. Never choose or dispatch a worker."""
from collections import defaultdict
import math

from lts_research.config import WORKERS, check, choice, fields, fingerprint, selections
from lts_research.research.research import card
from lts_research.lts.verification import Outcomes, Scope, positive


def enabled(run):
    p = run["permissions"]
    return p["storage"] == "vault" and p["learning"] in ("observe", "evolve")


def context(run):
    """Exclude profile names and revisions. Keep effective permissions, strategy and roster."""
    return dict(modules=run["moduleDigest"], mode=run["researchMode"], strategy=run["searchStrategy"],
                team=run["teamDigest"], capacity=run["team"]["effectiveLimit"])


def validate_decision(d):
    fields(d, ("experiment", "family", "construction", "root", "objective", "eligible", "arm",
               "forecast", "seen", "policyVersion", "randomized", "tokenCap", "secondsCap",
               "seconds", "allowance", "dependency", "violation", "teamTokens", "scope"))
    for name in ("experiment", "family", "construction", "root", "policyVersion", "dependency"):
        check(isinstance(d[name], str) and d[name].strip(), "Missing study identity.")
    choice(d["objective"], ("root", "reduction"), "objective")
    check(all(positive(d[k]) for k in ("seen", "tokenCap", "secondsCap")), "Invalid caps or time.")
    check(all(type(d[k]) is bool for k in ("violation", "randomized")), "Missing assignment flags.")
    check(type(d["forecast"]) in (int, float) and 0 <= d["forecast"] <= 1, "Invalid forecast.")
    for name in ("seconds", "allowance", "teamTokens"):
        value = d[name]
        check(value is None or type(value) in (int, float) and math.isfinite(value) and value >= 0,
              "Invalid cost.")
    check(d["teamTokens"] is None or type(d["teamTokens"]) is int, "Invalid token count.")
    if d["scope"] is not None:
        Scope(**d["scope"])


def capture(run, item, decision):
    check(enabled(run), "Learning disabled.")
    validate_decision(decision)
    actor = item["actor"]
    role = actor["role"]
    module = "lead" if role == "lead" else WORKERS.get(role)
    skills = run["permissions"]["roles"].get(module, {}).get("skills", [])
    selections(decision["eligible"], skills, "eligible guide")
    choice(decision["arm"], decision["eligible"], "chosen guide")
    usage = item["usage"]
    if decision["teamTokens"] is not None:
        known = sum(usage[k] for k in ("input", "output") if usage[k] is not None)
        check(decision["teamTokens"] >= known, "Missing worker cost.")
    versions = {s: fingerprint(card(s)) for s in sorted(decision["eligible"])}
    cohort = dict(context(run), role=role, model=actor["model"], effort=actor["effort"], versions=versions)
    return dict(v=1, decision=decision, cohort=cohort, profile=run["profileId"],
                revision=run["profileRevision"], choice=decision["arm"])


def repeat_key(item):
    d = item["observation"]["decision"]
    facts = item["facts"]
    return fingerprint([item["target"], d["dependency"], facts["scope"], facts["mechanism"],
                        facts["falsifier"], d["arm"], item["observation"]["cohort"]["versions"][d["arm"]]])


def settle(decision, receipts, cutoff):
    """Only outcomes known by the cutoff count. A stale dependency invalidates the comparison."""
    unknown = dict(verdict="pending", receipt=None, independent=False, liveEdge=False)
    scope = decision["scope"]
    ledger = Outcomes(Scope(**scope)) if scope else None
    failed = False
    edge = (0, False)
    for receipt in receipts:
        fields(receipt, ("at", "dependency", "event"))
        check(positive(receipt["at"]) and receipt["at"] >= decision["seen"], "Receipt predates choice.")
        if receipt["at"] > cutoff:
            continue
        if receipt["dependency"] != decision["dependency"]:
            return unknown
        event = receipt["event"]
        if isinstance(event, dict) and event.get("kind") == "branch":
            if (event.get("scope") == scope and event.get("source") == "lts" and event.get("evidence")
                    and type(event.get("active")) is bool):
                if receipt["at"] > edge[0]:
                    edge = (receipt["at"], event["active"])
                elif receipt["at"] == edge[0] and not event["active"]:
                    edge = (edge[0], False)
        elif event == "no-progress":
            failed = True
        elif ledger:
            ledger.observe(event)
    if not ledger:
        return dict(unknown, verdict="no-progress") if failed else unknown
    result = ledger.explain()
    if result["verdict"] == "rejected" or failed and not result["state"]:
        return dict(unknown, verdict="no-progress")
    if result["verdict"] != "accepted" or failed:
        return unknown
    # Acceptance alone never implies a live reduction or a closed root.
    if decision["objective"] != "reduction" or not scope["path"].startswith("reductions/"):
        return unknown
    state = result["state"]
    return dict(verdict="official-reduction", receipt=state["proof"]["evidence"],
                independent=state.get("independent", {}).get("value") == "checked",
                liveEdge=edge[1] and state.get("merge", {}).get("value") == "merged")


def project(ref, item, receipts, cutoff):
    observation = item["observation"]
    d = observation["decision"]
    check(observation["choice"] == d["arm"], "Changed frozen choice.")
    c = observation["cohort"]
    return dict(d, id=ref, tokens=d["teamTokens"], cohort=fingerprint(c),
                comparison=c, repeat=repeat_key(item), **settle(d, receipts, cutoff))


class Index:
    """In-memory only. One build per cutoff, discard after a permission or evidence change."""
    def __init__(self):
        self.groups = defaultdict(list)

    def add(self, row):
        self.groups[(row["experiment"], row["family"], row["objective"], row["cohort"])].append(row)

    def lookup(self, study):
        return self.groups.get(tuple(study[k] for k in ("experiment", "family", "objective", "cohort")), [])


def export(run, db, study, receipts):
    check(enabled(run), "Learning disabled.")
    check(positive(study["cutoff"]), "Missing cutoff.")
    rows = []
    for ref in db.refs():
        item = db.read(ref)
        observation = item.get("observation")
        if not observation:
            continue
        d = observation["decision"]
        if d["seen"] > study["cutoff"] or d["experiment"] != study["experiment"]:
            continue
        # Reject the complete comparison on drift. Never silently drop a losing arm.
        check(observation == capture(run, item, d) | {"profile":observation["profile"],
              "revision":observation["revision"]}, "Changed permissions or skill versions.")
        check(item["actor"]["teamDigest"] == run["teamDigest"], "Changed team.")
        db.blob(item["artifact"])
        window = study["split"] if d["seen"] <= study["split"] else study["cutoff"]
        history = receipts.get(ref, [])
        row = project(ref, item, history, window)
        if window < study["cutoff"] and settle(d, history, window) != settle(d, history, study["cutoff"]):
            row.update(verdict="pending", receipt=None, independent=False, liveEdge=False)
        rows.append(row)
    return dict(study=study, rows=rows, liveChanges=False, provenance="private-replay")
