"""Read-only capability reports. Account and configuration probes never attest execution."""
from contextlib import closing
from datetime import datetime
from http.client import HTTPException, HTTPSConnection
from time import time

from . import host, native, onboarding as setup, project
from .config import ConfigError, check, parse
from lts_research.lts.discovery import PublicWiki
from .config import quota_snapshot
from lts_research.research.reuse import STARTUP
from lts_research.lts.screen import sha
from .store import DEFAULTS
from lts_research.lts.verification import UPSTREAM


PROBE_ERRORS = (OSError, ValueError, TypeError, KeyError, AttributeError, HTTPException, OverflowError)


def account_observation(raw):
    result = dict(remaining=None, resetsAt=None, observedAt=None, hasCredits=None,
                  ordinaryUsageAllowed=None, status="unknown", reason="Weekly allowance has not been measured.")
    if not raw:
        return result
    try:
        limits = (raw.get("rateLimitsByLimitId") or {}).get("codex", raw.get("rateLimits")) or {}
        credits = limits.get("credits") or {}
        for field, source in (("hasCredits", credits), ("ordinaryUsageAllowed", raw)):
            if type(source.get(field)) is bool:
                result[field] = source[field]
        if credits.get("hasCredits") is True or credits.get("unlimited") is True:
            return result | dict(status="blocked", reason="Account reports paid or unlimited credits.")
        if limits.get("spendControlReached") is True:
            return result | dict(status="blocked", reason="Account spending limit reached.")
        if result["ordinaryUsageAllowed"] is False:
            return result | dict(status="blocked", reason="Account reports ordinary usage is unavailable.")
        if result["ordinaryUsageAllowed"] is None:
            return result | dict(reason="Account permission for included usage is unknown.")
        remaining, reset, exhausted = quota_snapshot(raw)
        datetime.fromtimestamp(reset).astimezone()
    except ConfigError as exc:
        return result | dict(reason=str(exc))
    except PROBE_ERRORS:
        return result | dict(reason="Account limits have an unrecognized format.")
    now = time()
    if reset <= now or not 0 <= remaining <= 100:
        return result | dict(reason="Weekly measurement is stale or invalid.")
    result.update(remaining=remaining, resetsAt=reset, observedAt=now)
    if exhausted:
        return result | dict(status="blocked", reason="Weekly allowance exhausted." if not remaining
                             else "Another account usage window is exhausted.")
    return result | dict(status="observed", reason="Current weekly window observed. Refresh at dispatch.")


def observe(root, team, requested, network, blocked, active):
    result = dict(requested=requested, configuration="unprobed", catalogue="unprobed",
                  models={}, balance=account_observation(None), runtimeVerified=False,
                  meterVerified=False, cancellationVerified=False, paidCreditEnforcementVerified=False)
    if not requested:
        return result
    if active or blocked:
        return result | dict(configuration="deferred", catalogue="deferred")
    try:
        preview = native.install(root, team, check_host=True)["host"]
        result.update(configuration="matched" if preview["settingsMatch"] else "unconfirmed",
                      configurationIssues=preview.get("blockers", []))
    except PROBE_ERRORS:
        result["configuration"] = "unavailable"
    if not network:
        return result | dict(catalogue="denied-by-profile")
    try:
        advertised = host.signed_in(team, read_limits=True)
        models = {}
        for worker in [team["lead"], *team["specialists"].values()]:
            model, effort = worker["model"], worker["reasoningEffort"]
            if effort in advertised["models"].get(model, ()):
                models.setdefault(model, set()).add(effort)
        models = {model: sorted(efforts) for model, efforts in models.items()}
        result.update(catalogue="observed", models=models,
                      balance=account_observation(advertised.get("rateLimits")))
    except PROBE_ERRORS:
        result["catalogue"] = "unavailable"
    return result


