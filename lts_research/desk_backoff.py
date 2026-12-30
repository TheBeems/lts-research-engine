"""Shared by chat and the standalone desk guard. No network or scheduling."""
from datetime import datetime
import json
from math import ceil, isfinite
import os
from pathlib import Path
import time

INCIDENT_LIMIT = 3
DELAYS = (30, 60, 120, 240, 300)


def policy(consecutive, only_1102):
    if type(consecutive) is not int or consecutive < 1 or type(only_1102) is not bool:
        raise ValueError("Invalid desk streak")
    if only_1102:
        return False, DELAYS[min(consecutive, len(DELAYS)) - 1]
    return consecutive >= INCIDENT_LIMIT, 0


def remaining(delay, failed_at, now):
    return max(0, ceil(failed_at + delay - now)) if delay else 0


def reset_once(snapshot, marker: Path, ids, latest_response, wait_seconds, save_streak,
               *, only_1102=False):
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
    if ids:
        if not isfinite(latest_response) or not 0 < latest_response <= now:
            raise ValueError("Invalid incident time. Counter unchanged.")
        if wait_seconds != 0:
            raise ValueError(f"Desk backoff: wait {wait_seconds} seconds. Counter unchanged.")
        _, delay = policy(len(ids), only_1102)
        if remaining(delay, latest_response, now):
            raise ValueError("Desk backoff still active. Counter unchanged.")
        if not only_1102 and stamp.timestamp() <= latest_response:
            raise ValueError("Activity is stale. No reset. Check for a newer snapshot.")
    # Record intent first so a crash cannot clear a later incident on resume.
    marker.parent.mkdir(mode=0o700, exist_ok=True)
    with marker.open("x") as file:
        json.dump(dict(snapshot, previous=ids, checked=int(now), only1102=only_1102), file)
        file.flush()
        os.fsync(file.fileno())
    if ids:
        save_streak([])
    snapshot.update(previousCount=len(ids), consecutive=0)
