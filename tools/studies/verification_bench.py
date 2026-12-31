"""Historical shapes with entirely synthetic file names, verdicts and costs."""
from lts_research.ledger import require
from tools.studies.trials import Payloads, gated, samples
from lts_research.lts.verification import Outcomes, Scope, backoff

LIMITS = {"replay": (2000, 20), "unchanged": (10, 100)}
AUDIT = {
    "sha256": "1ea2b8870560c9fbe058fa4338498cfb339c5412a7e0819c18f7d7f2053f5b15",
    "tokens": {
        "forward": 12730,
        "brief": 200,
        "followup": 24
    }
}
SCOPE = Scope(123, "a"*40, "reductions/fixture.R1.lean")
ROLES = dict(author="author", reviewer="reviewer", reader="ci")


def proof(run=1, attempt=1, verdict="accepted", message=None):
    row = dict(file=SCOPE.path, verdict=verdict, reason=message)
    return dict(scope=vars(SCOPE), kind="proof", source="official_ci", run=run, attempt=attempt,
                status="completed", conclusion="success" if verdict == "accepted" else "failure",
                evidence=f"https://github.com/{SCOPE.repository}/actions/runs/{run}/attempts/{attempt}",
                files=[row])


def trace():
    previous = proof(verdict="rejected", message="Demo.lean:5:4 expected Nat")
    changed = proof(attempt=2, verdict="rejected", message="Demo.lean:7:8 missing hypothesis h\nexact hz")
    return [previous]*100 + [changed]


def payloads(encode=None):
    out = Payloads(encode)
    ledger = Outcomes(SCOPE, **ROLES)
    for i, event in enumerate(trace()):
        out.add("forward", event)
        brief = ledger.observe(event)
        require(bool(brief) == (i in (0, 100)), "Duplicate or missing handoff.")
        if brief:
            require(brief["diagnostic"] == event["files"][0]["reason"]
                    and brief["evidence"] == event["evidence"], "Incorrect evidence.")
            out.add("brief", brief)
            out.add("followup", dict(interpretation="check exact hypothesis", attempt=brief["attempt"]))
    return out


def replay_batch(events):
    ledger = Outcomes(SCOPE)
    for event in events:
        ledger.observe(event)
    require(ledger.explain()["acceptedFiles"] == 1 and len(ledger.events) == 5000, "Incorrect replay.")


def batch():
    return [proof(i) for i in range(1, 5001) for _ in range(2)]


def verify():
    t = payloads().verify(AUDIT)
    require(5*(t["brief"]+t["followup"]) <= t["forward"] + t["followup"], "Token gate.")
    replay_batch(batch())
    return dict(seed=173, events=10000, duplicatePollTokens=0, duplicateCalls=0, audit=AUDIT,
                backoffSeconds=[backoff(i) for i in range(7)])


def compare():
    events = batch()
    old, new = trace()[0], trace()[-1]
    ledger = Outcomes(SCOPE, **ROLES)
    ledger.observe(old)

    def change():
        state = Outcomes(SCOPE, **ROLES)
        state.observe(old)
        return state.observe(new)

    return dict(replay=gated(lambda: samples(lambda: replay_batch(events), 20), 2000),
                unchanged=gated(lambda: samples(lambda: ledger.observe(old)), 10)), dict(
        initialAndChangedBrief=samples(change), interpretationLatency=None, livePolls=0)
