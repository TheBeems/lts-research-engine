"""Private, read-only policy comparisons. Never select a runtime or authorize work."""
import re

from tools.studies.adaptive import KIND
from lts_research.memory.archive_remote import HISTORY, oid
from lts_research.config import check, fields, parse
from tools.studies.field_study import GRADES, POLICIES, SOLVED
from lts_research.ledger import canonical, count, digest
from lts_research.evaluation.review_cost import RATE_CARD, estimate
from lts_research.memory.shared import problem

VERSION = "10E.5h.8"
PATH = f"studies/{VERSION}/metrics.json"
ROLES = ("author", "reviewer")
FAMILIES = ("finite", "structural")
INCOMPLETE = ("interrupted", "unstarted")
POLICY = digest(canonical(POLICIES))
METERS = ("input", "cached", "output", "durationMs", "firstCached")
TARGET = re.compile(r"oeis-a[0-9]{6}(?:\.R[1-9][0-9]*\.H[1-9][0-9]*){1,32}")


def paired_order(targets):
    """Alternate the first model within each role after a common primer."""
    check(isinstance(targets, list) and targets and len(targets) % 2 == 0
          and all(isinstance(t, str) and TARGET.fullmatch(t) for t in targets)
          and len(set(targets)) == len(targets), "Expected distinct paired targets.")
    return [(t, a) for i, t in enumerate(targets) for a in ("BE" if i % 2 == 0 else "EB")]


def _hash(value):
    check(isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value), "Expected digest.")
    return value


def _validate(row):
    fields(row, ("study", "pin", "target", "role", "family", "arm", "grade", "turns", *METERS))
    _hash(row["study"])
    _hash(row["pin"])
    check(isinstance(row["target"], str) and TARGET.fullmatch(row["target"])
          and row["role"] in ROLES and row["family"] in FAMILIES
          and row["arm"] in tuple(POLICIES), "Unexpected research scope.")
    grades = GRADES if row["role"] == "author" else ("correct", "incorrect")
    n = count(row["turns"])
    grade = row["grade"]
    if grade in INCOMPLETE:
        check(n == 0 and all(row[k] is None for k in METERS), "Partial totals are not final.")
        return
    check(grade in grades and (n == 2 or (n == 3 and row["arm"] == "E"
                                          and row["role"] == "author")), "Unexpected outcome.")
    check(0 <= count(row["cached"]) <= count(row["input"]) and count(row["output"]) > 0
          and count(row["durationMs"]) > 0 and (row["firstCached"] is None
          or count(row["firstCached"]) <= row["cached"]), "Invalid task totals.")


def historical(vault, refs):
    """Convert reviewed v1 outcomes from an explicitly selected local archive."""
    rows = []
    for ref in refs:
        item = vault.read(ref)
        obs = parse(vault.blob(item["artifact"]))
        actor, target = item["actor"], item["target"]
        arm = obs["arm"]
        check(item["facts"]["brief"] == obs["kind"] == KIND and arm in POLICIES
              and actor["teamDigest"] == POLICY and actor["role"] == "author"
              and actor["worker"] == arm and actor["task"] == target["id"]
              and actor["model"] == POLICIES[arm][0]
              and obs["method"] == {"finite": "enumeration",
                                    "structural": "deduction"}.get(obs["family"]),
              "Incompatible history.")
        levels = actor["effort"].split("/")
        check(tuple(levels) == tuple(POLICIES[arm][1:1+len(levels)]), "Unexpected effort.")
        row = dict(study=obs["study"], pin=digest(canonical(target)), target=target["id"],
                   role="author", family=obs["family"], arm=arm, grade=obs["grade"],
                   turns=len(levels), durationMs=obs["durationMs"], firstCached=None,
                   **item["usage"])
        _validate(row)
        rows.append(row)
    return rows


def _groups(rows):
    check(isinstance(rows, list) and 0 < len(rows) <= 1000, "Invalid study size.")
    groups = {}
    for row in rows:
        _validate(row)
        pair = groups.setdefault((row["role"], problem(row["target"])), {})
        check(row["arm"] not in pair, "Repeated arm for root.")
        if pair:
            other = next(iter(pair.values()))
            check(all(row[k] == other[k] for k in ("study", "pin", "target", "family")),
                  "Unmatched observations.")
        pair[row["arm"]] = row
    return groups


def encode(rows):
    _groups(rows)
    data = canonical(dict(version=VERSION, policy=POLICY, rateCard=RATE_CARD, rows=rows))
    check(len(data) <= 524288, "Oversized study.")
    return data


def read_remote(remote, commit, expected):
    """Require the operator's reviewed commit and payload digest even after branch movement."""
    sha = remote.tree(oid(commit)).get(PATH)
    check(sha is not None, "Missing study.")
    raw = remote.blob(sha)
    check(digest(raw) == _hash(expected), "Changed study.")
    rows = parse(raw)["rows"]
    check(encode(rows) == raw, "Incompatible study.")
    return rows


