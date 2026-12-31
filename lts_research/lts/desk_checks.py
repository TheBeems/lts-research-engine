"""Desk advice and bounded ancestor checks. No lease, ranking or authority to submit."""
from collections import Counter
import re

from lts_research.evaluation import desk_observer
from lts_research import project
from lts_research.config import check, parse
from lts_research.ledger import canonical, digest
from lts_research.lts.verification import UPSTREAM

from lts_research.config import DESK_WEIGHTS as DEFAULT_WEIGHTS
# Only explicit mixes can include next or warmup routes. They share one weight.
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


def adaptive_goals(items, empty):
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
            sample = (sample + [desk_observer.exact_skip(row)])[-10:]
            if len(sample) >= 5:
                hits = sum(sample)
                share = 10 if hits*5 > len(sample)*4 else 20 if hits*2 >= len(sample) else 40
                mix = dict(step=50-share//2, open=50-share//2, formalize=share)
    turns = 1 + waits[len(items)]
    goals.update({r: turns*w for r, w in mix.items()})
    return goals, dict(weights=mix, sample=len(sample), exactSkips=sum(sample))


def recommend(data, allowed, *, adaptive=False, weights=DEFAULT_WEIGHTS):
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
        goals, detail = adaptive_goals(items, data.get("empty", []))

    def priority(route):
        if adaptive:
            return goals[route] - 100*counts[route], -counts[route]
        g = group(route)
        return turns * weights[g] - loads[g] * weight, -counts[route]

    return dict(route=max(options, key=priority), requests=turns-1, diverted=len(options) < len(set(allowed)), **detail)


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
        if route == "open" and not hits and len(files) == 1:
            result["proofFocus"] = ("Unless scoped more narrowly, settle the assigned theorem. "
                                    "Test the hardest remaining premise before another reduction.")
        return dict(result, status="duplicate" if hits else "clear", hits=hits)
    except (ValueError, KeyError, TypeError):
        return result


def statement_screen(data, target, revision, client, additional=()):
    """Return independent evidence for the lead. Never decide ownership or release."""
    from lts_research.lts.network import Pool as ThreadPoolExecutor
    from time import monotonic
    from lts_research.lts.problem_inventory import scoped_pairs
    from lts_research.lts.screen import overlap, sha

    start = monotonic()
    sha(revision)
    path = paths(target, True)[0]
    check(".." not in target, "Invalid statement target.")
    client.authorize()
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(scoped_pairs, client, path, additional=additional)
        result = live_screen(data, "formalize", target, revision, client)
        pairs = pending.result()
    hits, inspected = [], []
    for row, files in pairs:
        inspected.append(row["number"])
        pull = dict(number=row["number"], state=row["state"].lower(), base=row["baseRefName"],
                    head=row["headRefOid"], filesHead=row["headRefOid"],
                    changed=row["changedFiles"], files=files)
        hit = overlap(path, dict(repository=UPSTREAM, complete=True, pulls=[pull]))
        check(hit["kind"] != "unknown", "Incomplete statement PR comparison.")
        if hit["kind"] == "exact":
            hits.append(hit)
    return dict(result, shortlist=dict(inspected=inspected, matches=hits, exhaustive=False),
                screenSeconds=int(monotonic()-start))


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
