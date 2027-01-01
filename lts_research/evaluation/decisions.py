"""Observe a frozen choice and project later receipts. Never choose or dispatch a worker."""
import math

from lts_research.config import WORKERS, check, choice, fields, fingerprint, selections
from lts_research.skills.experiments import card
from lts_research.lts.verification import Scope, positive


def enabled(run):
    p = run["permissions"]
    return p["storage"] == "vault" and p["learning"] in ("observe", "evolve")


def context(run):
    """Exclude profile names and revisions. Keep effective permissions, strategy and roster."""
    return dict(modules=run["moduleDigest"], mode=run["researchMode"], strategy=run["searchStrategy"],
                team=run["teamDigest"], capacity=run["team"]["effectiveLimit"])


def validate_decision(d):
    fields(d, ("experiment", "family", "construction", "root", "objective", "eligible", "arm",
               "forecast", "seen", "policyVersion", "randomized", "tokenCap", "secondsCap",
               "seconds", "allowance", "dependency", "violation", "teamTokens", "scope"))
    for name in ("experiment", "family", "construction", "root", "policyVersion", "dependency"):
        check(isinstance(d[name], str) and d[name].strip(), "Missing study identity.")
    choice(d["objective"], ("root", "reduction"), "objective")
    check(all(positive(d[k]) for k in ("seen", "tokenCap", "secondsCap")), "Invalid caps or time.")
    check(all(type(d[k]) is bool for k in ("violation", "randomized")), "Missing assignment flags.")
    check(type(d["forecast"]) in (int, float) and 0 <= d["forecast"] <= 1, "Invalid forecast.")
    for name in ("seconds", "allowance", "teamTokens"):
        value = d[name]
        check(value is None or type(value) in (int, float) and math.isfinite(value) and value >= 0,
              "Invalid cost.")
    check(d["teamTokens"] is None or type(d["teamTokens"]) is int, "Invalid token count.")
    if d["scope"] is not None:
        Scope(**d["scope"])


def capture(run, item, decision):
    check(enabled(run), "Learning disabled.")
    validate_decision(decision)
    actor = item["actor"]
    role = actor["role"]
    module = "lead" if role == "lead" else WORKERS.get(role)
    skills = run["permissions"]["roles"].get(module, {}).get("skills", [])
    selections(decision["eligible"], skills, "eligible guide")
    choice(decision["arm"], decision["eligible"], "chosen guide")
    usage = item["usage"]
    if decision["teamTokens"] is not None:
        known = sum(usage[k] for k in ("input", "output") if usage[k] is not None)
        check(decision["teamTokens"] >= known, "Missing worker cost.")
    versions = {s: fingerprint(card(s)) for s in sorted(decision["eligible"])}
    cohort = dict(context(run), role=role, model=actor["model"], effort=actor["effort"], versions=versions)
    return dict(v=1, decision=decision, cohort=cohort, profile=run["profileId"],
                revision=run["profileRevision"], choice=decision["arm"])