def propose(remote, parent, rows):
    """Explicit, single-use private archive PR. No overwrite or merge."""
    data = encode(rows)
    check(PATH not in remote.tree(oid(parent)), "Study already archived.")
    return remote.proposal(HISTORY, parent, "archive/role-study-h8",
                           "docs(research): archive paired role metrics", {PATH: data})


def _cost(row, cold):
    cached = row["cached"] - (row["firstCached"] if cold else 0)
    return estimate([dict(row, cached=cached, model=POLICIES[row["arm"]][0])])


def compare(rows, role, *, exclude=None, family=None, cold=False):
    """Only equally metered pairs inform advice. Expose attrition and cache imbalance."""
    check(role in ROLES and (family is None or family in FAMILIES), "Unknown scope.")
    if exclude is not None:
        check(isinstance(exclude, str) and bool(problem(exclude)), "Missing holdout.")
        exclude = problem(exclude)
    stats = {a: dict(valid=0, score=0., credits=0., durationMs=0, warm=0, unknown=0,
                     started=0, interrupted=0, unstarted=0, allValid=0)
             for a in POLICIES}
    pairs = omitted = 0
    for (r, root), pair in _groups(rows).items():
        if r != role or root == exclude or (family and next(iter(pair.values()))["family"] != family):
            continue
        for a, x in pair.items():
            s = stats[a]
            s["started"] += x["grade"] != "unstarted"
            s["unstarted"] += x["grade"] == "unstarted"
            s["interrupted"] += x["grade"] == "interrupted"
            s["allValid"] += x["grade"] in (*SOLVED, "correct")
        if len(pair) < 2 or any(x["grade"] in INCOMPLETE or (cold and x["firstCached"] is None)
                                for x in pair.values()):
            omitted += 1
            continue
        pairs += 1
        costs = {a: _cost(x, cold) for a, x in pair.items()}
        fastest = min(x["durationMs"] for x in pair.values())
        for a, x in pair.items():
            s = stats[a]
            s["credits"] += costs[a]
            s["durationMs"] += x["durationMs"]
            s["warm"] += bool(x["firstCached"])
            s["unknown"] += x["firstCached"] is None
            if x["grade"] in (*SOLVED, "correct"):
                s["valid"] += 1
                s["score"] += 70 + 20*min(costs.values())/costs[a] + 10*fastest/x["durationMs"]
    for s in stats.values():
        s["score"] = round(s["score"]/pairs, 6) if pairs else None
    rank = {a: (s["valid"], s["score"]) for a, s in stats.items()}
    choice = None
    if pairs >= 2 and max(rank.values())[0] and rank["B"] != rank["E"]:
        best = max(rank, key=rank.get)
        if stats[best]["allValid"] == max(s["allValid"] for s in stats.values()):
            choice = best
    return dict(advisory=True, role=role, pairs=pairs, omitted=omitted, cold=cold,
                recommended=choice, stats=stats, rateCard=RATE_CARD)


def verified_outcomes(records, links, weekly_drop=None):
    """Reconcile an independently verified LTS snapshot against exact trial submissions.

    Callers verify the profile, PR and source blob first. Links are the frozen trial
    manifest, not inferred from a similar task or the credited GitHub account.
    """
    check(isinstance(records, list) and isinstance(links, list), "Expected evidence lists.")
    if weekly_drop is not None:
        check(count(weekly_drop) <= 100, "Invalid weekly drop.")
    verified = {}
    seen = set()
    for item in records:
        fields(item, ("target", "pr", "blob", "awarded", "held"))
        target = item["target"]
        check(isinstance(target, str) and target.strip() and target not in seen,
              "Missing or duplicate verified step.")
        seen.add(target)
        check(count(item["pr"]) > 0, "Invalid PR.")
        verified[target, item["pr"], oid(item["blob"])] = (count(item["awarded"]), count(item["held"]))
    matched = []
    submitted = set()
    for link in links:
        fields(link, ("target", "pr", "blob"))
        target = link["target"]
        check(isinstance(target, str) and TARGET.fullmatch(target)
              and target not in submitted and count(link["pr"]) > 0, "Invalid trial submission.")
        submitted.add(target)
        key = (target, link["pr"], oid(link["blob"]))
        if key in verified:
            matched.append(verified[key])
    awarded = sum(x for x, _ in matched)
    return dict(historicalVerified=len(verified)-len(matched),
                historicalAwarded=sum(x for x, _ in verified.values())-awarded,
                historicalHeld=sum(x for _, x in verified.values())-sum(y for _, y in matched),
                submitted=len(links), verified=len(matched), unconfirmed=len(links)-len(matched),
                awarded=awarded, held=sum(y for _, y in matched),
                awardedPerWeeklyPoint=awarded/weekly_drop if matched and weekly_drop else None)
