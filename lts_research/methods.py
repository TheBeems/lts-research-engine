"""Offline method hints. Static suitability is independent of usage and permissions."""
from functools import lru_cache
from pathlib import Path
import re

from . import desk_skills, skill_files
from .config import WORKERS, check, fields, parse

ROLES = ("lead", *WORKERS)
FIXED = ("operation", "workflow", "review", "selection")
CATEGORIES = (*FIXED, "structure", "proof", "reconstruction", "refutation", "formalization")
TAGS = ("when", "avoid", "roles", "capabilities", "complements", "outcomes", "stop")


def validate(data):
    fields(data, skill_files.NAMES)
    for name, rule in data.items():
        fields(rule, (*TAGS, "category", "cost"))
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
    return validate(parse((Path(__file__).with_name("templates") / "methods.json").read_bytes()))


def catalogue(role=None, details=False):
    return [dict(item, **({"metadata": registry()[item["name"]]} if details and item["source"] == "engine" else {}))
            for item in desk_skills.catalogue()
            if not role or role in registry().get(item["name"], {}).get("roles", ())]
