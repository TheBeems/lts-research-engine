"""Frozen S01 synthetic inputs. No paths, prompts or identifiers from real runs."""
from lts_research.ledger import canonical, digest

SEED = 173
from lts_research.evaluation.target_fixture import REVISION, record, document
NAMES = ("lead", "scout", "reducer", "formalizer", "reviewer")
QUERIES = ("prime", "prime sum", "unique-0197", "odd", "graph", "bounded", "α", "π",
           "∀", "≤", "→", "x²", "sparse", "graph odd", "absent", "")
METHODS = ["prior-work", "direct", "reduction"]


def targets():
    for index in range(10_000):
        root, branch = divmod(index, 4)
        prefix = ("extra" if root % 2 else "catalogue") + f"/{root}"
        paths = (prefix, prefix + "/R1", prefix + "/R1/R2", prefix + "/R1/R3")
        yield {"id": paths[branch], "statement": f"claim-{root}-{min(branch, 2)}",
               "ancestors": list(paths[:min(branch, 2)]),
               "siblings": [paths[5 - branch]] if branch in (2, 3) else [],
               "status": ("open", "reduced", "proved", "missing")[branch]}


def catalogue():
    terms = ("prime sum", "odd", "graph odd", "bounded", "α π", "∀ x² ≤", "→", "sparse")
    for i in range(4000):
        yield {"id": f"p{i:04}", "decl": f"Decl.{i}", "source": f"source/{i}",
               "text": terms[(i + SEED) % len(terms)] + f" unique-{i:04}"}


def context(slots):
    return {"v": 1, "suite": "S01", "seed": SEED, "profile": "fixture",
            "profile_revision": 1, "module_digest": digest(canonical(["snapshot"])),
            "mode": "focused", "strategy": "one-proof-away", "lean_requested": False,
            "lean_effective": False, "team": f"fixture-{slots}", "team_revision": 1,
            "slots": slots, "budget": 100_000, "method_order": METHODS}


def event(index, worker, kind, **data):
    return {"v": 1, "session": "synthetic", "agent": NAMES[worker], "request": str(index),
            "kind": kind, "data": data}


def call(index, worker, *, attempt=1, status="ok", counters=(11, 4, 4), handoff=0):
    model = "example-large" if worker == 0 else "example-small"
    effort = "high" if worker == 0 else "medium"
    target = f"catalogue/{((index - attempt + 1) * SEED) % 1000}"
    content = f"observation for {target}"
    return [
        event(index, worker, "request", target=target, revision=REVISION, task=f"task-{index-attempt+1}",
              parent="task-0" if worker else None, role=NAMES[worker], requested_model=model,
              effective_model=model, requested_effort=effort, effective_effort=effort,
              attempt=attempt, reserved=20, queue_ms=index % 7, handoff_tokens=handoff),
        event(index, worker, "observation", target=target, revision=REVISION,
              content=content, checksum=digest(content.encode()), source="snapshot"),
        event(index, worker, "usage", input=counters[0], cached=counters[1], output=counters[2]),
        event(index, worker, "finish", status=status, latency_ms=10 + index % 20),
    ]


def trace(slots):
    # Interleave complete waves of concurrent reservations. One call = four events.
    for start in range(0, 2500, slots):
        wave = [call(start + i, i, handoff=4 if i else 0)
                for i in range(min(slots, 2500 - start))]
        for phase in zip(*wave):
            yield from phase


# Text segments are separately tokenized. Counters below are provider-style fixtures.
TRANSCRIPT = [
    {"cached": "Check the root.", "schema": "search(id)", "tool": "Lemma A applies.",
     "output": "Verify case zero."},
    {"handoff": "Verify case zero.", "schema": "search(id)", "output": "Lookup failed."},
    {"cached_handoff": "Verify case zero.", "prompt": "Try again.", "output": "Case zero holds."},
]


def transcript_events():
    yield from call(0, 0)
    yield from call(1, 1, status="failed", counters=(7, 0, 3), handoff=4)
    yield from call(2, 1, attempt=2, counters=(7, 4, 4), handoff=4)


def lines(records):
    return b"".join(canonical(item) + b"\n" for item in records)


def files():
    yield "targets.jsonl", lines(targets())
    yield "catalogue.jsonl", lines(catalogue())
    yield "queries.json", canonical(QUERIES)
    yield "transcript.json", canonical(TRANSCRIPT)
    yield "calls.jsonl", lines(transcript_events())
    for slots in (1, 3, 5):
        yield f"context-{slots}.json", canonical(context(slots))
        yield f"events-{slots}.jsonl", lines(trace(slots))


def population():
    rows = []
    for i, example in enumerate(targets()):
        branch = i % 4
        key = example["id"]
        children = [[key + "/R1"], [key + "/R2", key + "/R3"], [], []][branch]
        parent = rows[-max(branch - 1, 1)] if branch else None
        rows.append(record(key, example["status"], parent=parent, children=children,
                           claim=example["statement"]))
    return document(rows)


def obligations():
    return [dict(id=str(i), ask=f"Check obligation {i}", after=[] if i < 250 else [str(i - 250)],
                 role=("reducer", "wiki_scout", "lean_formalizer", "search_engineer")[i % 4],
                 tokens=40, seconds=2) for i in range(1000)]
