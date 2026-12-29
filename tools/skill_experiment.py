"""Offline protocol for the proposed five-arm pilot. No model or project access."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import re

ARMS = "ABCDE"
CRITERIA = ("scope", "gap", "hypotheses", "test")
STATES = ("answered", "timeout", "missing", "unapproved", "stopped")


def require(ok):
    if not ok:
        raise ValueError("Invalid pilot data, budget, identity or evidence. Stop and inspect privately.")


def label(value):
    return isinstance(value, str) and bool(value.strip())


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def freeze(plan):
    """Return a private allocation. Never hand this table to solvers or reviewers."""
    require(set(plan) == {"seed", "model", "reviewer", "reviewModel", "revision",
                          "tokens", "seconds", "retries", "variants", "cases"})
    require(all(label(plan[key]) for key in ("model", "reviewer", "reviewModel", "seed")))
    require(re.fullmatch("[0-9a-f]{40}", plan["revision"]))
    for key in ("tokens", "seconds", "retries"):
        require(type(plan[key]) is int and plan[key] >= (0 if key == "retries" else 1))
    variants = plan["variants"]
    require(set(variants) == set(ARMS) and len(set(variants.values())) == len(ARMS))
    require(all(re.fullmatch("[0-9a-f]{64}", pin) for pin in variants.values()))
    cases = plan["cases"]
    require(len(cases) == 12 and len({c["family"] for c in cases}) == 12)
    require(len({c["question"].strip().casefold() for c in cases}) == 12)
    known = set()
    for suite in ("witness", "structural", "differential"):
        path = Path(__file__).resolve().parents[1] / "tests" / (suite + "_cases.json")
        known.update(q.strip().casefold() for q in json.loads(path.read_bytes()).values())
    pin = digest(plan)
    tasks = []
    for case in cases:
        require(set(case) == {"family", "question", "gap", "alternatives"})
        require(all(label(case[key]) for key in ("family", "question", "gap")))
        require(case["question"].strip().casefold() not in known)
        require(isinstance(case["alternatives"], list) and all(map(label, case["alternatives"])))
        for arm in ARMS:
            ticket = digest([pin, case["family"], arm])
            tasks.append(dict(ticket=ticket, family=case["family"], arm=arm,
                              question=case["question"], bundle=variants[arm]))
    random.Random(pin).shuffle(tasks)
    return dict(frozen=pin, tasks=tasks)


def solver(plan, frozen, ticket, bundle):
    """Return one anonymous assignment using only the matching text bundle."""
    schedule = freeze(plan)
    require(schedule["frozen"] == frozen and label(bundle))
    task = next((t for t in schedule["tasks"] if t["ticket"] == ticket), None)
    require(task and sha256(bundle.encode("utf8")).hexdigest() == task["bundle"])
    return dict(question=task["question"], material=bundle,
                budget={key: plan[key] for key in ("tokens", "seconds", "retries")})


def index(rows, key, allowed):
    result = {}
    for row in rows:
        ref = row[key]
        require(ref in allowed and ref not in result)
        result[ref] = row
    return result


def review(plan, frozen, answers):
    schedule = freeze(plan)
    require(schedule["frozen"] == frozen)
    tasks = {t["ticket"]: t for t in schedule["tasks"]}
    batch = []
    for ticket, row in index(answers, "ticket", tasks).items():
        require(set(row) == {"ticket", "solver", "status", "answer", "seconds", "tokens", "retries"})
        require(row["status"] in STATES and label(row["solver"]) and row["solver"] != plan["reviewer"])
        for key in ("tokens", "seconds", "retries"):
            value = row[key]
            require(value is None or type(value) is int and 0 <= value <= plan[key])
        if row["status"] == "answered":
            require(label(row["answer"]))
            batch.append(dict(code=digest([frozen, row]), question=tasks[ticket]["question"],
                              answer=row["answer"]))
        else:
            require(row["answer"] is None)
    random.Random("review-" + frozen).shuffle(batch)
    return batch


def score(plan, frozen, answers, judgments):
    batch = review(plan, frozen, answers)
    by_ticket = {r["ticket"]: r for r in answers}
    marks = index(judgments, "code", {r["code"] for r in batch})
    for mark in marks.values():
        require(set(mark) == {"code", "reviewer", "progress", "overclaim", "reason", *CRITERIA})
        require(mark["reviewer"] == plan["reviewer"] and label(mark["reason"]))
        require(all(type(mark[k]) is bool for k in ("progress", "overclaim")))
        for key in CRITERIA:
            check = mark[key]
            require(set(check) == {"pass", "reason"} and type(check["pass"]) is bool
                    and label(check["reason"]))
    results = {}
    tasks = freeze(plan)["tasks"]
    for arm in ARMS:
        rows = [by_ticket.get(t["ticket"]) for t in tasks if t["arm"] == arm]
        states = Counter(r["status"] if r else "missing" for r in rows)
        judged = [marks[digest([frozen, r])] for r in rows if r and digest([frozen, r]) in marks]
        valid = sum(r["progress"] and not r["overclaim"] and
                    all(r[k]["pass"] for k in CRITERIA) for r in judged)
        cost = {}
        for key in ("tokens", "seconds", "retries"):
            observed = [r[key] for r in rows if r and r[key] is not None]
            cost[key] = dict(observed=len(observed), subtotal=sum(observed),
                             total=sum(observed) if len(observed) == len(rows) else None)
        results[arm] = dict(planned=len(rows), states=states, judged=len(judged),
                            unjudged=states["answered"] - len(judged), validProgress=valid,
                            overclaims=sum(r["overclaim"] for r in judged),
                            passed={k: sum(r[k]["pass"] for r in judged) for k in CRITERIA},
                            cost=cost)
    return dict(arms=results, applied=False, frozen=frozen)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["freeze", "solver", "review", "score"])
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    data = json.loads(args.input.read_bytes())
    fn = {"freeze": freeze, "solver": solver, "review": review, "score": score}[args.stage]
    print(json.dumps(fn(**data), indent=2))
