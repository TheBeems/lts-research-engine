"""An embedding API for trusted hosts. Never load a controller from project files."""
from . import controller, guided, journey, onboarding, preferences, project
from .collector import prepare
from .config import check
from .store import Store


def dispatch(root, host, emit, *, target=None, limits=None, archive_authorized=False, campaign=None, exclude=()):
    """None selects the explicitly confirmed periodic Codex route. Never switch after failure."""
    root = project.project_root(root)
    route = journey.route(root, target, in_campaign=campaign is not None)
    check(route["action"] == "research", "Complete onboarding or reconcile the open session first.")
    target = route["target"]
    from .statements import requested
    if requested(target):
        check(host is None and route["periodic"], "Statements require periodic Codex.")
    check(guided.subject_for(None, target) == "math", "Follow the subject verifier.")
    limits = limits or {}
    check(set(limits) <= {"tokens", "seconds", "reserve"}, "Only stricter assignment limits are supported.")
    with Store(project.settings(root)) as db:
        data = guided.describe(root, db, "math", target, auto=host is None)
        check(data["status"] != "blocked", "Resolve the project readiness blockers.")
        check(not data["privateAutoPR"] or archive_authorized is True, "Private archive authority required.")
        original = onboarding.policy(root)
        check(original == data["policy"], "Policy changed before dispatch.")
        policy = guided.apply_limits(data, limits)
        trial = journey.receipt(root)
        run = db.bind({})
        mixed = host is None and preferences.mixed_discovery(root, run, trial, target)
        if requested(target) and route["delivery"] == "autonomous":
            check(preferences.statement_approval(root, run, trial), "Confirm the expanded statement scope once.")
        key = preferences.binding(root, run, trial, original)

        def current():
            selected = db.bind({})
            receipt = journey.receipt(root)
            if (mixed or requested(target)) and route["delivery"] == "autonomous":
                check(preferences.statement_approval(root, selected, receipt), "Statement approval changed.")
            check(preferences.approval(root, selected, receipt) == (route["delivery"], route["periodic"])
                  and preferences.binding(root, selected, receipt, onboarding.policy(root)) == key,
                  "Approval or settings changed. Stop and reconcile.")

        current()
        if campaign is not None:
            from time import time
            policy["seconds"] = min(policy["seconds"], int(campaign["deadline"]-time()))
            check(policy["seconds"] >= 2, "Campaign deadline reached.")
        from functools import partial
        collect = partial(prepare, exclude=exclude) if exclude else prepare
        if campaign and campaign.get("continuous"):
            from .collector import refill
            collect = partial(refill, prepare, exclude=exclude, deadline=campaign["deadline"])
        if host is None:
            from .probe_host import connect
            check(route["periodic"], "Approve periodic checks before using the observed Codex route.")
            check(run["permissions"]["network"], "Network access denied by profile.")
            roster = db.get("team", run["teamId"])["settings"]
            transport = None
            if route["delivery"] == "autonomous":
                from .automatic import Automatic
                transport = Automatic(root, run)
            emit(dict(budgetControl="periodic", reserve=policy["reserve"], deliveryTransport=bool(transport),
                      notice="Limits are observed between turns."))
            try:
                return controller._run(root, db, data, emit, collect, partial(connect, roster=roster),
                                       validate=current, campaign=campaign, periodic=True, deliver=transport, mixed=mixed)
            finally:
                if transport:
                    transport.finish()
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
            return controller._run(root, db, data, emit, collect, scope.connect, validate=current, campaign=campaign,
                                   deliver=deliver if autonomous else None)
