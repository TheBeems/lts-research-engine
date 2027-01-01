"""Curated public CFSG pointers; no corpus dependency, execution or remote query."""
from functools import lru_cache
from pathlib import Path
import re

from lts_research.config import check, fields, parse
from lts_research.skills import skill_files

REPOSITORIES = {"cfsg": "AxiomMath/CFSG", "applications": "AxiomMath/CFSG-applications"}
HEX = re.compile(r"[0-9a-f]{40}")
TAG = re.compile(r"[a-z][a-z0-9-]{0,47}")
SYMBOL = re.compile(r"[A-Za-z_][A-Za-z0-9_'.]*")
PATH = re.compile(r"(?:CFSG|conditional/CFSGOutside|unconditional/CFSGOutsideClean)/"
                  r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.lean")
FABER = re.compile(r"(?:(?:catalogue|extra)/)?arxiv-2509\.13432(?:[./][RH][1-9][0-9]*)*")
STRONG = frozenset({
    "odd-group-order", "perfect-group", "sylow-structure", "order-obstruction",
    "simple-group-classification", "normal-components", "finite-group-action",
    "outer-automorphism", "chief-factor", "primitive-action", "sylow-kernel",
    "group-rank", "complete-mapping", "common-transversal", "double-coset",
    "weighted-matching", "orbital-flow", "orbit-label", "two-arc-transitive",
    "perfect-code", "multiply-transitive", "quotient-lift",
    "normal-series", "component-action", "hall-inheritance", "sylow-normalizer",
    "coset-witness-lift", "deck-lift", "pin-preserving-lift",
})
FABER_GAPS = STRONG | {"symmetry", "quotient", "witness-contract", "certificate"}
DOMAINS = {"finite-groups", "group-theory", "permutation-groups", "graph-theory",
           "algebraic-combinatorics", "combinatorics"}
STOP = {"the", "a", "an", "of", "for", "in", "on", "is", "by", "and", "or", "to",
        "group", "groups", "finite", "theorem", "theorems", "proof", "lean"}
WORD = re.compile(r"[^\W_]+", re.UNICODE)


def validate(data):
    fields(data, ("repositories", "entries"))
    fields(data["repositories"], tuple(REPOSITORIES))
    for key, row in data["repositories"].items():
        fields(row, ("name", "revision", "lean", "mathlib", "tauCeti", "license"),
               ("cfsgRevision",) if key == "applications" else ())
        check(row["name"] == REPOSITORIES[key] and row["license"] == "Apache-2.0"
              and all(isinstance(row[k], str) and HEX.fullmatch(row[k])
                      for k in ("revision", "mathlib", "tauCeti"))
              and isinstance(row["lean"], str) and re.fullmatch(r"4\.\d+\.\d+", row["lean"])
              and (key != "applications" or isinstance(row.get("cfsgRevision"), str)
                   and HEX.fullmatch(row["cfsgRevision"])), "Invalid pinned CFSG repository.")
    ids = set()
    check(isinstance(data["entries"], list) and 0 < len(data["entries"]) <= 64,
          "Invalid selective CFSG catalogue.")
    for row in data["entries"]:
        fields(row, ("id", "title", "tags", "skills", "hypotheses", "conclusion", "limits", "sources"))
        check(isinstance(row["id"], str) and TAG.fullmatch(row["id"]) and row["id"] not in ids
              and all(isinstance(row[k], str) and 0 < len(row[k]) <= 500
                      for k in ("title", "hypotheses", "conclusion", "limits"))
              and isinstance(row["tags"], list) and row["tags"] and len(row["tags"]) <= 16
              and all(isinstance(t, str) and TAG.fullmatch(t) for t in row["tags"])
              and bool(set(row["tags"]) & STRONG)
              and isinstance(row["skills"], list) and 0 < len(row["skills"]) <= 3
              and all(s in skill_files.NAMES for s in row["skills"]), "Invalid CFSG reference card.")
        ids.add(row["id"])
        check(isinstance(row["sources"], list) and 0 < len(row["sources"]) <= 4,
              "Missing exact public theorem source.")
        for ref in row["sources"]:
            fields(ref, ("repo", "path", "blob", "symbol", "status"))
            check(ref["repo"] in REPOSITORIES and isinstance(ref["path"], str)
                  and PATH.fullmatch(ref["path"]) and
                  (ref["path"].startswith("CFSG/") == (ref["repo"] == "cfsg"))
                  and isinstance(ref["blob"], str) and HEX.fullmatch(ref["blob"])
                  and isinstance(ref["symbol"], str) and len(ref["symbol"]) <= 220
                  and SYMBOL.fullmatch(ref["symbol"])
                  and ref["status"] in ("conditional", "unconditional"),
                  "Invalid exact CFSG declaration.")
    return data


@lru_cache(maxsize=1)
def catalogue():
    return validate(parse(((Path(__file__).parent.parent / "templates") / "cfsg_sources.json").read_bytes()))


def interested(target, gaps=(), *, domain=None, query=None):
    # Do not let a generic arithmetic/dynamics task pick up CFSG because it
    # happens to mention group/quotient/symmetry. Explicit local queries are
    # welcome for other targets; Collatz stays in its separate reference lane.
    if not isinstance(target, str) or "collatz" in target.casefold():
        return False
    signals = set(gaps)
    return bool(query is not None or (FABER.fullmatch(target) and signals & FABER_GAPS)
                or (domain in DOMAINS and signals & FABER_GAPS)
                or signals & STRONG)


def search(target, gaps=(), *, domain=None, query=None, limit=4):
    check(type(limit) is int and 1 <= limit <= 8, "Invalid CFSG result limit.")
    check(query is None or isinstance(query, str) and 0 < len(query) <= 300 and bool(query.strip()),
          "CFSG query must be bounded text.")
    result = dict(entries=[], networkUsed=False, applied=False, reviewRequired=True,
                  sourceKind="selective-pinned-public-catalogue",
                  compatibility="External Lean 4.37.0 / 4.36.0; LTS Lean 4.33.1: reference only, no import assumed.")
    if not interested(target, gaps, domain=domain, query=query):
        return result
    data = catalogue()
    words = set(WORD.findall(query.casefold())) - STOP if query else set()
    rows = []
    for row in data["entries"]:
        fit = set(gaps) & set(row["tags"])
        tokens = set(WORD.findall(" ".join([row["title"], row["hypotheses"], row["conclusion"],
                                            row["limits"], *row["tags"],
                                            *(r["symbol"] for r in row["sources"])]).casefold()))
        matched = words & tokens
        if (query is not None and not matched) or (query is None and not fit):
            continue
        refs = []
        for ref in row["sources"]:
            repo = data["repositories"][ref["repo"]]
            refs.append(dict(ref, repository=repo["name"], revision=repo["revision"],
                             lean=repo["lean"], url=f"https://github.com/{repo['name']}/blob/{repo['revision']}/{ref['path']}"))
        item = dict(row, sources=refs, fit=sorted(fit), verified=False, reviewRequired=True)
        rows.append((len(fit & STRONG), len(fit), len(matched), row["id"], item))
    rows.sort(key=lambda r: (-r[0], -r[1], -r[2], r[3]))
    result["entries"] = [r[4] for r in rows[:limit]]
    if result["entries"]:
        used = {ref["repo"] for item in result["entries"] for ref in item["sources"]}
        result["repositories"] = {k: v for k, v in data["repositories"].items() if k in used}
    return result


def optional(target, gaps=(), *, domain=None, query=None):
    """No new required path for research or publication if optional data is damaged."""
    from lts_research.config import ConfigError
    if query is None and not interested(target, gaps, domain=domain):
        return {}
    try:
        value = search(target, gaps, domain=domain, query=query)
    except (ConfigError, OSError, ValueError, TypeError, KeyError):
        if query is not None:  # explicit caller deserves the actual validation error
            raise
        value = dict(status="unavailable", entries=[], networkUsed=False, applied=False, reviewRequired=True)
    return {"cfsgDiscovery": value} if query is not None or value["entries"] or value.get("status") else {}
