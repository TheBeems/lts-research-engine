"""Exercise the controller in a disposable project without touching any live transport."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from lts_research.research import controller
from lts_research import guided, journey, onboarding, project
from lts_research.lts import preflight
from lts_research.evaluation import rehearsal
from lts_research.config import check
from lts_research.store import Store


def simulate():
    hosts = iter([rehearsal.Synthetic("lead"), rehearsal.Synthetic("reviewer")])

    @contextmanager
    def connect(*args):
        yield next(hosts)

    def collect(*args, **kwargs):
        public = dict(problem={"id": "alpha"}, previousAttempts={"alpha": dict(coverage="simulated", pages=[])},
                      lemmas=[dict(declaration="positive implies nonzero", definition="natural numbers",
                                   evidence="fixture", applicability="unchecked")], lemmaSearchHasMore=False)
        return dict(status="prepared", target="catalogue/alpha", packet=rehearsal.packet(),
                    firstQuestion="Can a positive natural number equal zero?", publicEvidence=public,
                    rejected=[], obligations=[])

    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()/"trial"
        onboarding.install(root, dict(tokens=90000, seconds=600))
        events = []
        with Store(project.settings(root)) as db:
            data = guided.describe(root, db, "math", None)
            code = controller._run(root, db, data, events.append, collect, connect)
        report, closed = events[-2:]
        check(code == 0 and closed["closed"] and closed["held"] == 0
              and report["review"]["status"] == "response-recorded"
              and (root/"reports"/(closed["session"]+".json")).is_file(), "Incomplete rehearsal.")
        sample = "theorem demo (n : ℕ) (h : 0 < n) : n ≠ 0 := by exact Nat.ne_of_gt h\n".encode()
        check(all(n != 0 for n in range(1, 21)) and not preflight.inspect(sample+b"sorry")["passed"],
              "Unexpected fixture or invalid placeholder accepted.")
        return dict(passed=True, sampled=20, staticDigest=preflight.require(sample), fixture=report["target"], simulatedTokens=closed["tokens"], ledgerClosed=True,
                    independentReviewer="simulated", submission="held", receivedOfficialVerdict=False)


def run(root, target):
    start = monotonic()
    onboarding.require_closed(root)
    onboarding.check_install(root)
    subject = guided.subject_for(None, target)
    with Store(project.settings(root)) as db:
        data = guided.describe(root, db, subject, target)
        rehearsal_result = simulate()
        check(monotonic()-start < 600, "Trial expired. Retry the local checks.")
        onboarding.require_closed(root)
        result = dict(previousSession=(onboarding.last(root) or {}).get("id"), version=1, status="local-pass", simulated=True, target=target, subject=subject,
                      durationSeconds=round(monotonic()-start, 3), modelStarts=0, publicAuthorized=False,
                      checks=data["checks"], simulation=rehearsal_result,
                      unverified=["live models", "weekly balance", "MCP availability", "current protocol",
                                  "Wiki and upstream evidence", "real independent review", "submission"],
                      nextAction="Review settings before requesting a live round.")
        journey.write(root, journey.TRIAL, result)
        return result
