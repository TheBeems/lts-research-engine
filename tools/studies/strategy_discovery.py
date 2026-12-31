"""Private, review-only proposals. No generated instructions or automatic edits."""
from collections import defaultdict
from itertools import combinations

from lts_research.skills import desk_skills, methods

from lts_research.evaluation.strategy_log import ACTIONS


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
