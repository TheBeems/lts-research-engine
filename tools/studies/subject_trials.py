"""Offline cohort comparisons on detached subject observations."""
from collections import defaultdict
from fractions import Fraction

from lts_research.config import check, fingerprint
from lts_research.skills.procedures import identifier
from lts_research.memory.subject_vault import report


MIN_SAMPLE = 20
STEP = 5


def compare(base, candidate):
    """Use a fixed control and independent cohorts. Credit lag never counts as failure."""
    if min(len(base), len(candidate)) < MIN_SAMPLE:
        return 0, "insufficient sample"
    if any(r["pending"] or not r["agentSeconds"] for r in base + candidate):
        return 0, "incomplete outcomes"
    def rates(rows):
        seconds = sum(r["agentSeconds"] for r in rows)
        return tuple(Fraction(sum(r[k] for r in rows), seconds)
                     for k in ("verified", "original", "progress"))
    before, after = rates(base), rates(candidate)
    if any(a < b for a, b in zip(after, before)):
        return 0, "restore baseline"
    if after > before:
        return STEP, "improved without measured regression"
    return 0, "no improvement"


def evaluate(rows, experiment):
    """Scope the comparison to a named, versioned, comparable offline experiment."""
    baseline, candidate, cohort = (identifier(experiment[k]) for k in ("baseline", "candidate", "cohort"))
    check(baseline != candidate, "Distinct versions required.")
    groups = defaultdict(lambda: {baseline: [], candidate: []})
    seen, evidence = set(), []
    for row in rows:
        version = row.get("policy")
        if row.get("cohort") != cohort or version not in (baseline, candidate):
            continue
        key = row["subject"]
        unit = (key, row["target"], row["revision"])
        check(unit not in seen, "Repeated assignment in comparison.")
        seen.add(unit)
        evidence.append(fingerprint(row))
        for scope in ((key,), (key, row["route"]), (key, row["route"], row["method"])):
            groups[scope][version].append(row)
    changes, details = {}, []
    for scope, arms in sorted(groups.items()):
        base, trial = arms[baseline], arms[candidate]
        shift, reason = compare(base, trial)
        if len(scope) == 1:
            changes[scope[0]] = shift
        details.append(dict(scope=list(scope), baseline=report(sorted(base, key=lambda r: r["id"])),
                            candidate=report(sorted(trial, key=lambda r: r["id"])),
                            opportunitySharePoints=shift, reason=reason))
    return dict(baseline=baseline, candidate=candidate, cohort=cohort,
                evidence=fingerprint(sorted(evidence)), changes=changes, comparisons=details,
                rollback=dict.fromkeys(changes, 0), advisory=True)
