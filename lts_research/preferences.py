"""Show operator choices and bind consent to the reviewed local configuration."""
from lts_research import journey, onboarding, project
from lts_research.memory import shared
from lts_research.research import campaign
from lts_research.skills.subjects import SUBJECTS
from .config import MODES, STRATEGIES, check, fingerprint, parse

MODES_SUBMISSION = ("research-only", "autonomous")
CONFIRMATION = ".lts/confirmation.json"


@campaign.exclusive
def configure(root, *, limits=None, methods=None, weights=None, advice=None, selection=None):
    """Save one policy document or select a versioned profile and team."""
    from . import config
    from .store import Store
    campaign.require_owner(root)
    onboarding.require_closed(root, restricting=limits == {"publicSubmission": False}
                              and not (selection or methods or weights or advice))
    if selection:
        check(not (limits or methods or weights or advice), "Save the profile and team separately from policy changes.")
        with Store(project.settings(root)) as db:
            preview = db.bind(selection)
            db.bind(selection, action="select", expected=preview["digest"])
            project.local(root, CONFIRMATION).unlink(missing_ok=True)
            return overview(root, db)
    current = config.project_values(root)
    policy = config.validate_policy(current["policy"] | (limits or {}))
    strategy = config.validate_method(current["methods"] | (methods or {}))
    routes = current["routes"] if weights is None else config.validate_routes(weights)
    advice = advice or current["advice"]
    if current != dict(policy=policy, methods=strategy, routes=routes, advice=advice):
        config.save_policy(root, policy, methods=strategy, routes=routes, advice=advice)
        if current["policy"] != policy:
            project.local(root, CONFIRMATION).unlink(missing_ok=True)
    if methods and not (weights or limits):
        return dict(settings=strategy, started=False)
    if weights and not (methods or limits):
        return dict(weights=routes)
    if weights or methods:
        return dict(policy=policy, methods=strategy, weights=routes, started=False)
    return policy


def binding(root, run, trial, policy):
    return fingerprint(dict(project=str(root), run=run["digest"], trial=trial,
                            policy=policy, archive=shared.config(root)))


def periodic_key(key, mode):
    data = dict(binding=key, budgetControl="periodic")
    if mode == "autonomous":
        data["transport"] = "individual-proof-v1"
    return fingerprint(data)


def approval(root, run, trial):
    path = project.local(root, CONFIRMATION)
    if trial and path.is_file():
        saved = parse(path.read_bytes())
        prefs = onboarding.policy(root)
        key = binding(root, run, trial, prefs)
        mode = "autonomous" if prefs["publicSubmission"] else "research-only"
        if saved["binding"] == key:
            return mode, False
        if saved["binding"] == periodic_key(key, mode):
            return mode, True
    return None, False


def approved(root, run, trial):
    return approval(root, run, trial)[0]


def statement_approval(root, run, trial):
    if approval(root, run, trial) != ("autonomous", True):
        return False
    saved = parse(project.local(root, CONFIRMATION).read_bytes())
    return saved.get("statements") == fingerprint(dict(binding=saved["binding"], transport="statement-v1"))


def mixed_discovery(root, run, trial, target):
    """Only unassigned periodic rounds with permission for both routes can compare them."""
    if target is not None or run["searchStrategy"] not in ("one-proof-away", "quick-wins"):
        return False
    mode, periodic = approval(root, run, trial)
    return periodic and (mode == "research-only" or statement_approval(root, run, trial))


def confirm(root, db, mode, *, periodic=False):
    onboarding.require_closed(root)
    onboarding.check_install(root)
    trial = journey.receipt(root)
    check(trial and mode in MODES_SUBMISSION, "Complete the trial and choose a delivery mode.")
    run = db.bind({})
    policy = onboarding.policy(root) | dict(publicSubmission=mode == "autonomous")
    check(periodic or policy["tokens"] is not None, "Hard host controls require a token ceiling.")
    key = binding(root, run, trial, policy)
    if periodic:
        key = periodic_key(key, mode)
    project.local(root, CONFIRMATION).unlink(missing_ok=True)
    onboarding.save(root, policy)
    saved = dict(binding=key)
    if periodic and mode == "autonomous":
        saved["statements"] = fingerprint(dict(binding=key, transport="statement-v1"))
    journey.write(root, CONFIRMATION, saved)
    return dict(confirmed=mode, periodic=periodic, started=False, nextAction="Start LTS research")


