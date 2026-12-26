"""Explicit local preferences. A role option never increases team capacity."""
from . import campaign, journey, onboarding, project
from .config import check, fields, parse

PATH = ".lts/method-strategy.json"
GUIDE = ".agents/skills/lts-skill-selection/references/strategist.md"
MODES = ("off", "lead", "shadow", "adaptive")
DEFAULT = dict(mode="off", effort="standard", extras=2, exploration=15, retries=2)
EFFORT = {"light": "medium", "standard": "high", "deep": "max"}


def validate(policy):
    fields(policy, DEFAULT)
    check(policy["mode"] in MODES and policy["effort"] in tuple(EFFORT), "Unknown strategy settings.")
    for key, cap in (("extras", 2), ("exploration", 100), ("retries", 2)):
        check(type(policy[key]) is int and 0 <= policy[key] <= cap, "Invalid strategy limit.")
    return policy


def settings(root):
    path = project.local(root, PATH)
    return validate(parse(path.read_bytes())) if path.exists() else DEFAULT.copy()


@campaign.exclusive
def configure(root, changes):
    campaign.require_owner(root)
    onboarding.require_closed(root)
    policy = validate(settings(root) | changes)
    journey.write(root, PATH, policy)
    return dict(settings=policy, started=False)


def specialist(root, team):
    """An explicitly enabled reserve for the stock four roles, using project settings."""
    from . import native, skill_files
    from .config import MODELS
    if team["maxActiveAgents"] <= 1:
        return None
    if "strategist" in team["specialists"]:
        return team["specialists"]["strategist"]
    if team != native.research_team():
        return None
    policy = settings(root)
    if policy["mode"] not in ("shadow", "adaptive"):
        return None
    guide = project.local(root, GUIDE)
    if not guide.is_file() or guide.read_bytes() != (skill_files.SKILLS / GUIDE.removeprefix(".agents/skills/")).read_bytes():
        return None
    import tomllib
    defaults = tomllib.loads(native.files_for(team)[native.CONFIG])["agents"]
    model = defaults["default_subagent_model"]
    effort = EFFORT[policy["effort"]]
    if effort not in MODELS.get(model, ()):
        return None
    return dict(model=model, reasoningEffort=effort, allowOpeningPlan=True)


TRIGGERS = ("ambiguous", "conflict", "repeated-gap", "costly", "unfamiliar")
EVENTS = {"progress": "CONTINUE", "partial": "REFINE", "complement": "COMBINE",
          "refuted": "PIVOT", "exhausted": "STOP_ROUTE", "missing": "SKILL_GAP"}


def allowance(seconds):
    rate = 0 if seconds <= 300 else 5 if seconds <= 900 else 8 if seconds <= 1800 else 10
    return seconds * rate // 100


def eligible(plan):
    return bool(plan["mode"] == "adaptive" and plan["model"] and allowance(plan["context"]["budget"])
                and (plan["context"]["phase"] == "blocker" or plan["model"].get("allowOpeningPlan")
                     and plan.get("trigger") in TRIGGERS))


def monitor(plan, payload, now):
    """Record an explicit milestone. Never poll transcripts or start a worker."""
    import re
    from .desk_observer import MCP
    fields(payload, ("event", "evidence", "remaining", "active"), ("stall",))
    stall = payload.get("stall", "unavailable")
    check(stall in (*MCP["stall"], "unknown"), "Unknown MCP stall signal.")
    event, stamp = payload["event"], payload["evidence"]
    seconds, active = payload["remaining"], payload["active"]
    history = plan.setdefault("milestones", [])
    check(isinstance(event, str) and event in (*TRIGGERS, *EVENTS)
          and isinstance(stamp, str) and re.fullmatch("[a-f0-9]{64}", stamp)
          and not any(r["evidence"] == stamp for r in history) and len(history) < 32,
          "Use a new evidence fingerprint and a supported milestone.")
    check(type(seconds) is int and 0 <= seconds <= (history[-1]["remaining"] if history else plan["context"]["budget"])
          and type(active) is int and 1 <= active <= plan["capacity"], "Invalid time or team occupancy.")
    plan.pop("pending", None)
    remaining = allowance(plan["context"]["budget"]) - sum(a["seconds"] for a in plan.get("calls", ()))
    decision = EVENTS.get(event, "PIVOT")
    if event == "partial" and stall in ("refresh", "reassign"):
        event = "repeated-gap"
        decision = "PIVOT"
    if seconds == 0:
        decision = "STOP_ROUTE"
    elif (event in TRIGGERS and plan["mode"] == "adaptive" and plan["model"] and not plan.get("test")
          and active < plan["capacity"] and remaining > 0 and seconds > remaining
          and sum(r["decision"] == "ESCALATE" for r in history) < plan["policy"]["retries"]):
        decision = "ESCALATE"
        plan["pending"] = now
    history.append(dict(payload, decision=decision))
    return dict(decision=decision, since=plan.get("pending"), seconds=remaining if plan.get("pending") else 0,
                started=False)
