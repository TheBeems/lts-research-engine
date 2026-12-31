"""Review material from the local preview. Only public card fields may cross roles."""
from lts_research.skills import theorem_cards as cards
from lts_research.config import fingerprint
from lts_research.ledger import canonical

QUESTIONS = ("Which gap?", "Which exact claim?", "Which premises are established?",
             "Which are missing?", "What is the smallest falsifying test?", "What remains?")
LIMIT = 8192


def candidates(sources):
    literature = sources.get("sourceDiscovery", {})
    if literature.get("status") == "cached":
        for row in literature["candidates"]:
            scope = row.get("formalScope")
            if scope and not (row["withdrawn"] or row["removedFromCurrent"]):
                yield dict(scope["theorem"], label=scope["label"], coverage=scope["coverage"],
                           scopeDocument=scope["scopeDocument"])
    yield from sources.get("principleDiscovery", {}).get("entries", [])
    lab = sources.get("wstDiscovery", {})
    for row in lab.get("entries", []):
        yield dict(cards.collatz(row, lab["revision"]), id=row["id"], symbols=row["symbols"])
    for row in sources.get("cfsgDiscovery", {}).get("entries", []):
        for ref in row["sources"]:
            yield cards.cfsg(row, ref)
    for row in sources.get("structuralDiscovery", {}).get("entries", []):
        # Rebuild the exact curated card, never transfer caller-provided fields.
        yield cards.structural(row)


def packet(sources):
    # Exclude history, method advice, queries, assignment details and private progress.
    data = dict(version=1, questions=QUESTIONS, cards=[], omitted=0,
                applied=False, reviewRequired=True)
    for entry in candidates(sources):
        if len(data["cards"]) >= 3 or len(canonical(data)) + len(canonical(entry)) + 128 > LIMIT:
            data["omitted"] += 1
        else:
            data["cards"].append(entry)
    return dict(data, sha256=fingerprint(data))
