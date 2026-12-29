---
name: lts-symbolic-rank-certificates
description: Derive exact rank lower bounds and simultaneous nonvanishing certificates from symbolic minors of genuinely parameterized matrices, with field and specialization obligations.
---

# Symbolic rank and generic avoidance

Use when a proposed witness or collection of exact linear constraints admits
a genuine parameterized matrix, and the missing step is a rank lower bound
or simultaneous nonvanishing. Generic “rank”, rank drop or a numerical
determinant alone is not a fit.

1. Pin the original admissible parameters, field, characteristic and actual
   entries. Explain the map from a parameter to the legal original object
   and the exact consumer of the rank. Include parameter relations and
   denominators and track where any chart is valid.
2. Find an exact specialization with an r×r minor of nonzero determinant,
   or compute its nonzero polynomial coefficient symbolically. Verify row
   and column identities and dimensions. A nonzero polynomial minor proves
   rank ≥r over the function field for independent variables; at a
   specialization only when that minor evaluates nonzero. For algebraic
   parameter relations check nonvanishing on the actual parameter space,
   not just in the ambient polynomial ring.
3. For simultaneous conditions form the product of the required nonzero
   minors and any nonvanishing guards. A product of nonzero polynomials is
   nonzero in an integral domain; over an infinite field with free
   parameters there is a point of nonvanishing. For a finite field or a
   constrained/integral/Boolean parameter set, prove a point exists in that
   set, use a valid degree/coverage theorem, or give an exact legal point.
   Nonzero-polynomial status alone does not prove all specializations work.
4. For ideal/linear avoidance use a finite coefficient matrix at the
   justified degree. Supply the actual homogeneous multiplication columns,
   show full span of the required monomials, and derive why a common zero
   contradicts that span. Do not assume a Nullstellensatz identity or
   degree bound. A rank lower bound does not prove exact rank without an
   independent upper bound, nor does rank alone prove a legal matching.
5. Replay the chosen minor and specialization exactly; distinguish
   determinant computation, generic validity, admissible-point existence,
   and the original conclusion. Check excluded strata and boundary
   denominators. For proof transport use
   [witness preservation](../lts-witness-preservation/SKILL.md); if a graded
   operator identity provides rank without a minor use
   [graded operators](../lts-graded-operator-method/SKILL.md).

For `rank-minor` on a columnwise determinant descent, inspect the
[GLN reference](../lts-arithmetic-tensor/references/gluing.md).
Prove the actual nonzero determinant and the allowed linear maps from
the extension to the base; a separate map for each column does not imply
a common map or a legal simultaneous witness. For
`minimal-polynomial-degree`, verify the exact nonzero polynomial and
the theorem giving its invariant consequence at a specialization.
That invariant is not matrix rank, and the polynomial need not be a minor.
Use the same admissible-parameter and nonvanishing checks; report a
minimal-polynomial degree bound only, unless an independent bridge proves
the requested rank or witness claim.

Return the field, genuinely admissible parameterization, row/column selection,
nonzero certificate, specialization domain, exact rank consequence and
remaining witness/legality obligation. Stop on an identically vanishing minor,
unrealized parameterization, incompatible field or a missing admissible point.

See [worked examples and Faber proposal](references/examples.md) and
[reference scope](references/source.md). No new publication gates.
