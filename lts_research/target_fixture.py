"""Synthetic S03 extension of the frozen S01 paths. No private research data."""
from . import fixtures
from .ledger import digest
from .targets import row_pin


def record(key, status="open", *, children=(), parent=None, signals=(), claim="same",
           origin="original", revision=fixtures.REVISION):
    statement = f"theorem demo (n : ℕ) (h : 0 < n) : n ≠ 0 := by\r\n  -- {claim}\r\n"
    if parent:
        source = dict(parent=parent["id"], parentPin=parent["pin"])
    elif key.startswith("extra/"):
        source = dict(path=f"Statements/{key}.lean", sha256=digest(statement.encode()))
    else:
        source = dict(entry=key.split("/")[1], module="Examples.Catalogue")
    row = dict(id=key, status=status, children=list(children), origin=origin, revision=revision,
               source=source, declaration="Examples.demo", statement=statement,
               definitions="ℕ is the natural numbers. The order and zero are the pinned instances.",
               evidence="fixture/" + key, signals=list(signals))
    return dict(row, pin=row_pin(row))


def document(rows):
    return dict(v=1, revision=fixtures.REVISION, pageCount=1, pages=[dict(number=1, rows=rows)])


def population():
    rows = []
    for i, example in enumerate(fixtures.targets()):
        branch = i % 4
        key = example["id"]
        children = [[key + "/R1"], [key + "/R2", key + "/R3"], [], []][branch]
        parent = rows[-max(branch - 1, 1)] if branch else None
        rows.append(record(key, example["status"], parent=parent, children=children,
                           claim=example["statement"]))
    return document(rows)


def demo():
    root = record("catalogue/alpha", children=["catalogue/alpha/r"], signals=["impact"])
    reduction = record("catalogue/alpha/r", "reduced", parent=root,
                       children=["catalogue/alpha/r/x", "catalogue/alpha/r/y"])
    x = record("catalogue/alpha/r/x", parent=reduction, signals=["last", "bounded"])
    y = record("catalogue/alpha/r/y", "proved", parent=reduction)
    return document([root, reduction, x, y, record("extra/beta", signals=["short", "witness"])])


def obligations():
    return [dict(id=str(i), ask=f"Check obligation {i}", after=[] if i < 250 else [str(i - 250)],
                 role=("reducer", "wiki_scout", "lean_formalizer", "search_engineer")[i % 4],
                 tokens=40, seconds=2) for i in range(1000)]
