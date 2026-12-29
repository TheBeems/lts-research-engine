"""Shared by chat and the standalone desk guard. No network or scheduling."""
from math import ceil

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
