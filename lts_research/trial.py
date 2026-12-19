"""Exercise the controller in a disposable project without touching any live transport."""
from time import monotonic

from . import guided, journey, onboarding, project
from .config import check
from .store import Store


def simulate():
    from .evaluation_bench import verify
    result = verify()
    check(result["simulated"] and result["liveUsage"] is None, "Unexpected live result.")
    return dict(passed=True, fixture=result["fixture"], submission="held")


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
        result = dict(version=1, status="local-pass", simulated=True, target=target, subject=subject,
                      durationSeconds=round(monotonic()-start, 3), modelStarts=0, publicAuthorized=False,
                      checks=data["checks"], simulation=rehearsal_result,
                      unverified=["live models", "weekly balance", "MCP availability", "current protocol",
                                  "Wiki and upstream evidence", "real independent review", "submission"],
                      nextAction="Review settings before requesting a live round.")
        journey.write(root, journey.TRIAL, result)
        return result
