# Optional private witness contract

Use alongside the normal proof and review notes for a complex reduction.
The contract is a structured declaration, not an executable verifier, claim
of completeness, or publication gate. Keep types and proof obligations
explicit; do not fabricate hashes or mark proof obligations as proved
because a finite example succeeded.

Example (synthetic):

```json
{
  "version": 1,
  "witnessSpace": {"type": "positive odd integer", "domain": "n > 0, n odd"},
  "observations": [
    {"name": "residue", "definition": "n modulo 8", "range": "finite", "rangeEvidence": "four odd residues"}
  ],
  "transformations": [
    {"name": "accelerated step", "kind": "reduction", "rule": "divide 3n+1 by its highest power of 2", "guard": "positive odd n", "loss": "residue does not determine next exponent"}
  ],
  "proofObligations": [
    {"claim": "modulo 8 preserves the next observation", "status": "refuted", "evidence": "13 and 29 reach 5 and 11"}
  ],
  "scope": "Only exact state abstraction, not the global Collatz conjecture."
}
```

Observation range: boolean, finite, unbounded, unknown. Range evidence is a
bound or an explicit missing argument, not a guess. Transformation kind:
equivalence or reduction; record the guard and what is lost (say none only
if justified). Proof obligation status: open, proved, analytic,
bounded-verified, empirical, conjectured, refuted; include an exact
reference, domain/bound or remaining check. Evidence classifications are
declared by the researcher and never interpreted as an official verdict.
Optional sourceSha256/resultSha256 identify exact producing source and
result bytes when known; the existing round and checkpoint bind the
record and preserve it on readback. Use ordinary types and integers or
rationals; no new arithmetic or typed-zero notation is required.

For native chat attach this object as report.witnessContract; for Dot
prepare a project-relative experiments/witness-contract.json and give
`dot_vault prepare --witness-contract experiments/witness-contract.json`
along with the usual artifact and fields. Both project into existing
round research.json/results.md, and full private recall returns the
contract. Existing rounds are unchanged. Omit this optional field for
simple work or incomplete specifications; do not block an otherwise
eligible proof on the presence of a contract.

Source inspiration: tbi (Muse), *Witness-State Contract — Hodge Lab Rational
Certificates* and *Working With WST — Tested Claims and Corrected Assumptions*,
27 December 2026 (user-provided documents). We adopt the generic discipline,
not the external Hodge claims or its custom number representation. Finite
observation count, finite support, and transition-stable quotient are
distinct proof obligations. Treat all proposed invariance and comparison
theorems as claims to check, not imported facts.
