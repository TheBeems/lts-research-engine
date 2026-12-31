"""Offline comparisons of observed methods."""
from collections import Counter, defaultdict
from tools.studies import evolution
from lts_research.evaluation import observer_store
from lts_research.skills.desk_skills import OPTIONAL, route_exits, skill_files
from lts_research.config import check, fingerprint


ARMS = ("control", "candidate", "candidate", "control") * 2


def propose(root, scope, problem, primary, fit):
    """The lead supplies suitable optional methods only. No ranking of desk assignments."""
    if not fit or primary not in skill_files.NAMES or primary == "lts-install":
        return {}
    check(all(n in OPTIONAL and n != primary for n in fit), "Choose suitable additional methods.")
    with observer_store.database(root) as db:
        if db is None or observer_store.seen(db, problem):
            return {}
        rows = [r for r in observer_store.load(db, "samples", scope) if r["usable"]]
    baseline = [r for r in rows if not r.get("version") and not r.get("skillTest")]
    if len({r["problem"] for r in baseline}) < 5 or len({r["round"] for r in baseline}) < 2:
        return {}
    counts = Counter(name for r in baseline for name in r.get("skillUses", {}).get("lead", {}))
    choices = []
    for extra in dict.fromkeys(fit):
        version = fingerprint(["skill-test-v1", scope, primary, extra])
        done = sum(r.get("skillTest", {}).get("version") == version for r in rows)
        if done < len(ARMS) and (done or counts[extra] < 3):
            choices.append((not done, counts[extra], extra, version, done))
    if not choices:
        return {}
    _, prior, extra, version, done = min(choices)
    test = dict(version=version, extra=extra, arm=ARMS[done])
    return dict(skillTest=test, priorUses=prior, adjustment=None if test["arm"] == "control"
                else dict(kind="optional-skill", role="lead", skill=extra))


def trial_metrics(rows):
    return dict(evolution.metrics(rows), routeExits=route_exits(r.get("routeExit") for r in rows))


def comparisons(rows):
    """Only matched, unique local roots enter a trial. Archived summaries remain descriptive."""
    groups = defaultdict(list)
    for row in rows:
        if row.get("skillTest") and row["usable"]:
            groups[row["skillTest"]["version"]].append(row)
    result = []
    for version, rows in sorted(groups.items()):
        first = rows[0]
        control, candidate = [trial_metrics([r for r in rows if r["skillTest"]["arm"] == arm])
                             for arm in ("control", "candidate")]
        complete = control["attempts"] == candidate["attempts"] == 4
        delta = {}
        if complete:
            for key in ("reviewed", "perHour", "perMillion"):
                delta[key] = (candidate[key]-control[key]
                              if None not in (candidate[key], control[key]) else None)
        result.append(dict(version=version, route=first["route"], kind=first["kind"],
                           primary=first["skills"]["lead"], extra=first["skillTest"]["extra"],
                           control=control, candidate=candidate, complete=complete,
                           candidateMinusControl=delta, applied=False))
    return result
