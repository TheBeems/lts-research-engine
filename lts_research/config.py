"""Offline configuration contracts. No adapter imports or capability probes."""
from copy import deepcopy
import json
from pathlib import Path
import unicodedata

from .ledger import canonical, digest, count

HOST_LIMIT = 5
DESK_WEIGHTS = dict(step=3, open=3, formalize=4)
INCIDENT_LIMIT = 3
RETRY_DELAYS = (30, 60, 120, 240, 300)
POLICY = ".lts/policy.json"
PROJECT_DEFAULTS = dict(version=1, reserve=30, seconds=3600, tokens=None, publicSubmission=False)
DEFAULTS = dict(schemaVersion=2, profileId="quick-research", teamId="balanced",
                researchMode="focused", searchStrategy="one-proof-away")


PROVIDERS = {
    "snapshot": ("problem.search", "atlas.list"),
    "sqlite": ("problem.search",),
    "hawktalk": ("problem.search",),
    "wiki-mcp": ("problem.brief", "problem.failures", "lemma.search", "lemma.read", "atlas.target"),
    "wiki-http": ("atlas.list", "lemma.search", "lemma.read"),
    "github-evidence": ("verification.read",),
    "lts-cli": ("preview.frontier", "preview.search"),
}
LOCAL = {"snapshot", "sqlite", "hawktalk"}
OPERATIONS = set().union(*PROVIDERS.values())
WORKERS = {"wiki_scout": "scout", "reducer": "researcher", "search_engineer": "researcher",
           "lean_formalizer": "formalizer", "proof_reviewer": "reviewer",
           "strategist": "researcher", "ci_reader": None}
ROLES = {"lead", "researcher", "formalizer", "reviewer", "scout"}
# Reviewed example combinations, not a claim about a user's subscription.
MODELS = {"gpt-6.3-astra": ("medium", "high", "max"), "gpt-6.2-sol": ("low", "medium", "high", "max"),
          "gpt-6-luna": ("medium", "high")}
MODES = ("quick", "focused", "persistent")
STRATEGIES = ("quick-wins", "one-proof-away", "counterexample", "finite-certified",
              "own-tree-close", "lemma-transfer", "high-impact", "reuse-close", "balanced")
PERFORMANCE = dict(cache=True, incrementalSync=False, shareReads=True,
                   onDemandSkills=True, usageReport=True)
LEAN = dict(enabled=False, backend="lean-lsp-mcp", roles=[])
EMPTY = dict(network=False, storage="none", learning="off", output="compact",
             providers=[], routes={}, roles={})


class ConfigError(ValueError):
    """Only safe, actionable messages go to the terminal."""


def check(ok, message):
    if not ok:
        raise ConfigError(message)


def parse(text):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), "Duplicate JSON key.")
        return obj
    try:
        return json.loads(text, object_pairs_hook=unique)
    except (ValueError, RecursionError) as error:
        raise ConfigError("Invalid JSON or duplicate key.") from error


METHOD_RULES = parse((Path(__file__).with_name("templates") / "methods.json").read_bytes())
PROFILE_METHODS = {rule["profile"]: name for name, rule in METHOD_RULES.items() if "profile" in rule}
check(len(PROFILE_METHODS) == sum("profile" in r for r in METHOD_RULES.values()), "Duplicate skill grant.")
SKILLS = set(PROFILE_METHODS)
LEARNING = ("off", "observe", "evolve")


def fields(obj, required, optional=()):
    check(isinstance(obj, dict), "Expected a JSON object.")
    check(set(required) <= obj.keys(), "Missing field. Required: " + ", ".join(sorted(required)))
    check(obj.keys() <= set(required) | set(optional), "Unknown setting. Check the configuration format.")


def choice(value, options, field):
    check(isinstance(value, str) and value in options, "Unknown or unsupported " + field + ".")


def selections(values, options, field):
    check(isinstance(values, list), "Expected a list for " + field + ".")
    for value in values:
        choice(value, options, field)
    check(len(set(values)) == len(values), "Duplicate " + field + ".")


