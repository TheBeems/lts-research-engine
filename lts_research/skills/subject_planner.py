"""Deterministic advice for one bounded work unit. No assignment or spending."""
from collections import Counter

from lts_research.config import check
from lts_research.skills.procedures import PROCEDURES, identifier, route_for

SHARES = dict(coverage=60, opportunity=30, exploration=10)
FACTORS = dict(feasibility=25, significance=20, originality=20, expertise=15, affordability=10, reuse=10)


def natural(n):
    check(type(n) is int and n >= 0, "Expected a nonnegative integer.")
    return n


def score(values):
    check(isinstance(values, dict) and values.keys() == FACTORS.keys() and all(natural(v) <= 100 for v in values.values()),
          "Supply six scores from 0 to 100.")
    return sum(values[k]*w for k, w in FACTORS.items()) / 100


def allocate(options, history, seconds, changes=None):
    """Weighted deficit in agent seconds. History can include earlier rounds."""
    check(options and natural(seconds), "No capacity.")
    spent, covered, exposure, opportunity = Counter(), Counter(), Counter(), Counter()
    for item in history:
        key, bucket = item["subject"], item["bucket"]
        check(bucket in SHARES, "Unknown budget bucket.")
        duration = natural(item["agentSeconds"])
        spent[bucket] += duration
        exposure[key] += duration
        if bucket == "opportunity":
            opportunity[key] += duration
        if bucket == "coverage":
            covered[key] += duration
    horizon = sum(spent.values()) + seconds
    ranked = {k: score(v["scores"]) for k, v in options.items() if v.get("scores") is not None}
    shares = SHARES if ranked else dict(coverage=90, exploration=10)
    bucket = max(shares, key=lambda b: horizon * shares[b] - 100 * spent[b])
    if bucket == "opportunity":
        # Reserve at most five percent of this bucket for evidence-backed alternatives.
        best = max(sorted(ranked), key=lambda k: ranked[k])
        improved = [k for k in sorted(ranked) if (changes or {}).get(k) == 5 and k != best]
        if improved:
            champion = max(improved, key=lambda k: ranked[k])
            if 100 * (opportunity[champion] + seconds) <= 5 * (spent[bucket] + seconds):
                return champion, bucket
        return best, bucket
    load = covered if bucket == "coverage" else exposure
    return min(sorted(options), key=lambda k: load[k]), bucket


def plan(data, *, changes=None, settings=None):
    limits = data["remaining"]
    count = min(natural(limits["agents"]), natural(data["workers"]), 5)
    check(count >= 2, "No independent reviewer capacity.")
    unit = min(natural(limits["wallSeconds"]), natural(limits["agentSeconds"]) // count,
               natural(data["unitSeconds"]))
    check(unit > 0, "No time left.")
    explicit = data.get("subject")
    check(isinstance(data["offers"], dict) and isinstance(data["registry"], dict), "Invalid registry.")
    options, excluded = {}, {}
    for k, row in data["registry"].items():
        offer = data["offers"].get(k, {})
        if explicit is not None and k != explicit:
            continue
        check(isinstance(offer, dict) and isinstance(row, dict), "Invalid offer.")
        if offer.get("maxCost") is not None:
            natural(offer["maxCost"])
        if k not in PROCEDURES or row["status"] not in ("ready", "limited"):
            excluded[k] = "unsupported or inactive"
        elif not row.get("digest") or row.get("pendingDigest") or offer.get("reviewedDigest") != row["digest"]:
            excluded[k] = "review the guide"
        elif offer.get("available") is not True or offer.get("eligible") is not True:
            excluded[k] = "unavailable or ineligible"
        elif k == "neurology" and not offer.get("authorizedTarget"):
            excluded[k] = "exact assignment required"
        elif "cost" in limits and (offer.get("maxCost") is None or
                                   natural(offer["maxCost"]) > natural(limits["cost"])):
            excluded[k] = "unknown or excessive cost"
        else:
            options[k] = offer
    check(options, "No eligible subject within budget.")
    key, bucket = allocate(options, data.get("history", []), unit * count, changes)
    offer = options[key]
    route = data["route"] if "route" in data else route_for(key, data.get("mathHistory"), settings)
    check(route in PROCEDURES[key].routes and ("route" not in data or explicit == key),
          "An override requires the matching subject.")
    args = (["--problem", identifier(offer["authorizedTarget"])] if route == "exact"
            else ["--kind", route])
    return dict(subject=key, bucket=bucket, route=route, deskArguments=args, excluded=excluded,
                wallSeconds=unit, workers=count, agentSeconds=unit * count, maxCost=offer.get("maxCost"),
                shares=SHARES if any(v.get("scores") is not None for v in options.values())
                else dict(coverage=90, exploration=10), claimAuthorized=False, publicationAuthorized=False)
