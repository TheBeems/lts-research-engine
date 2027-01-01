"""Build archive material from an existing desk record."""
from contextlib import closing
import sqlite3
from lts_research.memory import shared
from lts_research.research import research_notes
from lts_research import project
from lts_research.research import agent_models
import re
from lts_research.evaluation import desk_observer
from lts_research.config import check, fields, fingerprint
from lts_research.ledger import canonical


DESK = {"next": [], "level-warmup": ["--level", "warmup"],
        **{k: ["--kind", k] for k in ("step", "formalize", "open", "warmup")}}
COLUMNS = ("route", "kind", "target", "source", "topic", "lemma", "seconds", "tokens", "stage", "reason")


def validate_wait(wait):
    if "afterItems" in wait:
        check(type(wait["afterItems"]) is int and wait["afterItems"] >= 0, "Invalid empty request position.")
        fields(wait, ("route", "seconds", "afterItems"))
    else:
        fields(wait, ("route", "seconds"))
    check(wait["route"] in DESK and type(wait["seconds"]) is int and
          0 <= wait["seconds"] <= 31536000, "Invalid empty request.")


def public_binding(key, number, item):
    return fingerprint([key, number, *(item[k] for k in ("route", "kind", "target", "revision", "receipt"))])


def validate(item, *, public_target=None, bundling=False):
    fields(item, COLUMNS, ("report", "revision", "receipt", "observation", "subject"))
    if "subject" in item:
        from lts_research.skills.subjects import SUBJECTS
        check(item["subject"] in SUBJECTS, "Unknown LTS subject.")
    for key in ("route", "kind", "target", "source", "topic", "stage", "reason"):
        value = item[key]
        if key != "target" or value != public_target:
            research_notes.safe(value)
        check(len(value) <= 200 and value.isprintable(), "Use short printable fields.")
    check(item["route"] in DESK and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", item["target"]),
          "Use a desk route and bare problem ID.")
    desk_observer.validate_assignment(item)
    check(item["lemma"] is None or type(item["lemma"]) is bool, "Invalid lemma signal.")
    check(type(item["seconds"]) is int and 0 <= item["seconds"] <= 31536000, "Invalid duration.")
    obs = item.get("observation", {})
    check(sum(obs.get(key, 0) for key in desk_observer.TIMINGS) <= item["seconds"],
          "Screening and incident durations must fit inside the assignment.")
    tokens = item["tokens"]
    check(tokens is None or type(tokens) is int and tokens >= 0, "Unknown usage must be null.")
    if item["stage"] == "skip":
        check(set(item)-{"observation", "subject"} == set(COLUMNS) and "reviewedSha256" not in item.get("observation", {}),
              "A skip only needs a reason.")
        return
    check(item["stage"] in (*research_notes.STAGES, "submitted"), "Unknown stage.")
    check(re.fullmatch("[0-9a-f]{40}", item["revision"]), "Pin the upstream revision.")
    if item["stage"] == "submitted":
        check(len(research_notes.safe(item["receipt"])) <= 300, "Invalid receipt.")
    else:
        check("receipt" not in item, "Unexpected receipt.")
    fields(item["report"], ("summary", "work"), ("counterexample", "witnessContract"))
    if "counterexample" in item["report"]:
        check(item["report"]["counterexample"] is not None and item["route"] != "formalize",
              "Expected a reviewed counterexample.")
    if "witnessContract" in item["report"]:
        check(item["report"]["witnessContract"] is not None, "Missing witness contract.")
    # Bundles validate against the actual immutable checkpoint below.
    if not bundling:
        attachment({}, item)
    if "observation" in item:
        desk_observer.check_review(item)


def attachment(row, item):
    report = item["report"]
    stage = "pending" if item["stage"] == "submitted" else item["stage"]
    return research_notes.build(dict(row, target=row.get("target", item["target"])), report["work"],
                                report["summary"], stage, item["topic"], counterexample=report.get("counterexample"),
                                witness=report.get("witnessContract"))


def bundle(key, data, details):
    """One private proposal, with a separate searchable record for every substantive attempt."""
    rows, selection = [], []
    items = data["items"]
    for index, item in enumerate(items, 1):
        public = data.get("publicTargets", {}).get(str(index))
        if public:
            check(public == public_binding(key, index, item), "Changed public assignment.")
        validate({k: v for k, v in item.items() if k not in ("end", "observed")},
                 public_target=item["target"] if public else None, bundling=True)
        entry = {k: item[k] for k in COLUMNS}
        if "subject" in item:
            entry["subject"] = item["subject"]
        if "receipt" in item:
            entry["receipt"] = item["receipt"]
            entry["revision"] = item["revision"]
        if "snapshot" in data:
            entry["observed"] = bool(data["snapshot"]["diary"]) and item["observed"]
            if details and entry["observed"] and "observation" in item:
                entry["observation"] = item["observation"]
        selection.append(entry)
        if item["stage"] == "skip":
            continue
        target = ("statements/" if item["route"] == "formalize" else "") + item["target"]
        state = dict(id=f"chat/{key}/{index}", start=item["end"]-item["seconds"], end=item["end"],
                     mode="chat", strategy=item["route"], target=target, revision=item["revision"])
        summary = item["report"]["summary"]
        if details and "counterexample" in item["report"]:
            entry["counterexample"] = item["report"]["counterexample"]
        hints = dict(method=summary["approach"], outcome=summary["finding"], failure=summary["gap"],
                     next=summary["next"], lemmas=[summary["lemmas"]])
        row = shared.checkpoint(state, hints, item["tokens"])
        if "subject" in item:
            row["subject"] = item["subject"]
        note = attachment(row, item)
        if details:
            row["research"] = note
        entry["record"] = row["id"]
        rows.append(row)
    total = sum(i["tokens"] for i in items) if all(i["tokens"] is not None for i in items) else None
    snapshot = data.get("snapshot", {})
    end = items[-1]["end"] if items else snapshot["end"]
    start = min((i["end"]-i["seconds"] for i in items), default=end)
    state = dict(id="chat/"+key, start=start, end=end,
                 mode="chat", strategy="desk", target="discovery", revision=None)
    result = shared.checkpoint(state, None, total)
    if details and snapshot.get("diary"):
        result.update(observerDiary=snapshot["diary"], empty=data.get("empty", []), outcomes=snapshot["outcomes"])
        if "observerModel" in data:
            agent_models.validate(data["observerModel"])
            result["observerModel"] = data["observerModel"]
    return dict(result, outcome=f"{len(items)} desk assignments, {len(rows)} attempts",
                selection=selection, attempts=rows)


def queue_archive(root, cfg, row):
    key = row["id"]
    with closing(sqlite3.connect(project.local(root, "vault/sessions.sqlite"))) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS research_sessions(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS archive_queue(id TEXT PRIMARY KEY, repo INTEGER, "
                   "record BLOB, receipt BLOB)")
        raw = canonical(row)
        db.execute("INSERT OR IGNORE INTO archive_queue VALUES(?,?,?,NULL)", (key, cfg["id"], raw))
        check(db.execute("SELECT repo, record FROM archive_queue WHERE id=?", (key,)).fetchone()
              == (cfg["id"], raw), "Conflicting private checkpoint.")
    return key
