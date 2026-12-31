"""Validate one named assignment transcript offline. No calls, secrets or permissions."""

from lts_research.config import check, fields
from lts_research.lts.mcp_catalog import OFFICIAL, RESTRICTED

# No implicit client switch or retry. The last confirmed transition owns the next step.
TRANSITIONS = {
    "idle": {"workspace": "screened"},
    "screened": {"claim": "claim-pending"},
    "claim-pending": {"confirmed": "active", "refused": "closed"},
    "active": {"beat": "beat-pending", "reviewed": "reviewed", "release": "release-pending"},
    "beat-pending": {"continue": "active", "stop": "stopped"},
    "reviewed": {"checked": "checked", "beat": "beat-pending", "release": "release-pending"},
    "checked": {"prepare": "prepared", "beat": "beat-pending", "release": "release-pending"},
    "prepared": {"signed": "signed", "beat": "beat-pending", "release": "release-pending"},
    "signed": {"submit": "submit-pending", "beat": "beat-pending", "release": "release-pending"},
    "submit-pending": {"receipt": "received"},
    "received": {"release-submitted": "release-pending"},
    "stopped": {"release": "release-pending"},
    "release-pending": {"released": "closed"},
    "closed": {},
}
METHOD = {"claim": "lts_claim_problem", "beat": "lts_beat", "prepare": "lts_prepare_submission",
          "submit": "lts_submit_proof", "release": "lts_release_problem", "release-submitted": "lts_release_problem"}


def policy():
    return dict(automatic="oma", named="oma", delivery="existing", officialActions="replay-only",
                blocked=sorted(name for group in RESTRICTED[OFFICIAL].values() for name in group))


def replay(data):
    fields(data, ("target", "events"))
    target = data["target"]
    events = data["events"]
    check(isinstance(target, str) and target.strip() and isinstance(events, list)
          and len(events) <= 500, "Expected one named simulation.")
    state, actions = "idle", []
    for event in events:
        fields(event, ("target", "event"))
        step = event["event"]
        check(event["target"] == target and isinstance(step, str), "Assignment changed.")
        if step in ("timeout", "restart"):
            check(state.endswith("-pending"), "Only replay interrupted calls with a pending intent.")
            continue
        check(step in TRANSITIONS[state], "Unsafe sequence. Reconcile the original client and receipt.")
        state = TRANSITIONS[state][step]
        if step in METHOD:
            actions.append(METHOD[step])
    return dict(state=state, reconcile=state.endswith("-pending"), simulated=actions,
                dispatched=False, authorized=False)
