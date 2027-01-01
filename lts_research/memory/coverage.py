"""Count unique dossier paths, preserving directional decisions at card level."""
from itertools import combinations
from collections import Counter
from . import problems, shared


def inventory(folders, cards, decisions):
    paths = {shared.problem(k): problems.umbrella(p) for k, p in folders.items()}
    subjects = {}
    for card in cards.values():
        key = shared.problem(card["target"])
        if key in paths and card["kind"] in ("attempt", "contribution") and card.get("scope") != "mixed":
            subjects.setdefault(paths[key], set()).add(key)
    decisions_by_scope = Counter()
    for event in decisions:
        if event["state"] == "confirmed":
            ends = [paths.get(shared.problem(cards[k]["target"])) for k in event["pair"]]
            if None not in ends:
                decisions_by_scope["internal" if ends[0] == ends[1] else "external"] += 1
    count = len(subjects)
    return dict(ids=len(paths), dossiers=len(set(paths.values())), compared=count,
                eligible=sum(map(len, subjects.values())), screening=len(set(paths.values()))-count,
                possible=count*(count-1)//2, internal=decisions_by_scope["internal"],
                external=decisions_by_scope["external"], subjects=subjects)


def report(inventory, terms=None):
    """Only report executed comparisons when supplied an explicit set for each dossier."""
    rows = inventory["subjects"]
    checked = matches = 0
    if terms is not None:
        for left, right in combinations(sorted(rows.keys() & terms.keys()), 2):
            checked += 1
            matches += bool(terms[left] & terms[right])
    return [
        "# Dossier coverage", "",
        "{ids} technical IDs in {dossiers} dossiers. {screening} screening only.".format(**inventory),
        "{eligible} technical IDs map to {compared} dossiers with attempts or contributions.".format(**inventory),
        "Possible cross-dossier pairs · {possible}".format(**inventory),
        ("Compared by explicit term overlap · " + str(checked) + " · matches · " + str(matches)
         if terms is not None else "Actual comparison coverage unknown."),
        "Confirmed between dossiers · {external} · within a dossier · {internal}".format(**inventory),
        "", "Counts use distinct dossier paths. A shared term cannot establish transfer.",
        "", "[Problem list](problems.md) · [Reviewed connections](knowledge.md)"]
