"""Cheap, auditable feasibility estimates for automatic Quick Wins discovery."""
from collections import Counter
from contextlib import closing
import re
import sqlite3

from . import shared
from .config import ConfigError

# These are signals for triage only. A short title is never evidence of a short proof.
HARD = re.compile(r"conjecture|millennium|unsolved|burnside|hilbert.smith|local.?uniformization|"
                  r"resolution.of.singularities|andrica|goldbach|riemann.hypothesis|navier.stokes", re.I)
SIMPLE = re.compile(r"\b(finite|natural|integer|divisib\w*|modulo|gcd|prime|rational|sum|product|ineq\w*|"
                    r"even|odd|polynomial|cardinality|Nat|Finset)\b|[ℕℤℚ]", re.I)
COMPLEX = re.compile(r"\b(schemes?|manifolds?|homology|cohomology|topological|variet\w+|"
                     r"measur\w*|banach|compact|differentiable|category|groups?)\b", re.I)
DIRECT = re.compile(r"\b(by definition|iff|equivalent|special case|corollary|lemma|counterexample|"
                    r"identity|closed form|divides|gcd|modulo|parity)\b|↔", re.I)


def history(root, permissions):
    """Read only local root counts. Never send notes or identifiers from the Vault to a provider."""
    if permissions["storage"] not in ("vault", "vault-read"):
        return None
    try:
        cfg = shared.config(root)
        if not cfg:
            return None
        with closing(shared.cache(root, cfg)) as db:
            return Counter(dict(db.execute("SELECT root, count(*) FROM targets GROUP BY root")))
    except (OSError, sqlite3.Error, ConfigError, KeyError):
        return None


def score(row, past):
    body = row["statement"]
    terms = row.get("title", "")+" "+body
    hard = bool(row.get("prize") or HARD.search(row["key"]+" "+terms))
    direct = bool(DIRECT.search(body))
    known = row["kind"] in ("known", "warmup")
    step = row["kind"] == "step" or ".R" in row["key"]
    statement = row["kind"] == "unformalized"
    simple = bool(SIMPLE.search(terms))
    complex_types = bool(COMPLEX.search(terms))
    # Availability on the desk is a proxy. Re-read primary sources before working.
    reuse = 30 if row.get("reusable") else 18 if known or step else 10 if statement or direct else 2
    lean = 4 if complex_types else 25 if simple and body else 13 if body else 6
    depth = len(re.findall(r"∀|∃|→|\b(?:if|exists|every|such that)\b", body, re.I))
    steps = 20 if direct and depth <= 2 else 14 if body and depth <= 3 else 6 if body else 3
    source = 15 if body and row.get("source") and (known or statement) else 10 if body and step else 6 if body else 2
    prior = 5 if past is None else max(0, 10-5*past[shared.problem(row["key"])])
    penalty = 40 if hard and not (step and direct and simple) else 0
    return dict(reuse=reuse, lean=lean, steps=steps, source=source, vault=prior, penalty=penalty,
                total=max(0, reuse+lean+steps+source+prior-penalty))


def rank(rows, past):
    scored = [dict(r, feasibility=score(r, past)) for r in rows]
    ordered = sorted(scored, key=lambda r: (-r["feasibility"]["total"], r["difficulty"], r["key"]))
    selected = {}
    for row in ordered:
        selected.setdefault(shared.problem(row["key"]), row)
        if len(selected) == 5:
            break
    return list(selected.values())


def plan(answer):
    """Require a concrete bounded route before spending any specialist turns."""
    route, test = (answer.get(key) for key in ("route", "test"))
    if not all(isinstance(v, str) and 10 <= len(v.strip()) <= 400 for v in (route, test)):
        return None
    if route.strip().casefold() == test.strip().casefold():
        return None
    return dict(route=route.strip(), test=test.strip())
