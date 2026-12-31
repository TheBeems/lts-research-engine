"""An embedding API for trusted hosts. Never load a controller from project files."""
from lts_research.research import controller
from lts_research.research.host_feasibility import assess_host
from lts_research import guided, journey, onboarding, preferences, project
from lts_research.memory import shared
from lts_research.lts.collector import prepare
from lts_research.config import check
from lts_research.store import Store


def start(root, db, data, archive_authorized, emit):
    blockers = [item["action"] for item in data["checks"] if item["status"] == "blocked"]
    if data["subject"] != "math":
        blockers.append("Follow the subject verifier and duplicate checks.")
    if data["privateAutoPR"] and not archive_authorized:
        blockers.append("Obtain separate authorization for automatic private archive PRs.")
    if not blockers:
        if preferences.approval(root, db.bind({}), journey.receipt(root))[1]:
            limits = {k: data["policy"][k] for k in ("tokens", "seconds", "reserve")}
            try:
                return dispatch(root, None, emit, target=data["target"], limits=limits,
                                        archive_authorized=archive_authorized)
            except controller.ReserveReached as exc:
                emit(dict(status="blocked", mode="auto", periodic=True, remaining=exc.balance,
                          nextAction=str(exc), started=False))
                return 2
    host = assess_host("codex-stdio")
    active = data["closeout"]["session"]
    emit(dict(status="resume-required" if active else "blocked", session=active,
              target=data["target"], mode="auto", host=host, actions=blockers,
              nextAction=blockers[0] if blockers else next(iter(host["blockers"].values()),
                                                         "Confirm periodic control before starting."),
              started=False))
    return 2


def private_trial(root, host, emit, *, authorized=False, seconds=900, target=None):
    """Start one explicitly authorized, time-bounded, private mathematics trial."""
    check(authorized is True, "Explicit private trial authorization is required.")
    check(host is not None, "A trusted enforcing host is required for a private trial.")
    check(type(seconds) is int and 1 <= seconds <= 900, "Private trial time must be 1–900 seconds.")
    return _dispatch(root, host, emit, target=target, limits={"seconds": seconds}, private_trial=True)


def dispatch(root, host, emit, *, target=None, limits=None, archive_authorized=False, campaign=None, exclude=()):
    """None selects the explicitly confirmed periodic Codex route. Never switch after failure."""
    return _dispatch(root, host, emit, target=target, limits=limits, archive_authorized=archive_authorized,
                     campaign=campaign, exclude=exclude)


def _dispatch(root, host, emit, *, target=None, limits=None, archive_authorized=False, campaign=None, exclude=(),
              private_trial=False):
    root = project.project_root(root)
    route = journey.route(root, target, in_campaign=campaign is not None)
    if private_trial:
        check(host is not None and campaign is None and not archive_authorized and not exclude
              and route["action"] in ("settings", "research"), "Complete the local trial and use a single private run.")
        check(not onboarding.policy(root)["publicSubmission"] and not shared.config(root),
              "Private trials require a research-only project and no archive.")
    else:
        check(route["action"] == "research", "Complete onboarding or reconcile the open session first.")
    target = route["target"]
    from lts_research.lts.statements import requested
    if requested(target):
        check(host is None and route["periodic"], "Statements require periodic Codex.")
    check(guided.subject_for(None, target) == "math", "Follow the subject verifier.")
    limits = limits or {}
    check(set(limits) <= {"tokens", "seconds", "reserve"}, "Only stricter assignment limits are supported.")
    with Store(project.settings(root)) as db:
        data = guided.describe(root, db, "math", target, auto=host is None, private_trial=private_trial)
        check(data["status"] != "blocked", "Resolve the project readiness blockers.")
        check(not data["privateAutoPR"] or archive_authorized is True, "Private archive authority required.")
        original = onboarding.policy(root)
        check(original == data["policy"], "Policy changed before dispatch.")
        policy = guided.apply_limits(data, limits)
        if private_trial:
            check(policy["tokens"] is None and policy["seconds"] <= 900 and set(limits) == {"seconds"},
                  "Private trials use only a time limit and cannot override a saved cap.")
        trial = journey.receipt(root)
        run = db.bind({})
        mixed = host is None and preferences.mixed_discovery(root, run, trial, target)
        if requested(target) and route["delivery"] == "autonomous":
            check(preferences.statement_approval(root, run, trial), "Confirm the expanded statement scope once.")
        key = preferences.binding(root, run, trial, original)
        approval = (None, False) if private_trial and route["action"] == "settings" else (
            route["delivery"], route["periodic"])
        if private_trial:
            check(not run["permissions"]["localLean"]["effective"], "Local Lean is disabled for private trials.")

        def current():
            selected = db.bind({})
            receipt = journey.receipt(root)
            if (mixed or requested(target)) and route["delivery"] == "autonomous":
                check(preferences.statement_approval(root, selected, receipt), "Statement approval changed.")
            check(preferences.approval(root, selected, receipt) == approval
                  and preferences.binding(root, selected, receipt, onboarding.policy(root)) == key,
                  "Approval or settings changed. Stop and reconcile.")
            if private_trial:
                check(not project.local(root, ".lts/STOP").exists(), "Stop signal present.")

        current()
        if campaign is not None:
            from time import time
            policy["seconds"] = min(policy["seconds"], int(campaign["deadline"]-time()))
            check(policy["seconds"] >= 2, "Campaign deadline reached.")
        from functools import partial
        collect = partial(prepare, exclude=exclude) if exclude else prepare
        if campaign and campaign.get("continuous"):
            from lts_research.lts.collector import refill
            collect = partial(refill, prepare, exclude=exclude, deadline=campaign["deadline"],
                              listing_cache=campaign.setdefault("listing_cache", {}))
        if host is None:
            from lts_research.evaluation.probe_host import connect
            check(route["periodic"], "Approve periodic checks before using the observed Codex route.")
            check(run["permissions"]["network"], "Network access denied by profile.")
            roster = db.get("team", run["teamId"])["settings"]
            transport = None
            if route["delivery"] == "autonomous":
                from lts_research.research.automatic import Automatic
                transport = Automatic(root, run)
            emit(dict(budgetControl="periodic", reserve=policy["reserve"], deliveryTransport=bool(transport),
                      notice="Limits are observed between turns."))
            try:
                return controller._run(root, db, data, emit, collect, partial(connect, roster=roster),
                                       validate=current, campaign=campaign, periodic=True, deliver=transport, mixed=mixed)
            finally:
                if transport:
                    transport.finish()
        with host.enforce(tokens=policy["tokens"], seconds=policy["seconds"],
                          reserve=None if private_trial else policy["reserve"],
                          concurrency=data["limit"], paid_credits=False) as scope:
            check(scope.included_only is True and scope.hard_limits is True and scope.final_receipts is True,
                  "Host cannot enforce included-only execution, budgets and final receipts.")
            current()
            if private_trial:
                account = getattr(scope, "authenticated_account", None)
                check(isinstance(account, str) and bool(account.strip()) and getattr(scope, "time_only", False) is True,
                      "Host must verify account binding and enforce a deadline without a weekly quota probe.")
                emit(dict(budgetControl="private-time-only", seconds=policy["seconds"],
                          weeklyCheck=False, deliveryTransport=False))
                return controller._run(root, db, data, emit, collect, scope.connect, validate=current,
                                       private_trial_account=account)
            def deliver(record, guard):
                from lts_research.lts.submission import submit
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
