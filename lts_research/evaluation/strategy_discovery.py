"""Private, review-only proposals. No generated instructions or automatic edits."""
from collections import defaultdict
from itertools import combinations

from lts_research.skills import desk_skills, methods
from lts_research.evaluation import observer_store, strategy_log
from lts_research.config import check, fields, fingerprint, parse

ACTIONS = {"missing-method": "evaluate-new-skill", "unrecorded-method": "document-successful-method",
           "overlap": "test-combination", "split": "review-split", "conflict": "reconcile-guidance",
           "not-applied": "clarify-trigger", "narrow-fit": "refine-conditions", "harm": "review-or-suspend"}


def signal(root, access, sid, payload):
    check(strategy_log.enabled(access), "Private observation unavailable.")
    fields(payload, ("kind", "skills"))
    kind, names = payload["kind"], payload["skills"]
    check(isinstance(kind, str) and kind in ACTIONS and isinstance(names, list)
          and all(isinstance(n, str) and n in methods.registry() for n in names)
          and len(set(names)) == len(names) == (2 if kind in ("conflict", "overlap") else
              0 if kind in ("missing-method", "unrecorded-method") else 1), "Invalid skill signal.")
    with observer_store.database(root, write=True) as db:
        plan = strategy_log.get(db, sid)
        check(plan and strategy_log.current(root, sid.split("/")[1])["closed"], "Close the round first.")
        row = db.execute("SELECT data FROM samples WHERE id=?", (sid,)).fetchone()
        sample = parse(row[0]) if row else {}
        check(strategy_log.usable_sample(sample) and sample.get("methodPlan") == fingerprint(plan["context"]),
              "Only usable, matched observations support discovery.")
        used = {n for uses in sample["skillUses"].values() for n in uses}
        chosen = {n for picks in plan["chosen"]["methods"].values() for n in picks}
        check(set(names) <= (chosen-used if kind == "not-applied" else used | chosen)
              and (kind != "unrecorded-method" or sample["lesson"] == "reviewed"),
              "Signal lacks observed support.")
        entry = dict(kind=kind, skills=sorted(names))
        signals = plan.setdefault("signals", [])
        check(entry not in signals and len(signals) < 8, "Repeated or excessive signal.")
        signals.append(entry)
        strategy_log.save(db, plan)
    return dict(recorded=kind, applied=False)


def proposals(rows):
    groups = defaultdict(dict)
    for row in rows:
        if not row["usable"]:
            continue
        ctx = row["context"]

        def add(kind, skills):
            groups[ctx["domain"], ctx["gap"], kind, tuple(sorted(skills))][row["root"]] = row["session"]

        for entry in row.get("signals", ()):
            add(entry["kind"], entry["skills"])
        for role, picks in row["chosen"]["methods"].items():
            if role not in row["actual"]:
                continue
            used = row["actual"][role]
            for n in set(picks) - set(used):
                if n in methods.registry() and used:
                    add("not-applied", [n])
            optional = sorted(n for n in used if n in desk_skills.OPTIONAL)
            for pair in combinations(optional, 2):
                add("overlap", pair)
        if any(m["decision"] == "SKILL_GAP" for m in row.get("milestones", ())):
            add("missing-method", [])
    out = []
    for (domain, gap, kind, skills), roots in sorted(groups.items()):
        if len(roots) < 3 and kind != "harm":
            continue
        overlap = sorted(n for n, spec in methods.registry().items() if gap in spec["when"] and n not in skills)
        out.append(dict(domain=domain, gap=gap, signal=kind, skills=list(skills), action=ACTIONS[kind],
                        independentRoots=len(roots), examples=list(roots.values())[:3], existingOverlap=overlap,
                        status="review-required", applied=False))
    return dict(proposals=out)
