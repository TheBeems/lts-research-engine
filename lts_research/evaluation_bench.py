"""S10. Frozen per-trial and aggregate costs for exact canonical UTF-8 messages, o200k_base."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from .benchmark import distribution
from .config import fingerprint
from .evaluation import ARMS, BUDGET, SKILL, TEAMS, paired, settings
from .evaluation_timing import resources, shortlists
from .holdout import COUNT, FAMILIES, SEED, snapshot
from .ledger import require
from .store import Store

LIMITS = {"cold": (2000, 20), "warm": (100, 100)}
AUDIT = {
    "sha256": "98f733a9bbc7c3918c255948c378ecf139085aafd2ae731fa4a408ed10ba8175",
    "tokens": {
        "solo.full.lead.schema": 4020,
        "solo.full.lead.output": 11461,
        "solo.full.lead.input": 76588,
        "solo.full.lead.discarded": 13830,
        "solo.full.lead.discardedOutput": 55,
        "solo.full.lead.handoff": 152178,
        "solo.adaptive.lead.schema": 4020,
        "solo.adaptive.lead.output": 11791,
        "solo.adaptive.lead.input": 45171,
        "solo.adaptive.lead.expansion": 8709,
        "solo.adaptive.lead.discarded": 3062,
        "solo.adaptive.lead.discardedOutput": 55,
        "solo.adaptive.lead.handoff": 23050,
        "balanced.adaptive.wiki_scout.schema": 4020,
        "balanced.adaptive.wiki_scout.output": 2041,
        "balanced.adaptive.wiki_scout.input": 12560,
        "balanced.adaptive.wiki_scout.expansion": 8709,
        "balanced.adaptive.lead.input": 19932,
        "balanced.adaptive.proof_reviewer.input": 4405,
        "balanced.adaptive.proof_reviewer.schema": 2310,
        "balanced.adaptive.proof_reviewer.output": 480,
        "balanced.adaptive.wiki_scout.discarded": 1896,
        "balanced.adaptive.wiki_scout.discardedOutput": 25,
        "balanced.adaptive.reducer.discarded": 1906,
        "balanced.adaptive.reducer.discardedOutput": 30,
        "balanced.adaptive.reducer.handoff": 5755,
        "balanced.adaptive.reducer.input": 15451,
        "balanced.adaptive.reducer.output": 1561,
        "balanced.adaptive.lean_formalizer.handoff": 5785,
        "balanced.adaptive.lean_formalizer.input": 2820,
        "balanced.adaptive.lean_formalizer.output": 1591,
        "balanced.adaptive.search_engineer.handoff": 5755,
        "balanced.adaptive.search_engineer.input": 6180,
        "balanced.adaptive.search_engineer.output": 1561,
        "balanced.adaptive.lead.handoff": 5755,
        "balanced.adaptive.lead.output": 5037,
        "balanced.adaptive.proof_reviewer.handoff": 5874,
        "balanced.adaptive.ci_reader.handoff": 2940,
        "balanced.adaptive.ci_reader.output": 1350,
        "balanced.full.wiki_scout.schema": 4020,
        "balanced.full.wiki_scout.output": 1711,
        "balanced.full.wiki_scout.input": 43977,
        "balanced.full.lead.input": 19932,
        "balanced.full.proof_reviewer.input": 4405,
        "balanced.full.proof_reviewer.schema": 2310,
        "balanced.full.proof_reviewer.output": 480,
        "balanced.full.wiki_scout.discarded": 7280,
        "balanced.full.wiki_scout.discardedOutput": 25,
        "balanced.full.reducer.discarded": 7290,
        "balanced.full.reducer.discardedOutput": 30,
        "balanced.full.reducer.handoff": 38037,
        "balanced.full.reducer.input": 15451,
        "balanced.full.reducer.output": 1561,
        "balanced.full.lean_formalizer.handoff": 38067,
        "balanced.full.lean_formalizer.input": 2820,
        "balanced.full.lean_formalizer.output": 1591,
        "balanced.full.search_engineer.handoff": 38037,
        "balanced.full.search_engineer.input": 6180,
        "balanced.full.search_engineer.output": 1561,
        "balanced.full.lead.handoff": 38037,
        "balanced.full.lead.output": 5037,
        "balanced.full.proof_reviewer.handoff": 5874,
        "balanced.full.ci_reader.handoff": 2940,
        "balanced.full.ci_reader.output": 1350,
        "advanced.full.wiki_scout.schema": 4020,
        "advanced.full.wiki_scout.output": 1711,
        "advanced.full.wiki_scout.input": 43977,
        "advanced.full.lead.input": 19965,
        "advanced.full.proof_reviewer.input": 4405,
        "advanced.full.proof_reviewer.schema": 2310,
        "advanced.full.proof_reviewer.output": 480,
        "advanced.full.wiki_scout.discarded": 7280,
        "advanced.full.wiki_scout.discardedOutput": 25,
        "advanced.full.reducer.discarded": 7290,
        "advanced.full.reducer.discardedOutput": 30,
        "advanced.full.reducer.handoff": 38037,
        "advanced.full.reducer.input": 15451,
        "advanced.full.reducer.output": 1561,
        "advanced.full.lean_formalizer.handoff": 38067,
        "advanced.full.lean_formalizer.input": 2820,
        "advanced.full.lean_formalizer.output": 1591,
        "advanced.full.search_engineer.handoff": 38037,
        "advanced.full.search_engineer.input": 6180,
        "advanced.full.search_engineer.output": 1561,
        "advanced.full.lead.handoff": 38037,
        "advanced.full.lead.output": 5037,
        "advanced.full.proof_reviewer.handoff": 5874,
        "advanced.full.ci_reader.handoff": 2940,
        "advanced.full.ci_reader.output": 1350,
        "advanced.adaptive.wiki_scout.schema": 4020,
        "advanced.adaptive.wiki_scout.output": 2041,
        "advanced.adaptive.wiki_scout.input": 12560,
        "advanced.adaptive.wiki_scout.expansion": 8709,
        "advanced.adaptive.lead.input": 19965,
        "advanced.adaptive.proof_reviewer.input": 4405,
        "advanced.adaptive.proof_reviewer.schema": 2310,
        "advanced.adaptive.proof_reviewer.output": 480,
        "advanced.adaptive.wiki_scout.discarded": 1896,
        "advanced.adaptive.wiki_scout.discardedOutput": 25,
        "advanced.adaptive.reducer.discarded": 1906,
        "advanced.adaptive.reducer.discardedOutput": 30,
        "advanced.adaptive.reducer.handoff": 5755,
        "advanced.adaptive.reducer.input": 15451,
        "advanced.adaptive.reducer.output": 1561,
        "advanced.adaptive.lean_formalizer.handoff": 5785,
        "advanced.adaptive.lean_formalizer.input": 2820,
        "advanced.adaptive.lean_formalizer.output": 1591,
        "advanced.adaptive.search_engineer.handoff": 5755,
        "advanced.adaptive.search_engineer.input": 6180,
        "advanced.adaptive.search_engineer.output": 1561,
        "advanced.adaptive.lead.handoff": 5755,
        "advanced.adaptive.lead.output": 5037,
        "advanced.adaptive.proof_reviewer.handoff": 5874,
        "advanced.adaptive.ci_reader.handoff": 2940,
        "advanced.adaptive.ci_reader.output": 1350
    },
    "perTrial": {
        "solo.full": [
            10860, 8071, 8182, 8143, 8145, 8150, 10871, 8092, 8093, 8295, 8133, 8072,
            10907, 8111, 8290, 8159, 8060, 8091, 10921, 8274, 8011, 8133, 8172, 8095,
            10965, 8158, 8150, 8181, 8122, 8225,
        ],
        "solo.adaptive": [
            3637, 3068, 3108, 3063, 3096, 3098, 3669, 3072, 3082, 3204, 3095, 3012,
            3711, 3050, 3171, 3123, 3058, 3024, 3659, 3178, 3058, 3058, 3121, 3056,
            3800, 3116, 3095, 3110, 3071, 3195,
        ],
        "balanced.adaptive": [
            4691, 4031, 4078, 4008, 4084, 4068, 4769, 4024, 4037, 4269, 4053, 3924,
            4833, 3982, 4242, 4088, 3997, 3931, 4729, 4220, 4000, 3997, 4103, 3987,
            4991, 4116, 4059, 4113, 4010, 4295,
        ],
        "balanced.full": [
            11914, 9034, 9152, 9088, 9133, 9120, 11971, 9044, 9048, 9360, 9091, 8984,
            12029, 9043, 9361, 9124, 8999, 8998, 11991, 9316, 8953, 9072, 9154, 9026,
            12156, 9158, 9114, 9184, 9061, 9325,
        ],
        "advanced.full": [
            11916, 9033, 9150, 9088, 9131, 9127, 11971, 9040, 9045, 9362, 9095, 8979,
            12037, 9042, 9358, 9121, 9003, 8997, 11991, 9317, 8953, 9081, 9161, 9028,
            12156, 9167, 9118, 9185, 9063, 9321,
        ],
        "advanced.adaptive": [
            4693, 4030, 4076, 4008, 4082, 4075, 4769, 4020, 4034, 4271, 4057, 3919,
            4841, 3981, 4239, 4085, 4001, 3930, 4729, 4221, 4000, 4006, 4110, 3989,
            4991, 4125, 4063, 4114, 4012, 4291,
        ],
    }
}


def payloads(encode=None):
    return paired(encode)[0]


def validate_budget(audit):
    """The token audit records each arm in ascending fixture order despite rotating execution."""
    costs = audit.get("perTrial", {})
    require(set(costs) == {f"{t}.{a}" for t in TEAMS for a in ARMS}, "Missing trial costs.")
    for label, totals in costs.items():
        require(len(totals) == COUNT and all(type(n) is int and n > 0 for n in totals),
                "Incomplete trial costs.")
        categories = sum(n for k, n in audit["tokens"].items() if k.startswith(label+"."))
        require(sum(totals) == categories, "Trial and category totals disagree.")
        require(max(totals) <= BUDGET["tokens"], "Trial exceeds token cap.")


def checked_pairs():
    validate_budget(AUDIT)
    messages, groups = paired()
    return messages, groups, messages.verify(AUDIT)


def score(results, tokens, label):
    events = sum((r["events"] for r in results), Counter())
    roles = {}
    kinds = Counter()
    for key, amount in tokens.items():
        team, arm, worker, kind = key.split(".")
        if team+"."+arm == label:
            require(type(amount) is int and amount > 0, "Invalid message cost.")
            direction = "output" if kind in ("output", "discardedOutput") else "input"
            cost = roles.setdefault(worker, dict(input=0, output=0))
            cost[direction] += amount
            kinds[kind] += amount
    audited = {key[len(label)+1:] for key in tokens if key.startswith(label+".")}
    require(audited == events.keys(), "Missing cost category.")
    correct = sum(r["correct"] for r in results)
    caught = sum(r["detected"] for r in results)
    reviews = sum(r["review"] for r in results)
    require(len(results) == correct == caught == COUNT, "Wrong answer or missed critical omission.")
    require(reviews == (0 if label.startswith("solo.") else COUNT), "Unexpected review coverage.")
    retries = sum(r["retry"] for r in results)
    duplicated = sum(r["duplicates"] for r in results)
    investigations = sum(r["investigations"] for r in results)
    total = kinds.total()
    return dict(correct=correct, omittedValuesCaught=caught, blindedChecks=len(results),
                reviewHandoffs=reviews, pending=COUNT, retries=retries,
                discarded=sum(n for k, n in events.items() if k.endswith(".discarded")),
                investigations=investigations, duplicates=duplicated, duplicateRate=duplicated/investigations,
                messages=events.total(), tokenCategories=kinds, roles=roles, tokens=total,
                tokensPerCheckedCertificate=total/correct if correct else None,
                localFetches=sum(r["fetches"] for r in results), peakSlots=max(r["peak"] for r in results))


def verify():
    messages, groups, counts = checked_pairs()
    arms = {label: score(rows, counts, label) for label, rows in groups.items()}
    totals = {a: sum(arms[t+"."+a]["tokens"] for t in TEAMS) for a in ARMS}
    require(4*totals["adaptive"] <= 3*totals["full"], "Missed aggregate token target.")
    # Sensitivity to a stronger reference which already filters messages after the first page.
    selected_only = totals["full"]
    for team in TEAMS:
        full, adaptive = (arms[team+"."+a] for a in ARMS)
        for k in ("handoff", "discarded"):
            selected_only += adaptive["tokenCategories"][k]-full["tokenCategories"][k]
    with TemporaryDirectory() as tmp, Store(Path(tmp)) as store:
        runs = {}
        for team in TEAMS:
            run = settings(store, team)
            fields = ("profileId", "profileRevision", "profileDigest", "moduleDigest", "teamId",
                      "teamDigest", "teamRevision", "team", "researchMode", "searchStrategy")
            runs[team] = {k: run[k] for k in fields}
    return dict(seed=SEED, referenceSelectedOnly=selected_only,
                fixture=fingerprint([snapshot(i) for i in range(COUNT)]),
                families=list(FAMILIES),
                tasks=COUNT, arms=arms, runs=runs, budget=BUDGET, skill=SKILL, totals=totals,
                auditedPayload=messages.hash.hexdigest(), tokenizer="o200k_base", externalReads=0,
                localLean=False, cachedTokens=0, liveUsage=None, officialOutcomes=None,
                verifiedReductions=None, failedModelStarts=None, independentAgentReviews=None,
                weeklyAllowance=None, learning="observe", simulated=True)


def compare():
    _, groups, _ = checked_pairs()
    cases, lookup = shortlists()
    timing = {}
    for label, rows in groups.items():
        timing[label] = {k: distribution([r[k] for r in rows])
                         for k in ("elapsed", "first", "retrieval", "scoring")}
        timing[label]["scheduleSeconds"] = {k: sum(r[k] for r in rows)/len(rows)
                                            for k in ("schedule", "useful", "queue")}
    return cases, dict(shortlist=lookup, timing=timing, peakBytes=resources())