def validate_profile(p):
    fields(p, EMPTY, ("localLean", "performance"))
    check(type(p["network"]) is bool, "network must be boolean.")
    choice(p["storage"], ("none", "vault-read", "vault"), "storage")
    choice(p["learning"], LEARNING, "learning")
    check(p["learning"] == "off" or p["storage"] == "vault", "Learning requires writable Vault.")
    choice(p["output"], ("compact", "full", "adaptive", "native"), "output")
    selections(p["providers"], PROVIDERS, "provider")
    fields(p["routes"], (), OPERATIONS)
    for op, route in p["routes"].items():
        selections(route, PROVIDERS, "route provider")
        check(all(op in PROVIDERS[key] for key in route), "Incompatible route for " + op + ".")
    fields(p["roles"], (), ROLES)
    for grants in p["roles"].values():
        fields(grants, ("operations", "skills"))
        selections(grants["operations"], OPERATIONS, "operation")
        selections(grants["skills"], SKILLS, "guide")
    fields(p.get("performance", {}), (), PERFORMANCE)
    prefs = p["performance"] = PERFORMANCE | p.get("performance", {})
    check(all(type(v) is bool for v in prefs.values()), "Performance flags must be boolean.")
    fields(p.get("localLean", {}), (), LEAN)
    lean = p["localLean"] = deepcopy(LEAN) | p.get("localLean", {})
    check(type(lean["enabled"]) is bool, "Local Lean requires a boolean.")
    choice(lean["backend"], ("lean-lsp-mcp", "lean-tools-mcp", "lean-cli"), "Lean backend")
    selections(lean["roles"], p["roles"], "Lean role")
    check(not lean["enabled"] or lean["roles"], "Select a Lean role before opting in.")


def validate_team(t):
    fields(t, ("lead", "specialists", "maxActiveAgents"))
    fields(t["specialists"], (), WORKERS)
    for role, worker in [("lead", t["lead"]), *t["specialists"].items()]:
        required = ["model", "reasoningEffort"]
        if role == "strategist":
            required.append("allowOpeningPlan")
        fields(worker, required)
        choice(worker["model"], MODELS, "model")
        choice(worker["reasoningEffort"], MODELS[worker["model"]], "reasoning effort")
        if role == "strategist":
            check(type(worker["allowOpeningPlan"]) is bool, "Invalid strategist trigger.")
    cap = t["maxActiveAgents"]
    check(type(cap) is int and 1 <= cap <= min(5, 1 + len(t["specialists"])),
          "Concurrency must fit the roster and include the lead (1–5).")


def validated(kind, value):
    data = deepcopy(value)
    check(isinstance(data, dict), "Expected settings.")
    name = data.pop("name", None)
    check(isinstance(name, str) and 0 < len(name.strip()) <= 80 and name.isprintable(),
          "Use a nonempty display name of at most 80 printable characters.")
    if kind == "profile":
        validate_profile(data)
    else:
        check(kind == "team", "Unknown configuration kind.")
        validate_team(data)
    return dict(name=name.strip(), **data)


def name_key(name):
    return unicodedata.normalize("NFKC", name).casefold()


def templates():
    folder = Path(__file__).with_name("templates")
    profiles = parse((folder / "profiles.json").read_bytes())["profiles"]
    teams = {}
    for key in ("solo", "balanced", "advanced"):
        team = parse((folder / "teams" / (key + ".json")).read_bytes())
        check(team.pop("id") == key and team.pop("schemaVersion") == 1, "Invalid template.")
        teams[key] = team
    return {"profile": {k: validated("profile", v) for k, v in profiles.items()},
            "team": {k: validated("team", v) for k, v in teams.items()}}


TEMPLATES = templates()


def fingerprint(value):
    return digest(canonical(value))


def resolve_profile(profile, registry=PROVIDERS, unavailable=()):
    """Return policy candidates, not live claims of reachability."""
    states = {}
    for key in registry:
        if key not in profile["providers"]:
            states[key] = "disabled"
        elif not profile["network"] and key not in LOCAL:
            states[key] = "denied"
        elif key in unavailable:
            states[key] = "unavailable"
        else:
            states[key] = "eligible"
    roles = {}
    for name, grants in profile["roles"].items():
        routes = {}
        for op in grants["operations"]:
            order = profile["routes"].get(op, [])
            candidates = [p for p in order if states.get(p) == "eligible" and op in registry[p]]
            routes[op] = {"status": "eligible" if candidates else "unavailable" if order else "disabled",
                          "primary": candidates[0] if candidates else None,
                          "fallbacks": candidates[1:],
                          "skipped": {p: states.get(p, "unregistered") for p in order if p not in candidates}}
        roles[name] = {"operations": routes, "skills": grants["skills"]}
    lean = profile["localLean"]
    return {"providers": states, "roles": roles, "localLean": {
        **lean, "effective": False, "status": ("explicit setup required" if lean["backend"] == "lean-cli" else "backend unavailable") if lean["enabled"] else "off"},
        **{k: profile[k] for k in ("network", "storage", "learning", "output", "performance")}}


def schemas(plan, role):
    """One public operation descriptor per eligible primary. Fallbacks remain internal."""
    routes = plan["roles"].get(role, {}).get("operations", {})
    return [descriptor(route["primary"], op) for op, route in sorted(routes.items())
            if route["primary"]]


def descriptor(provider, operation):
    return {"name": operation, "provider": provider,
            "parameters": {"type": "object", "properties": {"query": {"type": "string"}},
                           "required": ["query"], "additionalProperties": False}}


