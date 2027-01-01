"""Read-through history. No network, training imports, raw report output or re-archiving."""
from collections import Counter
from contextlib import closing
import re

from lts_research.research import agent_models, research_notes
from lts_research.evaluation import desk_observer
from lts_research import project
from lts_research.memory import shared
from lts_research.config import check, fields, parse
from lts_research.ledger import digest

INVALID = (*shared.SAFE, AttributeError, OverflowError)


def archive(root, cfg, coverage, seen, pairs, waits, observers):
    from lts_research.memory.round_bundle import DESK, COLUMNS, validate_wait
    profiles, contributions, stages, methods, roles = (Counter() for _ in range(5))
    with closing(shared.cache(root, cfg)) as db:
        for path, sha, raw in db.execute("SELECT path,sha,data FROM records ORDER BY path"):
            try:
                check(shared.blob_id(raw) == sha, "Wrong blob.")
                row = shared.extract(path, raw)
                obj = parse(raw)
                if obj.get("origin") == "dot-checkpoint-v1":
                    coverage["dotCheckpoints"] += 1
                    continue
                if shared.ENTRY.fullmatch(path):
                    contributions[row["verification"] or "unknown"] += 1
                elif obj.get("mode") != "chat":
                    profiles[row["profile"] or "unknown"] += 1
                elif row["profile"] == "desk":
                    if obj["id"] in seen:
                        coverage["overlap"] += 1
                    else:
                        batch = []
                        for i, entry in enumerate(obj["selection"], 1):
                            fields(entry, COLUMNS, ("record", "receipt", "revision", "observation", "observed", "counterexample"))
                            check(entry["route"] in DESK and type(entry["seconds"]) is int
                                  and 0 <= entry["seconds"] <= 31536000 and
                                  (entry["tokens"] is None or type(entry["tokens"]) is int and entry["tokens"] >= 0)
                                  and all(isinstance(entry[k], str) for k in COLUMNS if k not in
                                          ("tokens", "seconds", "lemma")), "Invalid assignment.")
                            if "observation" in entry:
                                desk_observer.validate_assignment(entry)
                            if "counterexample" in entry:
                                research_notes.validate_counterexample(entry["counterexample"], entry["target"],
                                                                      entry["stage"])
                            result = obj.get("outcomes", {}).get(str(i), {})
                            check(isinstance(result, dict) and all(isinstance(v, str) if k != "points"
                                  else type(v) is int and v >= 0 for k, v in result.items()), "Invalid result.")
                            if entry.get("observed", True) is True:
                                batch.append((entry, result))
                        empty = obj.get("empty", [])
                        for wait in empty:
                            validate_wait(wait)
                        if "observerModel" in obj:
                            agent_models.validate(obj["observerModel"])
                            observers[desk_observer.model_label(obj["observerModel"])] += 1
                        pairs.extend(batch)
                        waits.extend(empty)
                        coverage["importedRounds"] += 1
                else:
                    coverage["chatAttempts"] += 1  # children already represented by selection
                coverage["records"] += 1
            except INVALID:
                coverage["invalid"] += 1
    for _, note in research_notes.entries(root, cfg, native_only=True):
        stages[note["stage"]] += 1
        method = research_notes.technique(note)
        methods[method if re.fullmatch("[a-z -]{1,32}", method) else "other"] += 1
        for name in note["work"]:
            role = "proof_reviewer" if name == "review" else name
            if role in desk_observer.EFFECTS:
                roles[role] += 1
        coverage["reports"] += 1
    return dict(archivedProfiles=profiles, contributionVerification=contributions,
                stages=stages, approaches=methods, reportedRoles=roles)


def statistics(root, permissions):
    if permissions["learning"] == "off" or permissions["storage"] != "vault":
        return {}
    coverage, seen, pairs, waits = Counter(), set(), [], []
    incidents = 0
    observers = Counter()
    for file in sorted(project.local(root, "vault/chat").glob("*.json")):
        if not re.fullmatch("[0-9]{8}-[a-z0-9]{1,24}", file.stem):
            continue
        seen.add(digest(("chat/"+file.stem).encode())[:24])
        try:
            data = parse(project.local(root, "vault/chat/"+file.name).read_bytes())
            pairs.extend(desk_observer.observed(data))
            waits.extend(data.get("empty", []))
            incidents += len(data.get("incidents", {}))
            if "observerModel" in data:
                agent_models.validate(data["observerModel"])
                observers[desk_observer.model_label(data["observerModel"])] += 1
        except INVALID:
            coverage["invalid"] += 1
    history = {}
    try:
        cfg = shared.config(root)
        if cfg and project.local(root, f"vault/shared-{cfg['id']}.sqlite").exists():
            history = archive(root, cfg, coverage, seen, pairs, waits, observers)
    except INVALID:
        coverage["partial"] += 1
    if not coverage and not pairs and not waits and not incidents:
        return {}
    return dict(desk_observer.breakdown(pairs, waits, incidents), coverage=coverage, history=history, observerModels=observers)
