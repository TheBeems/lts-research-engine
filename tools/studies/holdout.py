"""S10 holdout v1. The scorer sees only the original question and the returned certificate."""
from math import gcd, isqrt

from lts_research.config import fingerprint, parse
from lts_research.ledger import canonical
from lts_research.evaluation.target_fixture import document, record
from lts_research.lts.targets import row_pin

FAMILIES = ("multiple", "square", "residue", "divisor", "coprime")
SEED = 10173
COUNT = 30


def question(i):
    # All bounds inclusive. No original identifiers or outcomes from training data.
    return dict(family=FAMILIES[i % 5], upper=47+(SEED+37*i) % 151, parameter=3+(SEED+7*i) % 13)


def snapshot(i):
    """Five near matches. The exact assigned path rotates within the result page."""
    rows = []
    for j in range(5):
        index = i if j == (i//5+i) % 5 else COUNT+5*i+j
        key = f"catalogue/holdout_{index}"
        row = record(key, signals=["bounded"])
        row.update(declaration=f"Holdout.finite_{index}",
                   statement=canonical(question(index)).decode(),
                   definitions="List every positive integer x through upper inclusive. "
                   "multiple means x is a multiple of parameter. square means x is a perfect square. "
                   "residue means x mod parameter = 1. divisor means x divides parameter. "
                   "coprime means x and parameter share no divisor above 1.")
        row["pin"] = row_pin(row)
        rows.append(row)
    return document(rows)


def solve(row):
    """Construct a finite certificate from the selected, rehydrated row."""
    q = parse(row["statement"].encode())
    n, p = q["upper"], q["parameter"]
    if q["family"] == "multiple":
        values = list(range(p, n+1, p))
    elif q["family"] == "square":
        values = [k*k for k in range(1, isqrt(n)+1)]
    elif q["family"] == "residue":
        values = list(range(1, n+1, p))
    elif q["family"] == "divisor":
        values = sorted({v for k in range(1, isqrt(p)+1) if p % k == 0
                         for v in (k, p//k) if v <= n})
    else:
        values = [k for k in range(1, n+1) if gcd(k, p) == 1]
    return dict(target=row["id"], pin=row["pin"], question=q, values=values)


def assess(original, response):
    """Independent literal enumeration. Ignore method, arm, worker and any claimed verdict."""
    q = parse(original["statement"].encode())
    n, p = q["upper"], q["parameter"]

    def matches(x):
        if q["family"] == "multiple":
            return x % p == 0
        if q["family"] == "square":
            return any(k*k == x for k in range(1, x+1))
        if q["family"] == "residue":
            return (x-1) % p == 0
        if q["family"] == "divisor":
            return p % x == 0
        if q["family"] == "coprime":
            return all(x % d or p % d for d in range(2, min(p, x)+1))
        raise ValueError("Unknown holdout family.")

    expected = dict(target=original["id"], pin=original["pin"], question=q,
                    values=[x for x in range(1, n+1) if matches(x)])
    return fingerprint(expected) == fingerprint(response)
