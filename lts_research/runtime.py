"""An embedding API for trusted hosts. Never load a controller from project files."""
from . import controller, guided, journey, onboarding, preferences, project
from .collector import prepare
from .config import check
from .store import Store


def dispatch(root, host, emit, *, target=None, limits=None, archive_authorized=False, campaign=None, exclude=()):
    """The host owns the hard limits and cancellation. The engine owns reservations and evidence."""
    root = project.project_root(root)
    route = journey.route(root, target, in_campaign=campaign is not None)
    check(route["action"] == "research", "Complete onboarding or reconcile the open session first.")
    target = route["target"]
    check(guided.subject_for(None, target) == "math", "Follow the subject verifier.")
    limits = limits or {}
    check(set(limits) <= {"tokens", "seconds", "reserve"}, "Only stricter assignment limits are supported.")
    with Store(project.settings(root)) as db:
        data = guided.describe(root, db, "math", target)
        check(data["status"] != "blocked", "Resolve the project readiness blockers.")
        check(not data["privateAutoPR"] or archive_authorized is True, "Private archive authority required.")
        original = onboarding.policy(root)
        check(original == data["policy"], "Policy changed before dispatch.")
        policy = guided.effective_policy(original, limits)
        data["policy"] = policy
        data["delegation"]["review500Fits"] &= policy["tokens"]//5 >= data["delegation"]["startupFloor"]+500
        trial = journey.receipt(root)
        run = db.bind({})
        key = preferences.binding(root, run, trial, original)

        def current():
            selected = db.bind({})
            receipt = journey.receipt(root)
            check(preferences.approved(root, selected, receipt) == route["delivery"]
                  and preferences.binding(root, selected, receipt, onboarding.policy(root)) == key,
                  "Approval or settings changed. Stop and reconcile.")

        current()
        if campaign is not None:
            from time import time
            policy["seconds"] = min(policy["seconds"], int(campaign["deadline"]-time()))
            check(policy["seconds"] >= 2, "Campaign deadline reached.")
        with host.enforce(tokens=policy["tokens"], seconds=policy["seconds"], reserve=policy["reserve"],
                          concurrency=data["limit"], paid_credits=False) as scope:
            check(scope.included_only is True and scope.hard_limits is True and scope.final_receipts is True,
                  "Host cannot enforce included-only execution, budgets and final receipts.")
            current()
            def deliver(record, guard):
                from .submission import submit
                guard()
                with scope.contribution(record) as proposal:
                    if proposal is None:
                        return dict(submitted=False, reason="No eligible individual contribution.")
                    spec, evidence, transport = proposal
                    check(spec["sha256"] == record["candidate"]["sha256"], "Reviewed bytes changed.")
                    return submit(root, record["session"], spec, evidence, transport, guard)

            autonomous = route["delivery"] == "autonomous"
            if autonomous:
                check(callable(getattr(scope, "contribution", None)), "No authorized delivery transport.")
            from functools import partial
            collect = partial(prepare, exclude=exclude) if exclude else prepare
            return controller._run(root, db, data, emit, collect, scope.connect, validate=current, campaign=campaign,
                                   deliver=deliver if autonomous else None)
