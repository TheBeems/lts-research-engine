"""Exact replay of nonnegative linear-inequality certificates.

The reviewer supplies the system and desired conclusion independently.
The author supplies only a list of multipliers. No solver or code execution.
"""
from fractions import Fraction

from lts_research.config import check, fields

# Limits are for local replay cost, not mathematical hypotheses. Large systems
# may be handled with separately checked, composable certificates.
MAX_DIMENSION = 256
MAX_CELLS = 16_384
MAX_SCALAR_BITS = 512


def _scalar(value):
    """Integers or unique reduced [numerator, positive denominator] pairs."""
    def bounded_int(n):
        return type(n) is int and n.bit_length() <= MAX_SCALAR_BITS

    if bounded_int(value):
        return Fraction(value)
    check(isinstance(value, list) and len(value) == 2
          and all(bounded_int(n) for n in value),
          "Use exact bounded integers or reduced rational pairs.")
    numerator, denominator = value
    check(denominator > 1, "Use an integer or a positive denominator greater than one.")
    q = Fraction(numerator, denominator)
    check((q.numerator, q.denominator) == (numerator, denominator),
          "Use a reduced rational pair, or an integer.")
    return q


def _vector(values, count):
    check(isinstance(values, list) and len(values) == count, "Incorrect Farkas vector length.")
    return [_scalar(value) for value in values]


def _question(question):
    """Validate exact dimensions before arithmetic, and parse canonically."""
    fields(question, ("family", "kind", "matrix", "bounds"), ("conclusion",))
    check(question["family"] == "farkas", "Unsupported checker.")
    kind = question["kind"]
    check(kind in ("weighted-conclusion", "infeasible"), "Unknown Farkas certificate kind.")
    matrix = question["matrix"]
    check(isinstance(matrix, list) and 0 < len(matrix) <= MAX_DIMENSION,
          "Use a nonempty bounded Farkas matrix.")
    check(isinstance(matrix[0], list) and 0 < len(matrix[0]) <= MAX_DIMENSION
          and len(matrix)*len(matrix[0]) <= MAX_CELLS, "Invalid Farkas matrix dimension.")
    width = len(matrix[0])
    rows = [_vector(row, width) for row in matrix]
    bounds = _vector(question["bounds"], len(rows))
    if kind == "infeasible":
        check("conclusion" not in question, "An infeasibility certificate has no conclusion vector.")
        return rows, bounds, None, None
    check("conclusion" in question, "Missing independent Farkas conclusion.")
    conclusion = question["conclusion"]
    fields(conclusion, ("coefficients", "bound"))
    target = _vector(conclusion["coefficients"], width)
    check(any(target), "Use a nonzero conclusion; use infeasible for a contradiction.")
    return rows, bounds, target, _scalar(conclusion["bound"])


def size(question):
    """Number of inequalities in the frozen independently specified system."""
    rows, _, _, _ = _question(question)
    return len(rows)


def replay(question, multipliers):
    """Recompute Aᵀλ and bᵀλ exactly for the trusted question A x ≤ b.

    Weighted-conclusion accepts Aᵀλ=c, bᵀλ≤d. Infeasible accepts Aᵀλ=0,
    bᵀλ<0. Both require nonnegative, not-all-zero λ with every row assigned.
    A passed weighted conclusion does not decide whether the premises are feasible.
    """
    rows, bounds, target, target_bound = _question(question)
    weights = _vector(multipliers, len(rows))
    check(all(w >= 0 for w in weights), "Farkas multipliers must be nonnegative.")
    check(any(weights), "Use at least one positive Farkas multiplier.")
    combined = [sum((w * row[j] for w, row in zip(weights, rows)), Fraction(0))
                for j in range(len(rows[0]))]
    bound = sum((w*b for w, b in zip(weights, bounds)), Fraction(0))
    if target is None:
        coefficient_match = not any(combined)
        bound_match = bound < 0
    else:
        coefficient_match = combined == target
        bound_match = bound <= target_bound
    return dict(passed=coefficient_match and bound_match, kind=question["kind"],
                checked=len(rows), coefficientMatch=coefficient_match, boundMatch=bound_match)
