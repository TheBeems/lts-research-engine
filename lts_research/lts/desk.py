"""Desk advice and bounded ancestor checks. No lease, ranking or authority to submit."""
from collections import Counter
import re

from lts_research.evaluation import desk_observer
from lts_research import project
from lts_research.config import check, parse
from lts_research.config import DESK_WEIGHTS as DEFAULT_WEIGHTS
# Only explicit mixes can include next or warmup routes. They share one weight.
def history(root, access, key, *, optional=False):
    check(re.fullmatch("[0-9]{8}-[a-z0-9]{1,24}", key), "Use YYYYMMDD-suffix.")
    if access["storage"] != "vault":
        return {}
    try:
        path = project.local(root, f"vault/chat/{key}.json")
        return parse(path.read_bytes()) if path.exists() else {}
    except (OSError, ValueError):
        if not optional:
            raise
        return None


def adaptive_goals(items, empty, exact=()):
    """Accrue percentage targets prospectively so a change never erases past demand."""
    goals, sample = Counter(), []
    mix = {route: 10*w for route, w in DEFAULT_WEIGHTS.items()}
    # Unpositioned historical waits count at the last known mix.
    waits = Counter(r.get("afterItems", len(items)) for r in empty if r["route"] in mix)
    for position, row in enumerate(items):
        if waits[position]:
            goals.update({r: waits[position]*w for r, w in mix.items()})
        if row["route"] not in mix:
            continue
        goals.update(mix)
        if row["route"] == "formalize":
            sample = (sample + [position in exact or desk_observer.exact_skip(row)])[-10:]
            if len(sample) >= 5:
                hits = sum(sample)
                share = 10 if hits*5 > len(sample)*4 else 20 if hits*2 >= len(sample) else 40
                mix = dict(step=50-share//2, open=50-share//2, formalize=share)
    turns = 1 + waits[len(items)]
    goals.update({r: turns*w for r, w in mix.items()})
    return goals, dict(weights=mix, sample=len(sample), exactSkips=sum(sample))


def recommend(data, allowed, *, adaptive=False, weights=DEFAULT_WEIGHTS, steps_paused=False):
    """Largest weighted deficit over authorized groups. Empty requests count too."""
    weights = dict(weights, other=1)
    def group(route):
        return route if route in weights else "other"

    check(bool(allowed), "Specify permitted routes.")
    groups = {group(r) for r in allowed}
    items = data.get("items", [])
    counts = Counter(r["route"] for r in [*items, *data.get("empty", [])] if r["route"] in allowed)
    loads = Counter()
    for route, count in counts.items():
        loads[group(route)] += count
    weight = sum(weights[g] for g in groups)
    turns = sum(counts.values()) + 1
    options = list(dict.fromkeys(allowed))
    repeated = len(items) >= 2 and all(duplicate(i) for i in items[-2:])
    if repeated and len(options) > 1 and items[-1]["route"] == items[-2]["route"] in options:
        options.remove(items[-1]["route"])

    detail = {}
    if adaptive:
        check(weights == dict(DEFAULT_WEIGHTS, other=1), "Adaptive advice requires default weights.")
        check(set(allowed) == set(DEFAULT_WEIGHTS), "Adaptive advice requires the default three routes.")
        goals, detail = adaptive_goals(items, data.get("empty", []), set(data.get("exactSkips", [])))

    def priority(route):
        if adaptive:
            return goals[route] - 100*counts[route], -counts[route]
        g = group(route)
        return turns * weights[g] - loads[g] * weight, -counts[route]

    route = max(options, key=priority)
    if steps_paused and route == "step" and "open" in options and priority("step")[0] == priority("open")[0]:
        route = "open"
    return dict(route=route, requests=turns-1, diverted=len(options) < len(set(allowed)), **detail)


def duplicate(item):
    return item["stage"] == "skip" and desk_observer.cause(item) == "duplicate"
