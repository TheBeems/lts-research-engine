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
                     r"measur\w*|banach|compact|differentiable|category|groups?|zariski|"
                     r"homotopy|genus|algebraic|elliptic|modular|summable|k-theory|"
                     r"fourier|galois|riemannian|spectr\w+|bundles?|asymptotic|zeta|"
                     r"functors?|shtukas?|first.order|modules?|uncountable|forcing|"
                     r"lie algebra|manifold|p.adic|jacobian|newform|cohen|smooth)\b", re.I)
EXTERNAL = re.compile(r"https?://|arxiv|literature|reference|citation|this paper|theorem [A-Z0-9]\.|"
                      r"corollary \d|['’]s (?:lemma|theorem)|relationship between|newcommand", re.I)
ELEMENTARY = re.compile(r"\b(?:parity|divides|divisible|divisibility|modulo|gcd|factorial|"
                        r"remainder|binomial|even integer|odd integer|finite sum)\b|[∣%]", re.I)
CONCRETE = re.compile(r"\b(?:integers?|divisibility|divides|divisible|gcd|odd|even|digits?|"
                      r"parity|vertices|edges?|subsets?|permutations?|prime numbers?)\b|[ℕ∣]", re.I)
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


COMMON = set("what which when with from have this then there that suppose given prove problem show "
             "proof solution theorem lemma natural integer number real known result equal main example "
             "some every where such holds only positive negative prime type math statement true false".split())


def keywords(value):
    words = re.findall("[a-z]{4,}", re.sub("([a-z])([A-Z])", r"\1 \2", value).lower())
    return {word.removesuffix("s") for word in words} - COMMON


def plausible(row, hit):
    """A public search hit is only a lead. Ignore generic words and namespace-only matches."""
    if (not isinstance(hit, dict) or hit.get("private") is not False or hit.get("stale")
            or hit.get("status") not in ("proved", "solved") or not isinstance(hit.get("signature"), str)):
        return False
    wanted = keywords(row.get("title", "")+" "+row["statement"])
    signature = keywords(hit["signature"])
    overlap = wanted & (signature | keywords(str(hit.get("name", ""))))
    return (bool(wanted & signature) and len(overlap) >= 2 and len(overlap)*3 >= 2*len(wanted)
            and not re.search(r"\bH\d+\b", hit["signature"]))


def score(row, past):
    body = row["statement"]
    terms = row.get("title", "")+" "+body
    hard = bool(row.get("prize") or HARD.search(row["key"]+" "+terms))
    direct = bool(DIRECT.search(body))
    known = row["kind"] in ("known", "warmup")
    step = row["kind"] == "step" or ".R" in row["key"]
    statement = row["kind"] == "unformalized"
    complex_types = bool(COMPLEX.search(terms))
    external = bool(EXTERNAL.search(terms))
    elementary = bool(ELEMENTARY.search(terms)) and not (complex_types or external)
    simple = bool(SIMPLE.search(terms)) and not complex_types
    major = bool(re.search(r"['’]s theorem|[⁰¹²³⁴⁵⁶⁷⁸⁹]{3,}|\d{7,}|lower bound|upper bound", terms, re.I))
    # Availability on the desk is a proxy. Re-read primary sources before working.
    reuse = 14 if known or step else 10 if statement or direct else 2
    if row.get("lemmaHint"):
        reuse = 30 if direct and not complex_types else 18
    lean = 4 if complex_types else 25 if elementary else 14 if simple and body else 10 if body else 4
    depth = len(re.findall(r"∀|∃|→|\b(?:if|exists|every|such that)\b", body, re.I))
    steps = 20 if direct and depth <= 2 else 12 if body and depth <= 3 else 6 if body else 3
    if major or complex_types:
        steps = min(steps, 4)
    # Simple wording does not make an unresolved theorem easy. Look for a concrete
    # reduction or matching declaration before preferring full proofs to translation.
    supported = bool(row.get("lemmaHint") or (direct and depth <= 2 and not complex_types))
    if not statement and not supported:
        reuse = min(reuse, 5)
        steps = min(steps, 5)
    if step and depth > 3:
        lean = min(lean, 8)
    # Generic words like "finite" or "product" also occur in advanced questions.
    if statement and not (row.get("lemmaHint") or CONCRETE.search(terms)):
        lean = min(lean, 6)
        steps = min(steps, 5)
    elif statement and not external and not complex_types and simple and "?" in terms:
        steps = min(20, steps+4)
    source = 15 if body and step else 10 if body and row.get("source") else 6 if body else 2
    if external:
        source = 0
    prior = 5 if past is None else max(0, 10-5*past[shared.problem(row["key"])])
    unbounded = row["kind"] == "open" and not step and not row.get("lemmaHint")
    penalty = 40 if unbounded or (hard and not (step and direct and elementary)) else 15 if major or external else 0
    return dict(reuse=reuse, lean=lean, steps=steps, source=source, vault=prior, penalty=penalty,
                total=max(0, reuse+lean+steps+source+prior-penalty))


def rank(rows, past):
    scored = [dict(r, feasibility=score(r, past)) for r in rows]
    ordered = sorted(scored, key=lambda r: (-r["feasibility"]["total"], r["difficulty"], r["key"]))
    selected = {}
    for row in ordered:
        root = shared.problem(row["key"])
        topic = root.split(".")[0] if row["kind"] != "unformalized" else root
        selected.setdefault(topic, row)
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