def resolve_team(team, unavailable=(), limit=HOST_LIMIT):
    check(type(limit) is int and limit > 0, "Host limit must be positive.")
    cap = min(team["maxActiveAgents"], limit)
    workers = {}
    for name, worker in [("lead", team["lead"]), *team["specialists"].items()]:
        state = "eligible"
        if worker["model"] in unavailable:
            state = "model unavailable"
        elif name != "lead" and cap == 1:
            state = "delegation disabled"
        workers[name] = {**worker, "status": state}
    ready = sum(w["status"] == "eligible" for w in workers.values())
    if workers["lead"]["status"] != "eligible":
        ready = 0
        for worker in workers.values():
            if worker["status"] == "eligible":
                worker["status"] = "lead unavailable"
    return {"requested": team["maxActiveAgents"], "effectiveLimit": min(cap, ready),
            "workers": workers, "hostVerified": False}


def requirements(strategy, plan):
    available = {op for role in plan["roles"].values()
                 for op, route in role["operations"].items() if route["primary"]}
    required = {
        "one-proof-away": ["atlas.list"], "own-tree-close": ["atlas.list", "owner evidence"],
        "reuse-close": ["lemma.search", "lemma.read"], "lemma-transfer": ["lemma.search"],
        "balanced": ["problem.search", "atlas.list", "owner evidence", "round report"],
    }.get(strategy, ["problem.search"])
    return [item for item in required if item not in available]


def run_choices(data):
    fields(data, ("schemaVersion", "profileId", "researchMode", "searchStrategy"), ("teamId",))
    version = data["schemaVersion"]
    check(type(version) is int and version in (1, 2), "Unknown run schema.")
    if version == 1:
        check("teamId" not in data, "A v1 run cannot select a team.")
        data = dict(data, schemaVersion=2, teamId="solo")
    check(all(isinstance(data.get(key), str) and data[key] for key in ("profileId", "teamId")),
          "Select a profile and team.")
    choice(data["researchMode"], MODES, "research mode")
    choice(data["searchStrategy"], STRATEGIES, "search strategy")
    return data


def team_access(team, access, *, models=(), limit=HOST_LIMIT):
    roster = resolve_team(team, unavailable=models, limit=limit)
    for name, worker in roster["workers"].items():
        role = "lead" if name == "lead" else WORKERS[name]
        worker["moduleRole"] = role if role in access["roles"] else None
    return roster


def validate_policy(p):
    fields(p, PROJECT_DEFAULTS)
    check(type(p["version"]) is int and p["version"] == 1 and type(p["publicSubmission"]) is bool,
          "Unknown project policy.")
    check(type(p["reserve"]) in (int, float) and 0 <= p["reserve"] < 100
          and type(p["seconds"]) is int and 0 < p["seconds"] <= 3600, "Invalid project limits.")
    n = p["tokens"]
    check(n is None or (type(n) is int and 10 <= n < 2**53), "Invalid token budget.")
    return p


def token_limit(*caps):
    """Keep the strictest supplied ceiling. None means no aggregate cap."""
    return min((cap for cap in caps if cap is not None), default=None)


def validate_routes(routes):
    fields(routes, DESK_WEIGHTS)
    check(all(type(v) is int and 0 < v <= 100 for v in routes.values()), "Invalid route weights.")
    return routes


def project_values(root):
    """One project document. Host limits and permissions can only narrow its scope."""
    from .project import local
    path = local(root, POLICY)
    values = parse(path.read_bytes()) if path.exists() else PROJECT_DEFAULTS.copy()
    check(isinstance(values, dict), "Expected project settings.")
    methods = validate_method(values.pop("methods", METHOD_DEFAULT.copy()))
    routes = values.pop("routes", DESK_WEIGHTS.copy())
    advice = values.pop("advice", "fixed")
    validate_advice(advice, routes)
    return dict(policy=validate_policy(values), methods=methods, routes=validate_routes(routes), advice=advice)


def validate_advice(advice, routes):
    check(advice == "fixed" or (advice == "adaptive" and routes == DESK_WEIGHTS),
          "Choose fixed weights or the adaptive three-route profile.")


def policy(root):
    return project_values(root)["policy"]


def save_policy(root, prefs, *, methods=None, routes=None, advice=None):
    from .project import local
    import tempfile
    path = local(root, POLICY)
    current = project_values(root)
    data = dict(validate_policy(prefs), methods=validate_method(current["methods"] if methods is None else methods),
                routes=current["routes"] if routes is None else routes)
    data["advice"] = current["advice"] if advice is None else advice
    validate_advice(data["advice"], validate_routes(data["routes"]))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(canonical(data))
    Path(out.name).replace(path)


