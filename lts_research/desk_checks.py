"""Desk advice and bounded ancestor checks. No lease, ranking or authority to submit."""
from collections import Counter
import re

from . import desk_observer, project
from .config import check, parse
from .ledger import canonical, digest
from .verification import UPSTREAM

DEFAULT_WEIGHTS = dict(step=3, open=3, formalize=4)
# Only explicit mixes can include next or warmup routes. They share one weight.
WEIGHTS = dict(DEFAULT_WEIGHTS, other=1)
STEP = re.compile(r"\.R[1-9][0-9]*\.H[1-9][0-9]*$")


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


def recommend(data, allowed):
    """Largest weighted deficit over authorized groups. Empty requests count too."""
    def group(route):
        return route if route in WEIGHTS else "other"

    check(bool(allowed), "Specify permitted routes.")
    groups = {group(r) for r in allowed}
    items = data.get("items", [])
    counts = Counter(r["route"] for r in [*items, *data.get("empty", [])] if r["route"] in allowed)
    loads = Counter()
    for route, count in counts.items():
        loads[group(route)] += count
    weight = sum(WEIGHTS[g] for g in groups)
    turns = sum(counts.values()) + 1
    options = list(dict.fromkeys(allowed))
    repeated = len(items) >= 2 and all(duplicate(i) for i in items[-2:])
    if repeated and len(options) > 1 and items[-1]["route"] == items[-2]["route"] in options:
        options.remove(items[-1]["route"])

    def priority(route):
        g = group(route)
        return turns * WEIGHTS[g] - loads[g] * weight, -counts[route]

    return dict(route=max(options, key=priority), requests=turns-1, diverted=len(options) < len(set(allowed)))


def duplicate(item):
    return item["stage"] == "skip" and desk_observer.cause(item) == "duplicate"


def paths(target, statement):
    check(len(target) <= 200 and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", target), "Invalid ID.")
    if statement:
        return ["statements/" + target + ".lean"]
    result = []
    while True:
        result.append("proofs/" + target + ".lean")
        match = STEP.search(target)
        if not match:
            return result
        target = target[:match.start()]


def screen(data, route, target, revision, response=None):
    """Bind response aliases to the complete request, including paths with null objects."""
    check(re.fullmatch("[0-9a-f]{40}", revision), "Pin main.")
    statement = route == "formalize"
    files = paths(target, statement)
    try:
        seen = [n for n, i in enumerate(data.get("items", []), 1)
                if i["target"] == target and (i["route"] == "formalize") == statement
                and (duplicate(i) or i["stage"] == "submitted")]
    except (KeyError, TypeError, AttributeError):
        seen = None
    result = dict(revision=revision, paths=files, prior=seen, status="unknown")
    if seen is None:
        result["warning"] = "Prior assignment history unavailable. Check official receipts."
    objects = {"p"+digest((revision+":"+p).encode())[:24]: p for p in files}
    if response is None:
        owner, name = UPSTREAM.split("/")
        entries = " ".join(f'{key}:object(expression:"{revision}:{path}"){{__typename oid}}'
                           for key, path in objects.items())
        query = (f'query {{repository(owner:"{owner}",name:"{name}"){{nameWithOwner '
                 'ref(qualifiedName:"refs/heads/main"){target{oid}} ' + entries + '}}')
        return dict(result, query=query)
    try:
        reply = parse(response)
        repo = reply["data"]["repository"]
        if reply.get("errors") or repo["nameWithOwner"] != UPSTREAM:
            return result
        head = repo["ref"]["target"]["oid"]
        if not re.fullmatch("[0-9a-f]{40}", head):
            return result
        hits = []
        for key, path in objects.items():
            blob = repo[key]
            if blob is not None:
                if blob["__typename"] != "Blob" or not re.fullmatch("[0-9a-f]{40}", blob["oid"]):
                    return result
                hits.append(path)
        if head != revision:
            return dict(result, refresh=screen(data, route, target, head))
        return dict(result, status="duplicate" if hits else "clear", hits=hits)
    except (ValueError, KeyError, TypeError):
        return result


def live_screen(data, route, target, revision, client):
    """Repeat only the exact public path query when the returned head moved."""
    plan = screen(data, route, target, revision)
    for attempt in range(1, 4):
        response = client.metadata("graphql", "-f", "query=" + plan["query"])
        result = screen(data, route, target, plan["revision"], canonical(response))
        result["reads"] = attempt
        if "refresh" not in result:
            break
        plan = result["refresh"]
    return result
