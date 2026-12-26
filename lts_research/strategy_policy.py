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
    if not guide.is_file() or guide.read_bytes() != skill_files.installed()[GUIDE]:
        return None
    import tomllib
    defaults = tomllib.loads(native.files_for(team)[native.CONFIG])["agents"]
    model = defaults["default_subagent_model"]
    effort = EFFORT[policy["effort"]]
    if effort not in MODELS.get(model, ()):
        return None
    return dict(model=model, reasoningEffort=effort, allowOpeningPlan=True)
