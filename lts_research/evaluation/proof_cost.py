"""Single-attribution offline turn ledger with pinned credit estimates."""
from collections import defaultdict

from lts_research.evaluation import review_cost
from lts_research.config import check, fields
from lts_research.ledger import Usage, count
from lts_research.research.proof_graph import bindings
from lts_research.research.proof_map import ident, note, sha
from lts_research.research.telemetry import summarize


def charge(state, data):
    fields(data, ("turn", "id", "binding", "role", "model", "effort", "phase",
                  "input", "cached", "output", "reasoning", "durationMs"))
    turns = state.setdefault("turns", {})
    key = sha(data["turn"])
    check(key not in turns, "Charge a host turn only once.")
    check(sha(data["binding"]) == bindings(state).get(ident(data["id"])), "Stale scope.")
    ident(data["role"])
    for name in ("effort", "model"):
        if data[name] is not None:
            note(data[name])
    check(data["phase"] in ("initial", "follow-up", "retry", "review", "synthesis", "formalize"),
          "Unknown work phase.")
    usage = Usage(data["input"], data["cached"], data["output"])
    totals = usage.totals()
    if data["reasoning"] is not None:
        check(usage.output is not None and count(data["reasoning"]) <= usage.output,
              "Reasoning belongs to output.")
    if data["durationMs"] is not None:
        count(data["durationMs"])
    rate = review_cost.RATES.get(data["model"])
    units = sum(n*r for n, r in zip(totals, rate)) if totals and rate else None
    turns[key] = dict(**data, rateCard=review_cost.RATE_CARD, units=units,
                      net=totals[0]+totals[2] if totals else None)


def aggregate(rows):
    result = summarize(rows)
    known = [r["units"] for r in rows if r["units"] is not None]
    credits = sum(known)/10_000_000 if known else None
    # A missing cache count does not erase independently measured gross usage.
    return dict(**result, unknownCosts=len(rows)-len(known), knownCredits=credits,
                gross=result["input"]+result["output"] if None not in (result["input"], result["output"]) else None,
                estimatedCredits=credits if len(known) == len(rows) else None)


def costs(state):
    rows = list(state.get("turns", {}).values())
    scopes = bindings(state)
    result = dict(total=aggregate(rows), staleTurns=sum(r["binding"] != scopes.get(r["id"]) for r in rows))
    for key in ("role", "model", "effort", "binding", "phase", "rateCard"):
        groups = defaultdict(list)
        for row in rows:
            groups[row[key]].append(row)
        result[key] = [{key: name, **aggregate(group)} for name, group in groups.items()]
    return result