def overview(root, db, overrides=None):
    from .config import project_settings
    settings = project_settings(root, db, overrides)
    run = settings.pop("run")
    trial = journey.receipt(root)
    confirmation, periodic = approval(root, run, trial)
    return dict(profile=db.get("profile", run["profileId"])["settings"]["name"],
                team=db.get("team", run["teamId"])["settings"]["name"],
                mode=run["researchMode"], strategy=run["searchStrategy"],
                subject=(trial or {}).get("subject", "math"), target=journey.pending(root, trial),
                concurrency=run["team"]["effectiveLimit"], workers=run["team"]["workers"],
                learning=run["permissions"]["learning"], independentReview="required for submission",
                **settings, handoff=onboarding.handoff(root), periodic=periodic, confirmed=confirmation, delivery=confirmation or "research-only",
                statementApproval=statement_approval(root, run, trial),
                paidCredits=False, localLean=run["permissions"]["localLean"]["enabled"],
                choices=dict(profiles=db.listing("profile"), teams=db.listing("team"),
                             modes=MODES, strategies=STRATEGIES, delivery=MODES_SUBMISSION,
                             subjects=list(SUBJECTS)),
                examples=["Use Quick mode with Quick Wins.", "Keep 40% of my week and stop after 30 minutes.",
                          "Cap the entire round at 50000 tokens.", "Keep the results private."])


def render(data):
    p, c = data["policy"], data["choices"]
    lines = [f"{data['subject']} / {data['target'] or 'discovery'}",
             f"{data['profile']} / {data['mode']} / {data['strategy']}",
             f"{data['team']} / up to {data['concurrency']} active including the lead",
             f"Reserve {p['reserve']}% / {p['seconds']} seconds / "
             + (f"{p['tokens']} tokens" if p["tokens"] is not None else "no aggregate token cap"),
             f"Open local sessions {len(data['handoff']['openSessions'])}",
             f"Learning {data['learning']} / Vault {data['vault']['choice']}",
             ("Periodic checks before and after each turn. The reserve may be crossed during a turn."
              if data["periodic"] else "Hard host controls require a token cap. Periodic Codex checks make it optional."),
             "Independent review required for submission. Paid extra credits disabled. Local Lean: " + ("opt-in requested; check local setup" if data["localLean"] else "off") + ".",
             "Research only keeps work private. Autonomous permits eligible original individual mathematics PRs.",
             "Periodic Autonomous includes Wiki attempts, desk leases and public fork branches.",
             "Unassigned periodic rounds compare proof work and first statements within the approved scope.",
             f"Automatic statement delivery approved: {data['statementApproval']}",
             f"Effective delivery {data['delivery']} / confirmation {data['confirmed'] or 'pending'}"]
    lines.append(f"Methods {data['methods']['mode']} / effort {data['methods']['effort']} / "
                 f"source {data['sources']['methods']}")
    lines.append(f"Network {data['networkMode']} / delivery route {data['deliveryRoute']} / "
                 f"Dot Vault {(data['dotVault'] or {}).get('repo', 'unset')} / next {data['handoff']['nextAction']}")
    lines.append("Desk "+data["desk"]["advice"]+" "+", ".join(f"{k}={v}" for k,v in data["desk"]["weights"].items()))
    lines.append("Limit sources " + ", ".join(f"{k}={v}" for k,v in data["sources"]["policy"].items()))
    for key in ("subjects", "profiles", "teams", "modes", "strategies"):
        lines.append(key + "  " + ", ".join(item["name"] if isinstance(item, dict) else item for item in c[key]))
    return "\n".join([*lines, "Tell the agent what to change. Examples", *data["examples"]])
