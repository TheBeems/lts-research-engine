"""Recompute private advice from recent closed attempts. Never promote an outcome to a verdict."""
from collections import defaultdict
from contextlib import closing
import sqlite3

from .config import parse
from .project import local


def family(key):
    if key.startswith("statements/"):
        return key.split("/")[1].split("-")[0]
    return "step" if ".R" in key else "proof"


def advice(root, run):
    permissions = run["permissions"]
    if permissions["learning"] == "off" or permissions["storage"] != "vault":
        return {}
    path = local(root, "vault/sessions.sqlite")
    if not path.exists():
        return {}
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        rows = db.execute("SELECT data FROM research_sessions ORDER BY rowid DESC LIMIT 100")
        return learn((parse(row[0]) for row in rows), run["searchStrategy"])


def learn(states, strategy):
    # Keep one pseudo-success and one pseudo-failure to temper tiny samples.
    groups = defaultdict(lambda: [0, 0, 0])
    for state in states:
        attempt = state.get("exploration")
        if not (state.get("closed") and state.get("strategy") == strategy and attempt
                and attempt.get("version") == 1 and state.get("lesson")):
            continue
        for bucket in (family(attempt["key"]), attempt.get("skill")):
            if bucket:
                counts = groups[bucket]
                counts[0] += 1
                counts[1] += int(state["lesson"] == "reviewed")
                counts[2] += max(0, state["end"] - state["start"])
    return {name: dict(trials=n, reviewed=k, meanSeconds=round(seconds/n),
                       score=round((k+1)/(n+2)/(1+seconds/n/600), 4))
            for name, (n, k, seconds) in groups.items()}


def priority(stats, key):
    return -stats.get(key, {}).get("score", 0.5)
