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

## Optional version 2

Keep all version 1 fields. Set `version` to 2 and name the `consumer`,
available `sideInformation` (write "none" if absent), state `equivalence`
and `horizon` (single, bounded or unbounded). Each transformation also
needs a typed `interface`, `dependsOn` (input or one earlier step name)
and `direction` (both for equivalence, forward or backward for reduction).
For example, consider the update x ↦ x+1 then observe parity. With equal
input parity, the successor parity agrees. Absolute position is lost.

```json
{"name":"shift","kind":"reduction","rule":"add one","guard":"integer",
 "loss":"exact input hidden by parity","interface":"integer to parity",
 "dependsOn":"input","direction":"forward"}
```

Forward means the source claim implies the image claim. To solve the
source from an image proof, justify the reverse direction. Check that
one stage supplies the next guard, preserves cancellations and carries
any error budget. If two Lipschitz stages add errors e and f and the
second has constant M, propagate M e + f. State the metric and domains.
For unbounded work record the induction, compactness or descent bridge,
even when open. Set `bridgeClaim` to the exact claim of that one obligation
only for the unbounded horizon. A finite prefix cannot close it. Use conditional
for a pending premise and imported for an external dependency. State
each dependency in evidence. Validation checks structure and privacy.
It cannot establish the bridge, theorem status or direction.


## Optional obstruction declarations (version 2)

Record a useful exact obstruction or unresolved subfamily alongside the
ordinary obligation, without creating another reduction. The optional
`obstructions` list has at most eight entries; scope and each premise
must be short, explicit mathematical statements. Refer to one exact
existing claim, not a new inferred classification.

```json
{"kind":"method-refuted","obligation":"modulo 8 preserves the next observation",
 "scope":"For positive odd integers with the specified observation",
 "assumptions":["positive odd n"],
 "remaining":["Check an observation preserving the actual next exponent"]}
```

Use `method-refuted` only for a refuted obligation about the method itself.
An actual `family-impossible` declaration requires a specific obligation
with status proved and exact sourceSha256/resultSha256 references; scope
and premises must identify that family precisely. This is still a **declared**
classification, pending independent revalidation on reuse. It never proves
another family impossible. Use `unresolved` for an open or conditional gap,
with remaining exceptions and the next obligation. The explicit atlas is
optional; older refuted entries are only refuted obligations, not assumed
family disproofs. No migration, new evidence grade or mandatory gate.

The [private structural recall guide](../../lts-skill-selection/references/structural-history.md)
explains the bounded local derived index and exact provenance cards.