def effective_policy(saved, changes, *, continuous=False):
    requested = changes.get("seconds", saved["seconds"])
    if continuous:
        check(type(requested) is int and 0 < requested <= 2**31-1, "Invalid campaign duration.")
        changes = changes | dict(seconds=min(requested, saved["seconds"]))
    limits = validate_policy(saved | changes)
    return saved | dict(tokens=token_limit(saved["tokens"], limits["tokens"]),
                        seconds=min(saved["seconds"], limits["seconds"]),
                        reserve=max(saved["reserve"], limits["reserve"]))


METHOD_GUIDE = ".agents/skills/lts-skill-selection/references/strategist.md"
METHOD_MODES = ("off", "lead", "shadow", "adaptive")
METHOD_DEFAULT = dict(mode="off", effort="standard", extras=2, exploration=15, retries=2)
METHOD_EFFORT = {"light": "medium", "standard": "high", "deep": "max"}


def validate_method(policy):
    fields(policy, METHOD_DEFAULT)
    check(policy["mode"] in METHOD_MODES and policy["effort"] in tuple(METHOD_EFFORT), "Unknown strategy settings.")
    for key, cap in (("extras", 2), ("exploration", 100), ("retries", 2)):
        check(type(policy[key]) is int and 0 <= policy[key] <= cap, "Invalid strategy limit.")
    return policy


def method_settings(root):
    return project_values(root)["methods"]


def resolve_run(selected, profile, team, *, unavailable=(), models=(), limit=HOST_LIMIT):
    """Single resolution of selection, capabilities and effective team for all hosts."""
    access = resolve_profile(profile["settings"], unavailable=unavailable)
    roster = team_access(team["settings"], access, models=models, limit=limit)
    result = dict(selected, profileRevision=profile["revision"], teamRevision=team["revision"],
                  profileDigest=profile["digest"], teamDigest=team["digest"],
                  moduleDigest=fingerprint(access), team=roster, permissions=access,
                  missingInputs=requirements(selected["searchStrategy"], access),
                  adapter="offline-preview-v1", execution=False)
    result["digest"] = fingerprint(result)
    return result


def connections(root):
    """Local transport preferences only. Never infer access from a binding."""
    from .project import local
    from .journey import vault
    from .lts import network, delivery_route
    from .memory import dot_vault
    dot = dot_vault.binding(root) if local(root, dot_vault.BINDING).exists() else None
    link = vault(root)
    mode = network.policy(root)
    return dict(vault=link, dotVault=dot, networkMode=mode["mode"] if mode else "off",
                deliveryRoute=delivery_route.mode(root))


def project_settings(root, db, overrides=None, *, run=None):
    """Explain a run without persisting temporary choices or granting permission."""
    from .project import local
    run = run or (db.bound({}) if db.db.in_transaction else db.bind({}))
    current = project_values(root)
    saved = current["policy"]
    values = effective_policy(saved, overrides or {})
    source = "project" if local(root, POLICY).is_file() else "default"
    from .lts import network, delivery_route
    links = connections(root)
    return dict(run=run, policy=values, methods=current["methods"],
                **links, publicAuthorized=False,
                restrictions=dict(missing=run["missingInputs"], paidCredits=False,
                                  review="independent-exact-version", ownership="unknown"),
                desk=dict(weights=current["routes"], advice=current["advice"], incidentLimit=INCIDENT_LIMIT,
                          retrySeconds=list(RETRY_DELAYS)),
                sources=dict(policy={k: "assignment" if values[k] != saved[k] else source for k in saved},
                             methods=source, network="project" if local(root, network.POLICY).exists() else "default",
                             vault="project" if links["vault"]["choice"] != "ask" else "unset",
                             dotVault="project" if links["dotVault"] else "unset",
                             deliveryRoute="project" if local(root, delivery_route.POLICY).exists() else "default",
                             selection="project" if db.db.execute("SELECT 1 FROM selection WHERE id=1").fetchone()
                             else "default", desk=source),
                savedPolicy=saved)


def quota_snapshot(limits):
    v = (limits.get("rateLimitsByLimitId") or {}).get("codex", limits.get("rateLimits"))
    check(v and (v.get("credits") or {}).get("hasCredits") is False,
          "Missing limits or paid credits available.")
    windows = [v[k] for k in ("primary", "secondary") if v.get(k)]
    check(all(count(w["usedPercent"]) <= 100 for w in windows), "Invalid usage percentage.")
    weekly = [w for w in windows if w["windowDurationMins"] == 10080]
    check(len(weekly) == 1 and count(weekly[0]["resetsAt"]) > 0, "Unknown weekly window.")
    return 100 - weekly[0]["usedPercent"], weekly[0]["resetsAt"], any(w["usedPercent"] == 100 for w in windows)


def allowance(limits):
    remaining, reset, exhausted = quota_snapshot(limits)
    check(not exhausted, "Exhausted quota.")
    return remaining, reset