def github_main():
    from lts_research.lts.network import attempt
    with attempt("github","read",10) as measured, closing(HTTPSConnection("api.github.com", timeout=10)) as connection:
        connection.request("GET", f"/repos/{UPSTREAM}/git/ref/heads/main",
                           headers={"User-Agent": "lts-research-engine", "Accept": "application/vnd.github+json"})
        response = connection.getresponse()
        measured.http(response)
        check(response.status == 200, "GitHub revision unavailable.")
        raw = response.read(65537)
        check(len(raw) <= 65536, "GitHub response too large.")
        ref = parse(raw)
        check(ref["ref"] == "refs/heads/main" and ref["object"]["type"] == "commit", "Unexpected GitHub ref.")
        return sha(ref["object"]["sha"])


def wiki_revision():
    return sha(parse(PublicWiki.request("/api/info"))["ltsCommit"])


def providers_for(permissions, catalogue, *, probe):
    providers = {name: dict(policy=policy, evidence="unprobed" if policy == "eligible" else "disabled")
                 for name, policy in permissions["providers"].items()}
    if permissions["providers"]["sqlite"] == "eligible":
        providers["sqlite"]["evidence"] = catalogue
    granted = {provider for role in permissions["roles"].values() for route in role["operations"].values()
               for provider in [route["primary"], *route["fallbacks"]]}
    if probe:
        for name, read in (("wiki-http", wiki_revision), ("github-evidence", github_main)):
            if permissions["network"] and name in granted and providers[name]["policy"] == "eligible":
                try:
                    providers[name].update(evidence="revision-observed", revision=read())
                except PROBE_ERRORS:
                    providers[name]["evidence"] = "unavailable"
    return providers


def roster(run, observations, observed, active, tokens, *, periodic=False):
    workers = {}
    for role, worker in run["team"]["workers"].items():
        model, effort = worker["model"], worker["reasoningEffort"]
        viable = worker["status"] == "eligible" and bool(worker["moduleRole"] or role == "ci_reader")
        availability = ("unprobed" if observed["catalogue"] != "observed" else
                        "advertised" if effort in observed["models"].get(model, ()) else "unavailable")
        entry = dict(model=model, reasoningEffort=effort, policyStatus=worker["status"],
                     policyEligible=viable, moduleRole=worker["moduleRole"], availability=availability,
                     runtimeVerified=False)
        if role != "lead":
            samples = observations.get(role, [])
            entry["startup"] = dict(defaultTokens=STARTUP, measuredMaximum=max(samples, default=None),
                                    observations=len(samples), effectiveTokens=max([STARTUP, *samples]))
        workers[role] = entry
    reviewer = workers.get("proof_reviewer")
    startup = reviewer["startup"]["effectiveTokens"] if reviewer else None
    review_min = startup + 500 if startup is not None else None
    share = 1 if periodic else 5
    pool = tokens // share if tokens is not None else None
    tracked = []
    if active:
        if not active.get("transportLost"):
            tracked.append("lead")
        tracked.extend(task["role"] for task in active["tasks"].values() if task["status"] == "running")
    policy_limit = min(run["team"]["effectiveLimit"], sum(w["policyEligible"] for w in workers.values()))
    advertised_limit = None
    if observed["catalogue"] == "observed":
        advertised_limit = min(policy_limit, sum(w["policyEligible"] and w["availability"] == "advertised"
                                                for w in workers.values())) if workers["lead"]["availability"] == "advertised" else 0
    return workers, dict(savedLimit=run["team"]["requested"], policyLimit=policy_limit,
                         advertisedLimit=advertised_limit, effectiveLimit=policy_limit, verifiedLimit=None, isolatedLeadLimit=1,
                         sessionLimit=active["limit"] if active else None, trackedActiveRoles=tracked,
                         trackedActiveAgents=len(tracked), liveActiveAgents=None), dict(
        policyEligible=bool(reviewer and reviewer["policyEligible"]), workTokens=None if periodic else 500,
        minimumReservation=None if periodic else review_min,
        minimumRoundTokens=review_min * share if review_min is not None else None,
        effectivePool=pool, fits=bool(reviewer and reviewer["policyEligible"] and
                                     (periodic if pool is None else pool >= review_min)))


