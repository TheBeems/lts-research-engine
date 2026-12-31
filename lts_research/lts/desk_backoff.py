"""Shared by chat and the standalone desk guard. No network or scheduling."""
from datetime import datetime
import json
from math import ceil, isfinite
import os
from pathlib import Path
import time

from lts_research.config import INCIDENT_LIMIT, RETRY_DELAYS as DELAYS


def policy(consecutive, only_1102):
    if type(consecutive) is not int or consecutive < 1 or type(only_1102) is not bool:
        raise ValueError("Invalid desk streak")
    if only_1102:
        return False, DELAYS[min(consecutive, len(DELAYS)) - 1]
    return consecutive >= INCIDENT_LIMIT, 0


def remaining(delay, failed_at, now):
    return max(0, ceil(failed_at + delay - now)) if delay else 0


def assignment_pause(status, content_type, body, observed_at, retry_after=None, *,
                     direct_next=False, clock=time.time):
    """Classify a directly observed, definitive assignment refusal, offline.

    No retry, lease update, incident reset or publication authority. The Lead's
    existing guard owns the wait and all subsequent permission checks.
    """
    from lts_research.config import check, fields, parse
    from lts_research.lts.desk_busy import retry_at

    now = clock()
    check(direct_next is True and type(status) is int and status == 503
          and isinstance(content_type, str) and 0 < len(content_type) <= 256
          and all(0x20 <= ord(c) <= 0x7e for c in content_type)
          and content_type.split(";", 1)[0].strip().lower() == "application/json",
          "Require the actual direct official next HTTP 503 JSON response.")
    check(type(observed_at) is int and 0 < observed_at <= now,
          "Invalid direct assignment observation time.")
    check(isinstance(body, bytes) and 0 < len(body) <= 65536,
          "Missing or oversized assignment response.")
    data = parse(body)
    fields(data, ("error",), ("hint",))
    check(data["error"] == "steps_paused" and isinstance(data.get("hint", ""), str),
          "Not a confirmed steps_paused assignment response.")
    # Reuse the established 120-second preference and valid Retry-After
    # handling, not the named-desk busy classifier or its retry authority.
    due = retry_at(observed_at, retry_after)
    return dict(status="assignment-paused", reason="steps_paused",
                retryAt=due, delaySeconds=due-observed_at,
                remainingSeconds=remaining(due-observed_at, observed_at, now),
                assignmentCreated=False, countsAsIncident=False, countsAsEmpty=False,
                preserveLeases=True, authorizesRetry=False)


def reset_once(snapshot, marker: Path, ids, latest_response, wait_seconds, save_streak,
               *, only_1102=False):
    """Locked guard verifies authority, account, pending state and all 1102 receipts."""
    if (snapshot["visibleLease"] is not False or snapshot["localLeases"] != 0
            or snapshot["complete"] is not True):
        raise ValueError("Possible active lease or incomplete check. Counter unchanged.")
    if marker.exists():
        return
    now = time.time()
    if snapshot["asOf"] is not None:
        stamp = datetime.fromisoformat(snapshot["asOf"])
        if stamp.tzinfo is None or stamp.timestamp() > now:
            raise ValueError("Invalid profile time. Counter unchanged.")
    elif snapshot.get("groupedActivity") is not True:
        raise ValueError("Missing profile time. Counter unchanged.")
    if ids:
        if not isfinite(latest_response) or not 0 < latest_response <= now:
            raise ValueError("Invalid incident time. Counter unchanged.")
        if wait_seconds != 0:
            raise ValueError(f"Desk backoff: wait {wait_seconds} seconds. Counter unchanged.")
        _, delay = policy(len(ids), only_1102)
        if remaining(delay, latest_response, now):
            raise ValueError("Desk backoff still active. Counter unchanged.")
    # Record intent first so a crash cannot clear a later incident on resume.
    marker.parent.mkdir(mode=0o700, exist_ok=True)
    with marker.open("x") as file:
        json.dump(dict(snapshot, previous=ids, checked=int(now), only1102=only_1102), file)
        file.flush()
        os.fsync(file.fileno())
    if ids:
        save_streak([])
    snapshot.update(previousCount=len(ids), consecutive=0)
