"""Report current controller limits without starting or authorizing any model work."""
from math import isfinite
from time import time

from lts_research.config import check
from lts_research.config import allowance


_REQUIRED = {
    "scoped-token-stream": "A cooperating controller must own the complete lead and worker event feed.",
    "effective-settings": "Verify the effective model, effort and standard service tier on every bound thread.",
    "worker-isolation": "Bind each isolated worker to its reservation before its first turn.",
    "interruption": "Confirm interruption or termination on budget, deadline, cancellation and lost transport.",
    "terminal-usage": "Establish a final counter or preserve an explicit unknown after interruption or loss.",
    "included-only": "Enforce included allowance at execution time. A credit snapshot cannot enforce this.",
}


def _number(value):
    return type(value) is int or (type(value) is float and isfinite(value))


def _quota(limits, reserve, now, measured_at):
    if not (_number(now) and _number(measured_at) and 0 <= measured_at <= now <= measured_at + 300):
        return "missing-or-stale"
    if not isinstance(limits, dict):
        return "missing-or-stale"
    try:
        balance, reset = allowance(limits)
    except (ValueError, AttributeError, KeyError, TypeError):
        return "missing-or-unusable"
    if not _number(reserve) or not 0 <= reserve <= 100 or reset <= now:
        return "missing-or-unusable"
    bucket = (limits.get("rateLimitsByLimitId") or {}).get("codex", limits.get("rateLimits"))
    if (limits.get("ordinaryUsageAllowed") is not True or bucket.get("spendControlReached") is True
            or bucket["credits"].get("unlimited") is True):
        return "included-usage-unconfirmed"
    return "above-reserve" if balance > reserve else "reserve-reached"


def assess_host(runtime, *, catalogue=None, limits=None, reserve=0, now=None, measured_at=None):
    """Assess the installed integration. Account observations never establish controller controls.

    The runtime identifier selects a known implementation, not a configurable set
    of capabilities. Pass sanitized host.signed_in catalogue output and the direct
    rate-limit response only for diagnostic context. No account values are returned.
    """
    check(runtime in ("desktop", "codex-stdio"), "Unknown research host implementation.")
    matched = (isinstance(catalogue, dict) and catalogue.get("source") == "signed-in"
               and catalogue.get("catalogueMatch") is True
               and catalogue.get("unsupported") == [])
    quota = _quota(limits, reserve, time() if now is None else now, measured_at)
    bridge = ("No scoped event bridge is available from the active Desktop conversation."
              if runtime == "desktop" else
              "The current stdio adapter runs one isolated probe at a time. A team controller is required.")
    blockers = {"controller": bridge, **_REQUIRED}
    if not matched:
        blockers["model-catalogue"] = "Read the current signed-in catalogue for the selected roster."
    if quota != "above-reserve":
        blockers["weekly-allowance"] = "Check that the current weekly allowance is above the required reserve."
    return dict(runtime=runtime, ready=not blockers, blockers=blockers,
                catalogue="advertised-match" if matched else "unconfirmed", weeklyAllowance=quota)


def require_host(runtime, **observations):
    """Reject automatic research with the current unverified controller implementations."""
    result = assess_host(runtime, **observations)
    check(result["ready"], "Automatic research host blocked: " + ", ".join(result["blockers"]) + ".")
    return result
