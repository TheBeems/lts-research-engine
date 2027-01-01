"""Independent exact replay of a frozen question. No executable input."""
from itertools import combinations_with_replacement
from math import comb, isqrt

from lts_research.config import check, fields, fingerprint
from lts_research.lts.targets import text

LIMIT = 1_000_000


def size(q):
    check(isinstance(q, dict), "Missing independent requirements.")
    family = q.get("family")
    if family == "farkas":
        from lts_research.lts.farkas import size
        return size(q)
    upper = q.get("upper")
    check(type(upper) is int and 1 <= upper <= LIMIT, "Unsupported bound.")
    if family == "power-sum":
        fields(q, ("family", "upper", "exponent", "terms"))
        check(type(q["terms"]) is int and 2 <= q["terms"] <= 8
              and type(q["exponent"]) is int and 1 <= q["exponent"] <= 32, "Invalid power sum.")
        # Sum over z=1..upper of all nondecreasing positive k-tuples strictly below z.
        count = comb(upper+q["terms"]-1, q["terms"]+1)
        check(0 < count <= LIMIT, "Use a smaller exhaustive range.")
        return count
    check(family == "divisor-sum", "Unsupported checker.")
    fields(q, ("family", "upper", "sum"))
    check(type(q["sum"]) is int and 1 <= q["sum"] <= upper <= 100_000,
          "Include every candidate through the requested sum.")
    return upper


def freeze(graph, pin, key, requirements):
    fields(requirements, ("reviewer", "question", "assumptions"))
    check(graph.explain(key)["eligible"], "Use an eligible original target.")
    row = graph.open(key)
    return dict(reviewer=text(requirements["reviewer"]), assumptions=text(requirements["assumptions"]),
                target=key, revision=graph.revision, snapshot=pin, pin=row["pin"],
                question=requirements["question"], total=size(requirements["question"]))


def matches(q):
    if q["family"] == "divisor-sum":
        for x in range(1, q["upper"]+1):
            total = 0
            for d in range(1, isqrt(x)+1):
                if x % d == 0:
                    total += d + (x//d if d*d != x else 0)
            if total == q["sum"]:
                yield [x]
        return
    powers = [x**q["exponent"] for x in range(q["upper"]+1)]
    for z in range(2, q["upper"]+1):
        for xs in combinations_with_replacement(range(1, z), q["terms"]):
            if sum(powers[x] for x in xs) == powers[z]:
                yield [z, *xs]


def verify(graph, pin, plan, expected_digest, author, certificate):
    """The reviewer freezes scope before receiving the author's candidate."""
    fields(plan, ("reviewer", "assumptions", "target", "revision", "snapshot", "pin", "question", "total"))
    expected = freeze(graph, pin, plan["target"], {k: plan[k] for k in ("reviewer", "question", "assumptions")})
    check(fingerprint(expected) == fingerprint(plan) == expected_digest, "Changed question or scope.")
    farkas = plan["question"]["family"] == "farkas"
    fields(certificate, ("plan", "author", "multipliers" if farkas else "witnesses"))
    check(certificate["plan"] == fingerprint(plan) and certificate["author"] == text(author)
          and author.strip().casefold() != plan["reviewer"].strip().casefold(), "Check independent roles and plan.")
    if farkas:
        from lts_research.lts.farkas import replay
        result = replay(expected["question"], certificate["multipliers"])
        return dict(result, plan=certificate["plan"], certificate=fingerprint(certificate),
                    scope="linear-inequality-only", independentReview="pending",
                    official=None, rootVerified=False)
    rows = certificate["witnesses"]
    check(isinstance(rows, list) and len(rows) <= plan["total"], "Invalid witness list.")
    reference = list(matches(plan["question"]))
    digest = fingerprint(reference)
    verified = digest == fingerprint(rows)
    mismatch = next((i for i, (x, y) in enumerate(zip(reference, rows))
                     if fingerprint(x) != fingerprint(y)), min(len(reference), len(rows)))
    return dict(passed=verified, plan=certificate["plan"], certificate=fingerprint(certificate),
                checked=plan["total"], matched=len(reference), digest=digest,
                firstMismatch=None if verified else mismatch,
                scope="finite-question-only", independentReview="pending", official=None, rootVerified=False)
