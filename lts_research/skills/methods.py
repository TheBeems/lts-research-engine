"""Offline method hints. Static suitability is independent of usage and permissions."""
from functools import lru_cache
import re

from lts_research.skills import desk_skills, skill_files
from lts_research.config import METHOD_RULES, WORKERS, check, fields

ROLES = ("lead", *WORKERS)
FIXED = ("operation", "workflow", "review", "selection")
CATEGORIES = (*FIXED, "structure", "proof", "reconstruction", "refutation", "formalization")
TAGS = ("when", "avoid", "roles", "capabilities", "complements", "outcomes", "stop")


# Candidate contribution categories. The lead predicts one separately.
CONTRIBUTIONS = {
    "bound": ("bound",), "certificate": ("proof", "bound", "counterexample"),
    "preservation": ("lemma", "reduction"), "witness": ("proof", "counterexample"),
    "reduction": ("reduction",), "discrepancy": ("obstruction", "counterexample"),
    "identity": ("lemma",), "candidate": ("lemma", "proof"), "declaration": ("statement", "lemma"),
    "lemma": ("lemma",), "structural-lemma": ("lemma", "reduction"),
    "coverage": ("proof", "reduction"), "exclusion": ("obstruction", "counterexample"),
    "invariant": ("lemma", "reduction"),
}


def contributions(outputs):
    return sorted({kind for output in outputs for kind in CONTRIBUTIONS.get(output, ("unknown",))})


def validate(data):
    fields(data, skill_files.NAMES)
    for name, rule in data.items():
        fields(rule, (*TAGS, "category", "cost"), ("firstTest",))
        if rule["category"] not in FIXED:
            check(isinstance(rule.get("firstTest"), str) and rule["firstTest"].strip(), "Missing method test.")
        check(rule["category"] in CATEGORIES and rule["cost"] in ("low", "medium", "high"),
              "Unknown method category or cost class.")
        for key in TAGS:
            values = rule[key]
            check(isinstance(values, list) and (values or key == "complements")
                  and all(isinstance(v, str) and re.fullmatch("[a-z][a-z0-9_-]*", v) for v in values)
                  and len(set(values)) == len(values), "Invalid method tags.")
        check(set(rule["roles"]) <= set(ROLES) and not set(rule["when"]) & set(rule["avoid"]),
              "Invalid role or contradictory fit.")
        check(set(rule["complements"]) <= set(data) - {name}, "Invalid complement.")
        check(rule["category"] not in FIXED or name not in desk_skills.OPTIONAL,
              "Protected procedures cannot be optional trials.")
    return data


@lru_cache(maxsize=1)
def registry():
    return validate({name: {k: v for k, v in rule.items() if k not in ("profile", "optionalTrial")}
                     for name, rule in METHOD_RULES.items()})


def catalogue(role=None, details=False):
    return [dict(item, **({"metadata": registry()[item["name"]]} if details and item["source"] == "engine" else {}))
            for item in desk_skills.catalogue()
            if not role or role in registry().get(item["name"], {}).get("roles", ())]


def select(tags, roles, *, failed=(), evidence=None):
    """Hints for the lead to check. History can break ties only after fit."""
    data = registry()
    check(isinstance(tags, list) and 0 < len(tags) <= 12 and all(
        isinstance(x, str) and re.fullmatch("[a-z][a-z0-9 -]{0,47}", x) for x in tags), "Invalid gap tags.")
    check(all(r in ROLES for r in roles) and all(n in data for n in failed), "Unknown role or method.")
    signals = {tag.replace(" ", "-") for tag in tags}
    result = {}
    for role in roles:
        pool = {n: set(m["when"]) & signals for n, m in data.items()
                if m["category"] not in FIXED and role in m["roles"] and n not in failed
                and signals.intersection(m["when"]) and not signals.intersection(m["avoid"])}
        # A generic missing lemma adds no distinct test when a concrete method fits.
        general = "lts-mathematical-research"
        if len(pool) > 1 and pool.get(general) == {"missing-lemma"}:
            del pool[general]
        picks = []
        while pool and len(picks) < 3:
            def priority(n):
                supports = any(n in data[p["name"]]["complements"] for p in picks)
                history = (evidence or {}).get(role, {}).get(n, {})
                return (-len(pool[n]), -int(supports), -int(history.get("level") == "ESTABLISHED"),
                        ("low", "medium", "high").index(data[n]["cost"]), n)
            name = min(pool, key=priority)
            rule = data[name]
            covered = pool.pop(name)
            picks.append(dict(name=name, fit=sorted(covered), firstTest=rule["firstTest"],
                              predict=rule["outcomes"], stop=rule["stop"],
                              contributionOptions=contributions(rule["outcomes"]),
                              evidence=(evidence or {}).get(role, {}).get(name, dict(level="EXPLORATORY"))))
            # Order alone supports two distinct checks. Show the other eligible
            # route when there are no uncovered gaps.
            other = {"lts-structural-obstruction", "lts-sylow-hall-analysis"} - {name}
            alternative = next(iter(other)) if len(other) == 1 else None
            same = (alternative in pool and "odd-group-order" in covered
                    and "odd-group-order" in pool[alternative])
            pool = {n: v-covered for n, v in pool.items() if v-covered}
            if same and not pool and len(picks) < 3:
                pool[alternative] = {"odd-group-order"}
        result[role] = picks
    return result

def granted(signals, allowed):
    matches = {m["profile"]: len(signals.intersection(m["when"])) for m in METHOD_RULES.values()
               if m.get("profile") in allowed and signals.intersection(m["when"])
               and not signals.intersection(m["avoid"])}
    return min(matches, key=lambda key: (-matches[key], key), default=None)


def advice(tags, roles, limit, **options):
    """Share one small method budget across the roles, one distinct test at a time."""
    picks = select(tags, roles, **options)
    chosen, seen = {}, set()
    for i in range(3):
        for role, items in picks.items():
            if i >= len(items) or items[i]["name"] in seen:
                continue
            chosen.setdefault(role, []).append(items[i])
            seen.add(items[i]["name"])
            if len(seen) == limit:
                return chosen
    return chosen
