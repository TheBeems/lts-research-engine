"""Versioned offline target evidence. Digests bind content, never authenticate a verdict."""
from copy import deepcopy
import re

from lts_research.config import check, choice, fields, fingerprint, selections
from lts_research.ledger import digest

SIGNALS = ("short", "last", "witness", "bounded", "transfer", "impact", "reuse")
KINDS = ("open", "reduced", "proved", "refuted", "missing")
ORIGINS = ("original", "wiki-reuse", "wiki-frontier", "unknown")


def text(value):
    check(isinstance(value, str) and value.strip(), "Expected nonempty text.")
    return value


def path_parts(key):
    parts = text(key).split("/")
    check(len(parts) >= 2 and (parts[0] in ("catalogue", "extra") or
                              (parts[0] == "statements" and len(parts) == 2))
          and all(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", p) for p in parts),
          "Invalid target path.")
    return parts


def row_pin(row):
    return fingerprint({k: v for k, v in row.items() if k != "pin"})


def validate(row):
    fields(row, ("id", "revision", "source", "declaration", "statement", "definitions",
                 "status", "origin", "children", "signals", "evidence", "pin"))
    parts = path_parts(row["id"])
    for key in ("revision", "declaration", "statement", "definitions", "evidence", "pin"):
        text(row[key])
    choice(row["status"], KINDS, "target status")
    choice(row["origin"], ORIGINS, "origin")
    selections(row["signals"], SIGNALS, "ranking signal")
    children = row["children"]
    check(isinstance(children, list) and all(path_parts(c)[:-1] == parts for c in children)
          and len(set(children)) == len(children), "Invalid child dependency.")
    source = row["source"]
    if len(parts) > 2:
        fields(source, ("parent", "parentPin"))
        check(source["parent"] == "/".join(parts[:-1]), "Inconsistent parent path.")
        text(source["parentPin"])
    elif parts[0] == "catalogue":
        fields(source, ("entry", "module"))
        check(source["entry"] == parts[1], "Wrong catalogue entry.")
        text(source["module"])
    else:
        fields(source, ("path", "sha256"))
        text(source["path"])
        text(source["sha256"])


class Graph:
    """One indexed snapshot. Every page must be accounted for before accepting evidence."""

    def __init__(self, document):
        fields(document, ("v", "revision", "pageCount", "pages"))
        check(type(document["v"]) is int and document["v"] == 1, "Unsupported snapshot.")
        self.revision = text(document["revision"])
        count = document["pageCount"]
        check(type(count) is int and count > 0 and isinstance(document["pages"], list),
              "Invalid pagination.")
        seen = set()
        self.rows = {}
        for page in document["pages"]:
            fields(page, ("number", "rows"))
            n = page["number"]
            check(type(n) is int and 1 <= n <= count and n not in seen
                  and isinstance(page["rows"], list), "Invalid page.")
            seen.add(n)
            for raw in page["rows"]:
                validate(raw)
                check(raw["id"] not in self.rows, "Duplicate target path.")
                self.rows[raw["id"]] = deepcopy(raw)
        self.complete = len(seen) == count
        self.problems = {key: self._issues(row) for key, row in self.rows.items()}
        self.descendants = {}
        for key, row in self.rows.items():
            parent = row["source"].get("parent")
            if parent:
                self.descendants.setdefault(parent, []).append(key)

    def _issues(self, row):
        issues = []
        if row["revision"] != self.revision:
            issues.append("mixed-revision")
        if row_pin(row) != row["pin"]:
            issues.append("changed-content")
        source = row["source"]
        if "path" in source and source["sha256"] != digest(row["statement"].encode()):
            issues.append("changed-extra")
        if row["status"] == "missing":
            issues.append("missing-evidence")
        if any(c not in self.rows for c in row["children"]):
            issues.append("missing-child")
        return issues

    def replace(self, row):
        """Refresh one indexed record without changing topology. Return affected paths."""
        validate(row)
        key = row["id"]
        check(key in self.rows and self.rows[key]["children"] == row["children"],
              "Topology change requires a rebuild.")
        self.rows[key] = deepcopy(row)
        self.problems[key] = self._issues(row)
        affected = [key]
        for path in affected:
            affected.extend(self.descendants.get(path, ()))
        return affected

    def explain(self, key):
        check(key in self.rows, "Unknown target path.")
        row = self.rows[key]
        chain, siblings, blockers = [], [], []
        if not self.complete:
            blockers.append("missing-page")
        current = row
        while True:
            path = current["id"]
            chain.append(path)
            blockers.extend(self.problems[path])
            if current["origin"] != "original":
                blockers.append("unknown-origin" if current["origin"] == "unknown" else "held-wiki")
            if current["status"] in ("proved", "refuted"):
                blockers.append(("ancestor-" if path != key else "") + current["status"])
            if "parent" not in current["source"]:
                break
            parent = self.rows.get(current["source"]["parent"])
            if parent is None:
                blockers.append("missing-parent")
                break
            if current["source"]["parentPin"] != parent["pin"] or path not in parent["children"]:
                blockers.append("unlinked-parent")
            siblings.append([c for c in parent["children"] if c != path])
            current = parent

        root = current
        invalid = any(reason not in ("proved", "refuted", "ancestor-proved", "ancestor-refuted",
                                     "held-wiki", "unknown-origin") for reason in blockers)
        return {"id": key, "revision": self.revision, "ancestors": chain[:0:-1],
                "siblings": siblings[0] if siblings else [], "siblingCount": sum(map(len, siblings)),
                "dependencies": row["children"][:], "blockedBy": list(dict.fromkeys(blockers)),
                "eligible": not blockers, "progress": None if invalid else row["status"],
                "closure": root["status"] if not invalid and root["status"] in ("proved", "refuted") else None,
                "evidence": row["evidence"], "pin": row["pin"]}

    def open(self, key):
        result = self.explain(key)
        check(result["progress"] is not None, "Invalid or incomplete evidence. Inspect blockedBy.")
        return deepcopy(self.rows[key])

    def all(self):
        return [self.explain(k) for k in self.rows]

    def lineage(self, key):
        """Include every sibling group, even above the immediate parent."""
        info = self.explain(key)
        path = [*info["ancestors"], key]
        return [(parent, [c for c in self.rows[parent]["children"] if c != child])
                for parent, child in zip(path, path[1:])]


CONTEXT_INPUTS = ("owner evidence", "round report")


def missing_inputs(graph, run, owner=None, priority=None):
    from lts_research.config import selections
    missing = list(run["missingInputs"])
    if owner is not None:
        selections(owner, graph.rows, "owner path")
        if "owner evidence" in missing:
            missing.remove("owner evidence")
    if priority is not None:
        selections(priority, SIGNALS, "portfolio preference")
        check(priority, "Empty round priorities.")
        if "round report" in missing:
            missing.remove("round report")
    return missing
