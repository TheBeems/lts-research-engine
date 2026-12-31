"""Small pinned, curated public WST Collatz lab reference index. Never executes source."""
from functools import lru_cache
from pathlib import Path
import re

from lts_research.config import check, fields, parse
from lts_research.skills import skill_files

REPO = "theblobinc/Witness-State-Theory"
LAB = "labs/wst-collatz-lab"
STATUSES = {"external-formal-claim", "external-analytic-claim", "external-computational",
            "external-open", "external-refuted"}
COLLATZ = re.compile(r"(?:catalogue/)?CollatzConjecture\.collatz_conjecture(?:\.(?:R|H)[1-9][0-9]*)*")
TAG = re.compile(r"[a-z][a-z0-9-]{0,47}")
PATH = re.compile(r"(?:(?:docs|lean-modular/CollatzModular)/)?[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:md|lean)")
WORD = re.compile(r"[a-z0-9]+")


def validate(data):
    fields(data, ("revision", "entries"))
    check(isinstance(data["revision"], str) and re.fullmatch(r"[0-9a-f]{40}", data["revision"]),
          "Expected pinned public WST revision.")
    seen = set()
    check(isinstance(data["entries"], list) and 0 < len(data["entries"]) <= 100, "Invalid WST index size.")
    for row in data["entries"]:
        fields(row, ("id", "title", "status", "path", "symbols", "tags", "skills", "summary"))
        check(isinstance(row["id"], str) and TAG.fullmatch(row["id"]) and row["id"] not in seen
              and row["status"] in STATUSES and isinstance(row["path"], str) and PATH.fullmatch(row["path"])
              and all(isinstance(row[k], str) and 0 < len(row[k]) <= 500 for k in ("title", "summary")),
              "Invalid WST source entry.")
        seen.add(row["id"])
        for key, pattern in (("tags", TAG), ("symbols", re.compile(r"[A-Za-z_][A-Za-z0-9_]*"))):
            check(isinstance(row[key], list) and len(row[key]) <= 16
                  and all(isinstance(s, str) and pattern.fullmatch(s) for s in row[key]),
                  "Invalid WST source tags or symbols.")
        check(isinstance(row["skills"], list) and row["skills"] and
              all(s in skill_files.NAMES for s in row["skills"]), "Unknown WST skill.")
    return data


@lru_cache(maxsize=1)
def catalogue():
    return validate(parse(((Path(__file__).parent.parent / "templates") / "wst_collatz_sources.json").read_bytes()))


def search(target, gaps=(), *, query=None, limit=4):
    """Local lookup for exact Collatz targets; gap-based hints do not alter picks."""
    check(isinstance(limit, int) and 1 <= limit <= 8, "Invalid WST result limit.")
    check(query is None or isinstance(query, str) and 0 < len(query) <= 300,
          "WST query must be bounded text.")
    data = catalogue()
    words = set(WORD.findall(query.casefold())) if query else set()
    gap_set = set(gaps)
    rows = []
    if isinstance(target, str) and COLLATZ.fullmatch(target):
        for row in data["entries"]:
            fit = gap_set.intersection(row["tags"])
            tokens = set(WORD.findall(" ".join([row["title"], row["summary"], row["status"], *row["tags"], *row["symbols"]]).casefold()))
            matched = words.intersection(tokens)
            if words and not matched or not words and not fit:
                continue
            # A query is read locally; explicit mathematical gap matches take precedence.
            score = (len(fit), len(matched))
            result = dict(row, fit=sorted(fit), url=f"https://github.com/{REPO}/blob/{data['revision']}/{LAB}/{row['path']}",
                          verified=False, reviewRequired=True)
            rows.append((score, row["id"], result))
    rows.sort(key=lambda item: (-item[0][0], -item[0][1], item[1]))
    return dict(source=REPO, revision=data["revision"], entries=[r[2] for r in rows[:limit]],
                networkUsed=False, applied=False, reviewRequired=True)
