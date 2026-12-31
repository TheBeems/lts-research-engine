"""Blind offline replay. Only a sanitized question packet leaves the coordinator."""
from collections import Counter

from lts_research.config import fields, fingerprint, check
from lts_research.research.proof_map import ident, note, sha, statement
from lts_research.evaluation.proof_rubric import METHODS, validate
from lts_research.memory.shared import identity

SIZE = 12


def sample(data):
    fields(data, ("seed", "candidates"))
    seed = sha(data["seed"])
    rows = data["candidates"]
    check(isinstance(rows, list) and SIZE <= len(rows) <= 500, "Provide at least twelve candidates.")
    eligible, seen, targets = [], set(), set()
    for row in rows:
        fields(row, ("question", "original", "actor", "source", "eligible", "reason", "sanitized"))
        statement(row["question"])
        ident(row["actor"])
        sha(row["original"])
        note(row["reason"])
        check(sha(row["source"]) not in seen and type(row["eligible"]) is bool, "Duplicate or invalid case.")
        seen.add(row["source"])
        if row["eligible"]:
            target = identity(row["question"]["target"].strip())[0]
            check(target and target not in targets and row["sanitized"] is True,
                  "Require distinct sanitized eligible cases.")
            targets.add(target)
            eligible.append(row)
    check(len(eligible) >= SIZE, "Insufficient eligible cases.")
    eligible.sort(key=lambda row: fingerprint([seed, row["source"]]))
    cases = {f"case{i:02d}": row for i, row in enumerate(eligible[:SIZE], 1)}
    return dict(schema=1, kind="replay", manifest=fingerprint(data), seed=seed, cases=cases,
                exclusions=[dict(source=r["source"], reason=r["reason"]) for r in rows if not r["eligible"]],
                eligible=len(eligible), decisions={}, results={})


def packet(key, case):
    question = case["question"]
    return dict(case=key, question=question, digest=fingerprint([key, question]))


def record(state, action, row):
    check(state["kind"] == "replay", "Select a retrospective study.")
    key = ident(row["case"])
    case = state["cases"][key]
    decisions = state["decisions"]
    if action == "predict":
        fields(row, ("case", "digest", "reviewer", "method", "reason", "test"))
        check(key not in decisions and row["digest"] == packet(key, case)["digest"],
              "Freeze one decision per exact question.")
        check(ident(row["reviewer"]) not in {c["actor"] for c in state["cases"].values()},
              "Use an independent reviewer.")
        check(row["method"] is None or row["method"] in METHODS, "Choose one registered method or abstain.")
        note(row["reason"])
        note(row["test"])
        decisions[key] = row
        return
    fields(row, ("case", "original", "assessment"))
    check(len(decisions) == SIZE and key not in state["results"], "Freeze all predictions before disclosure.")
    original = row["original"]
    fields(original, ("source", "method", "work", "nonce"))
    sha(original["nonce"])
    sha(original["work"])
    check(fingerprint(original) == case["original"] and original["source"] == case["source"],
          "Changed original work.")
    method = original["method"]
    check(method is None or method in METHODS, "Unknown historical method.")
    prediction = decisions[key]
    if prediction["method"] is None and method is None:
        check(row["assessment"] is None, "No method to assess.")
        assessment = None
    else:
        assessment = validate(row["assessment"])
        check(assessment["actor"] == case["actor"] and assessment["evidence"] == original["work"]
              and assessment["reviewer"] == prediction["reviewer"]
              and assessment["method"] == (prediction["method"] or method),
              "Assess the nominated method against the original evidence.")
    state["results"][key] = dict(original=original, assessment=assessment,
                                 agreement=method == prediction["method"] if prediction["method"] else None)


def report(state, action):
    check(state["kind"] == "replay", "Select a retrospective study.")
    if action == "questions":
        return dict(packets=[packet(k, v) for k, v in state["cases"].items()])
    results = state["results"]
    return dict(manifest=state["manifest"], eligible=state["eligible"], excluded=len(state["exclusions"]),
                decisions=state["decisions"], results=results, exclusions=state["exclusions"],
                sources={k: v["source"] for k, v in state["cases"].items()},
                selected=SIZE, frozen=len(state["decisions"]), compared=len(results),
                pending=SIZE-len(results), applied=False,
                agreements=sum(r["agreement"] is True for r in results.values()),
                comparable=sum(r["agreement"] is not None for r in results.values()),
                scores=dict(Counter(str(r["assessment"]["score"]) for r in results.values()
                                    if r["assessment"] and r["assessment"]["score"] is not None)))
