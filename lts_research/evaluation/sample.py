"""Synthetic S03 extension of the frozen S01 paths. No private research data."""
REVISION = "fixture-r1"
from lts_research.ledger import digest
from lts_research.lts.targets import row_pin


def record(key, status="open", *, children=(), parent=None, signals=(), claim="same",
           origin="original", revision=REVISION):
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
    return dict(v=1, revision=REVISION, pageCount=1, pages=[dict(number=1, rows=rows)])


def demo():
    root = record("catalogue/alpha", children=["catalogue/alpha/r"], signals=["impact"])
    reduction = record("catalogue/alpha/r", "reduced", parent=root,
                       children=["catalogue/alpha/r/x", "catalogue/alpha/r/y"])
    x = record("catalogue/alpha/r/x", parent=reduction, signals=["last", "bounded"])
    y = record("catalogue/alpha/r/y", "proved", parent=reduction)
    return document([root, reduction, x, y, record("extra/beta", signals=["short", "witness"])])
