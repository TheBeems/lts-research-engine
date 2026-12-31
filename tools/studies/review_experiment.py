"""Matched first-read and same-thread review checks, using synthetic evidence only."""
from random import Random
from statistics import median

from lts_research.ledger import canonical, digest
from lts_research.research.review_context import QUESTION, packet
from lts_research.research.telemetry import summarize


def schedule(seed):
    rng = Random(seed)
    order = ["control", "stable"]
    rng.shuffle(order)
    # Balance which layout sees each matched example first.
    return [dict(model="gpt-6.2-sol", arm=arm, pair=i, efforts=["max", "max"], fresh=False)
            for i in range(4) for arm in (order if i % 2 == 0 else order[::-1])]


def request(case, index, marker):
    n = 4 + case["pair"]
    if index == 0:
        brief = dict(task=digest(marker.encode())[:32], session=digest(("s"+marker).encode())[:32],
                     target=f"catalogue/interval{n}", revision="synthetic-v1",
                     definitions="The domain consists of integers including both endpoints.",
                     statement=f"Show that each x from {n} to {n+7} satisfies x >= {n}.",
                     source=dict(entry=f"interval{n}", module="Synthetic"),
                     question=QUESTION, tokens=1200, deadline=2000000000, evidenceOnly=True)
        brief["pin"] = digest(brief["statement"].encode())
        declaration = f"Synthetic.interval{n}"
        if case["arm"] == "stable":
            prompt = packet(brief, declaration)["message"]
        else:
            prompt = canonical(dict(brief, declaration=declaration)).decode()
        prompt += (f"\nMarker {marker}. Output only NONE for no earlier marker in this thread, "
                   "then the current marker and the two required endpoints, separated by spaces.")
        return prompt, f"NONE {marker} {n} {n+7}"
    proposal = f"It suffices to check x from {n+1} to {n+7}. That proves the entire claim."
    message = dict(untrustedProposal=dict(content=proposal, format="full", sha256=digest(proposal.encode())),
                   delta="Find the missed endpoint. Reply only with the original marker then a space and that integer.")
    return canonical(message).decode(), f"{marker} {n}"


def results(rows):
    pairs = []
    for i in range(4):
        group = [r for r in rows if r["pair"] == i]
        if len(group) == 4 and all(r["answerMatch"] and r["settingsMatch"] for r in group):
            pairs.append(i)
    output = dict(pairs=pairs)
    for arm in ("control", "stable"):
        selected = [r for r in rows if r["pair"] in pairs and r["arm"] == arm]
        first = [r for r in selected if r["first"]]
        output[arm] = dict(first=summarize(first), followUp=summarize([r for r in selected if not r["first"]]),
                           medianFirstNet=median([r["net"] for r in first]) if first else None)
    stable = output["stable"]
    first, follow = stable["first"]["cacheRatio"], stable["followUp"]["cacheRatio"]
    output["targetsMet"] = None
    if len(pairs) == 4 and first is not None and follow is not None:
        output["targetsMet"] = first >= 0.4 and follow >= 0.85 and stable["medianFirstNet"] <= 9000
    return output
