"""Shared by chat and the standalone desk guard. No network or scheduling."""
from datetime import datetime
import json
from math import ceil, isfinite
import os
from pathlib import Path
import time

INCIDENT_LIMIT = 3
DELAYS = (30, 30, 60, 120, 180, 240, 300, 420, 420)
MAX_ATTEMPTS = len(DELAYS) + 1


def policy(consecutive, only_1102):
    if type(consecutive) is not int or not 1 <= consecutive <= MAX_ATTEMPTS or type(only_1102) is not bool:
        raise ValueError("Invalid desk streak")
    stop = consecutive >= (MAX_ATTEMPTS if only_1102 else INCIDENT_LIMIT)
    return stop, DELAYS[consecutive-1] if only_1102 and not stop else 0


def remaining(delay, failed_at, now):
    return max(0, ceil(failed_at + delay - now)) if delay else 0


def reset_once(snapshot, marker: Path, ids, latest_response, wait_seconds, save_streak,
               *, carry_1102=False):
    """Locked guard verifies authority, account, pending state and all 1102 receipts."""
    if (snapshot["visibleLease"] is not False or snapshot["localLeases"] != 0
            or snapshot["complete"] is not True):
        raise ValueError("Possible active lease or incomplete check. Counter unchanged.")
    if marker.exists():
        return
    now = time.time()
    stamp = datetime.fromisoformat(snapshot["asOf"])
    if stamp.tzinfo is None or stamp.timestamp() > now:
        raise ValueError("Invalid profile time. Counter unchanged.")
    carry = False
    if ids:
        if not isfinite(latest_response) or not 0 < latest_response <= now:
            raise ValueError("Invalid incident time. Counter unchanged.")
        if wait_seconds != 0:
            raise ValueError(f"Desk backoff: wait {wait_seconds} seconds. Counter unchanged.")
        if stamp.timestamp() <= latest_response:
            if carry_1102 is not True:
                raise ValueError("Activity is stale. No reset. Check for a newer snapshot.")
            stop, delay = policy(len(ids), True)
            if stop:
                raise ValueError("Incident limit. A newer snapshot is required.")
            if remaining(delay, latest_response, now):
                raise ValueError("Desk backoff still active. Counter unchanged.")
            carry = True
    # Consume the round's one reset opportunity even on carry. A crash may
    # leave a hold in place but a later check cannot clear a newer incident.
    marker.parent.mkdir(mode=0o700, exist_ok=True)
    with marker.open("x") as file:
        json.dump(dict(snapshot, previous=ids, checked=int(now), carried1102=carry), file)
        file.flush()
        os.fsync(file.fileno())
    if ids and not carry:
        save_streak([])
    snapshot.update(previousCount=len(ids), consecutive=len(ids) if carry else 0, carried1102=carry)