def extend(data, root, run, profile, team, active, archive, catalogue, observations, *,
           effective, assignment, probe, archive_authorized, operation):
    checks = data["checks"]
    project_blocked = data["status"] == "blocked"

    def add(code, status, reason, action):
        checks.append(dict(code=code, status=status, reason=reason, action=action))

    config_blocked = any(c["status"] == "blocked" and c["code"] in ("setup", "mcp", "history", "sources") for c in checks)
    observed = observe(root, team["settings"], probe, run["permissions"]["network"], config_blocked, active)
    providers = providers_for(run["permissions"], catalogue,
                              probe=probe and data["subject"] == "math" and not config_blocked and not active)
    from .journey import pending, receipt
    from .preferences import approval, mixed_discovery, statement_approval
    from lts_research.lts.statements import requested
    trial = receipt(root)
    delivery_mode, periodic = approval(root, run, trial)
    delivery_mode = delivery_mode or "research-only"
    target = data["target"] or pending(root, trial)
    data["mixedDiscovery"] = data["subject"] == "math" and mixed_discovery(root, run, trial, target)
    if requested(target) and (not periodic or
            (delivery_mode == "autonomous" and not statement_approval(root, run, trial))):
        add("statement-scope", "blocked", "Statement research requires periodic checks and the selected scope.",
            "Confirm periodic Research only or Autonomous including new statements once after the trial.")
    workers, concurrency, review = roster(run, observations, observed, active, effective["tokens"], periodic=periodic)
    data["delegation"]["review500Fits"] = review["fits"]
    data["delegation"]["sharedBudget"] = periodic
    archive_blocked = data["privateAutoPR"] and not archive_authorized
    if archive_blocked:
        add("archive-authority", "blocked", "This assignment lacks authority for the configured private PR.",
            "Obtain explicit authority for the private archive PR before dispatch.")
    if probe and observed["configuration"] in ("unavailable", "unconfirmed"):
        add("host-config", "required", "The isolated app-server did not confirm the intended configuration.",
            "Check the trusted runtime and project configuration.")
    if probe and observed["catalogue"] in ("unavailable", "denied-by-profile"):
        add("provider", "required", "Signed-in catalogue and account metadata unavailable on this route.",
            "Use trusted controller observations within the active profile permissions.")
    for name in ("wiki-http", "github-evidence"):
        if providers[name]["evidence"] == "unavailable":
            add(name, "warning", "Public revision metadata could not be verified.",
                "Obtain the required pinned evidence through an authorized route.")
    for role, worker in workers.items():
        if worker["availability"] == "unavailable":
            add("model-" + role, "blocked" if role == "lead" else "warning",
                f"The signed-in catalogue omits {worker['model']} / {worker['reasoningEffort']}.",
                f"Verify the {role} assignment on the selected host before using it.")
    quota = observed["balance"]
    remaining = quota["remaining"]
    if quota["status"] == "observed" and remaining <= effective["reserve"]:
        quota = observed["balance"] = quota | dict(status="blocked", reason="Weekly reserve reached.")
    balance_check = next(c for c in checks if c["code"] == "balance")
    balance_check.update(status={"blocked": "blocked", "observed": "ok", "unknown": "required"}[quota["status"]],
                         reason=quota["reason"])
    if quota["status"] == "blocked" and remaining is not None:
        balance_check["action"] = ("Wait for the weekly reset and probe again." if remaining <= effective["reserve"]
                                   else "Wait for the exhausted window to reset and probe again.")
    if review["policyEligible"] and effective["tokens"] is not None and not review["fits"]:
        add("review-budget", "warning", "Independent review estimate exceeds available tokens.",
            "Use a lead-only first test and report independent review as pending.")
    if catalogue == "absent":
        add("catalogue", "warning", "No local catalogue is installed.", "Use the authorized discovery route.")
    blocking = any(c["status"] == "blocked" and c["code"] != "resume" for c in checks)
    research_status = "resume-required" if active else "blocked" if blocking else "awaiting-host"
    inspection_status = "blocked" if config_blocked else "ready"
    status = research_status if operation == "research" else inspection_status
    priorities = {"resume": 0, "setup": 10, "history": 11, "sources": 12, "mcp": 55,
                  "archive-authority": 14, "budget": 15, "host-config": 20, "provider": 21,
                  "model-lead": 22, "host": 23, "balance": 24, "evidence": 30, "inputs": 31}
    actions = [c for c in checks if c["status"] != "ok"]
    actions.sort(key=lambda c: (c["code"] != "resume", c["status"] != "blocked", priorities.get(c["code"], 50)))
    for priority, item in enumerate(actions, 1):
        item["priority"] = priority
    data["budgetControl"] = "periodic" if periodic else "enforced"
    if periodic:
        requirement = next(c for c in checks if c["code"] == "host")
        requirement.update(reason="Periodic Codex checks approved. A turn can cross the reserve.",
                           action="Continue in the current conversation with the saved delivery mode.")
    policy_file = project.local(root, setup.POLICY).exists()
    next_action = actions[0]["action"] if operation == "research" else next(
        (item["action"] for item in actions if item["status"] == "blocked" and
         item["code"] in ("setup", "mcp", "history", "sources")), None)
    data.update(status=status, operation=operation, projectBlocked=project_blocked, nextAction=next_action,
                settings=dict(savedPolicy=data["policy"] if policy_file else None, defaults=setup.DEFAULT,
                              effectivePolicy=effective, assignment=assignment,
                              policySource=setup.POLICY if policy_file else "defaults",
                              selectionSource=setup.POLICY,
                              selectionDefaults={k: DEFAULTS[k] for k in ("researchMode", "searchStrategy")},
                              team={k: team[k] for k in ("source", "revision", "id")},
                              profile={k: profile[k] for k in ("source", "revision", "id")}),
                workers=workers, concurrency=concurrency, independentReview=review,
                hostEvidence=observed, providerStatus=observed["catalogue"],
                providers=providers,
                localCatalogue=catalogue, vault=dict(access=run["permissions"]["storage"], status=data["history"],
                                                     writeVerified=False),
                openSession={key: active[key] for key in ("model", "effort", "tokens", "reserve", "deadline")}
                if active else None,
                archive=dict(configured=bool(archive), automatic=data["privateAutoPR"],
                             autoMerge=bool(archive and archive.get("autoMerge")),
                             authorized=bool(data["privateAutoPR"] and archive_authorized)),
                publicSubmission=dict(enabled=effective["publicSubmission"], authorized=False, mode=delivery_mode,
                                      projectApproved=delivery_mode == "autonomous"),
                operations=dict(localInspection=inspection_status, research=research_status,
                                hostBinding="awaiting-host", targetEvidence="awaiting-evidence",
                                independentReview=("blocked" if not review["fits"] or
                                                   workers["proof_reviewer"]["availability"] == "unavailable"
                                                   else "awaiting-host")))
    if active:
        data["operations"]["closeout"] = "resume-required"


