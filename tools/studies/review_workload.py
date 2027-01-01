"""Fixed crossover workloads. The answers are never sent to the reviewer."""
from random import Random

from lts_research.ledger import canonical, digest
from tools.studies.review_cases import cases
from lts_research.research.review_context import instructions
from tools.studies.review_screen import ARMS, RECHECK, prompts


def certificates(index):
    """Twelve small exact checks. Labels follow the parameters, not model output."""
    rows = []
    for valid in (False, True):
        def add(family, question, proposal):
            rows.append(dict(family=family, question=question, proposal=proposal,
                             verdict="OK" if valid else "BAD"))

        n = 11 + 2*index
        k = 3*n
        b = 3*(index+2) + (0 if valid else 1)
        add("congruence", f"Count x in [0,{k}) integral with 6x = {b} modulo {k}.",
            f"There are three. Divide the congruence by three and invert 2 modulo {n}, "
            "then lift the unique residue three ways.")

        a = 4 + 2*index
        d = a + (1 if valid else 2)
        limit = a*d + index
        add("union", f"How many positive integers up to {limit} are divisible by {a} or {d}?",
            f"{limit//a + limit//d - 1}. Add the two floor counts and subtract one, "
            f"since the first common positive multiple is {a*d}.")

        s = 2*n + int(valid)
        add("pairs", f"Count unordered pairs of distinct nonnegative integers summing to {s}.",
            f"There are {s//2+1}. List each smaller entry from zero through {s//2}, "
            "then subtract it from the prescribed sum to get its partner.")

        step = 2*index + (3 if valid else 4)
        add("orbit", f"Prove that repeated addition of {step} modulo {4*(step+1)} "
            "starting at zero visits every residue.",
            "The increment and modulus are coprime, so the generated subgroup is the entire group.")

        size = 2*n + int(valid)
        add("cancellation", f"Evaluate the alternating sum of binomial coefficients of order {size} "
            f"from index zero through {size}, starting positive.",
            "The answer is zero by pairing index j with the complementary index. "
            "The coefficients agree and every pair has opposite signs.")

        multiplier = n + int(not valid)
        add("parity", f"Show the map x -> {multiplier}x + {index+1} is injective modulo {8*n+8}.",
            f"Cancel the shift. Since gcd({multiplier},{8*n+8}) = 1, multiplication is invertible.")
    return rows


def workload(cycle, panel):
    if panel < 3:
        # Draw one valid and one invalid item per family without replacement.
        pools = {}
        for row in cases("development", 51+cycle).values():
            pools.setdefault((row["family"], row["verdict"]), []).append(row)
        rows = [pool[panel] for pool in pools.values()]
    else:
        rows = certificates(3*cycle + panel-3)
    Random(200+cycle*6+panel).shuffle(rows)
    return {f"{i:02}": row for i, row in enumerate(rows, 1)}


def schedule(cycles):
    for cycle in range(cycles):
        for half in range(2):
            for arm in ("BE" if (half+cycle) % 2 == 0 else "EB"):
                for panel in range(3*half, 3*half+3):
                    yield cycle, panel, arm


def design(cycle, panel, arm, items):
    return dict(cycle=cycle, panel=panel, order=[arm], variants={arm: ARMS[arm]},
                casesDigest=digest(canonical(items)),
                protocolDigest=digest(canonical([instructions(), *prompts(items), RECHECK])))