def render(data):
    settings = data["settings"]

    def value(v):
        return "unknown" if v is None else str(v).lower() if isinstance(v, bool) else str(v)

    lines = [f"LTS {data['operation']} readiness [{data['status']}]", data["project"],
             f"{data['profile']} / {data['team']} / {data['mode']} / {data['strategy']}",
             f"Default {data['defaultSubject']} / readiness for {data['subject']} / {data['target'] or 'discovery'}",
             f"Budget control  {data['budgetControl']}",
             f"Policy source {settings['policySource']}, selection source {settings['selectionSource']}",
             f"Profile source {settings['profile']['source']}, team source {settings['team']['source']}"]
    if "handoff" in data:
        lines.append("Next action  "+data["handoff"]["nextAction"])
    if data["mixedDiscovery"]:
        lines.append("Automatic choice between proof work and first statements.")
    if data["nextAction"] is not None:
        lines.insert(2, f"Next action  {data['nextAction']}")
    uncapped = data["budgetControl"] == "periodic" and settings["effectivePolicy"]["tokens"] is None
    for field in ("tokens", "seconds", "reserve"):
        if field == "tokens" and uncapped:
            lines.append("tokens  measured, no aggregate cap")
            continue
        saved = settings["savedPolicy"]
        values = (settings["defaults"][field], saved[field] if saved else None,
                  settings["assignment"].get(field), settings["effectivePolicy"][field])
        lines.append(f"{field}  default {value(values[0])}, saved {value(values[1])}, "
                     f"assignment {value(values[2])}, effective {value(values[3])}")
    for role, worker in data["workers"].items():
        startup = worker.get("startup")
        line = (f"{role}  {worker['model']} / {worker['reasoningEffort']}, {worker['availability']}, "
                f"policy eligible {value(worker['policyEligible'])}")
        if startup:
            line += (f", startup {startup['effectiveTokens']} tokens "
                     f"(measured maximum {value(startup['measuredMaximum'])}, {startup['observations']} observations)")
        lines.append(line)
    c, h, r = data["concurrency"], data["hostEvidence"], data["independentReview"]
    weekly = h["balance"]["remaining"]
    percentage = "unknown" if weekly is None else f"{weekly}%"
    delivery = ("Autonomous approved for this project. Submit eligible work automatically after review and preflight."
                if data["publicSubmission"]["projectApproved"] else "Research only. Public submission disabled.")
    archive = "Private archive PRs disabled."
    if data["privateAutoPR"]:
        archive = ("Private archive PRs authorized." if data["archive"]["authorized"]
                   else "Private archive PRs require separate approval.")
        if data["archive"]["autoMerge"]:
            archive += " Includes verified squash merges to research-vault."
    lines += [f"Concurrency  saved {c['savedLimit']}, effective policy {c['effectiveLimit']}, "
                    f"catalogue {value(c['advertisedLimit'])}, verified limit {value(c['verifiedLimit'])}, "
                    f"tracked active {c['trackedActiveAgents']}, live active {value(c['liveActiveAgents'])}",
                    (f"Independent review  shared round budget, no individual cap, fits {value(r['fits'])}"
                     if data["budgetControl"] == "periodic" else
                     f"Independent review  {r['workTokens']} work tokens, minimum reservation {value(r['minimumReservation'])}, "
                     f"pool {value(r['effectivePool'])}, fits {value(r['fits'])}"),
                    f"Host  configuration {h['configuration']}, catalogue {h['catalogue']}, "
                    f"weekly remaining {percentage}, runtime verification pending",
                    f"Vault {data['vault']['status']} ({data['vault']['access']}), local catalogue {data['localCatalogue']}",
                    f"Archive configured {value(data['archive']['configured'])}. {archive}",
                    delivery, "Paid credits disabled by policy; local Lean " + ("opt-in requested" if data.get("localLean") else "off")]
    if h["balance"]["resetsAt"] is not None:
        reset = datetime.fromtimestamp(h["balance"]["resetsAt"]).astimezone()
        lines.append(f"Weekly reset  {reset.isoformat(timespec='seconds')}")
    lines.extend(f"{name}  {status}" for name, status in data["operations"].items())
    if data["openSession"]:
        active = data["openSession"]
        lines.append(f"Open session  {active['model']} / {active['effort']}, "
                     f"{active['tokens']} tokens, {active['reserve']}% reserve")
    lines.extend(f"{name}  {provider['policy']}, evidence {provider['evidence']}"
                 for name, provider in data["providers"].items() if provider["policy"] != "disabled")
    for item in sorted(data["checks"], key=lambda c: c.get("priority", 0)):
        action = f" {item['action']}" if "priority" in item else ""
        priority = f"{item['priority']}. " if "priority" in item else ""
        lines.append(f"{priority}{item['status']} {item['code']} {item['reason']}{action}")
    return "\n".join(lines)
