# Optional proof-progress feedback

The proof-progress and countercheck skills already require a precise gap,
scope and a distinct next test. Observe/Evolve can retain this compact
measurement in the existing native assignment and Dot round. It is advisory,
not a new proof language, database, workflow, approval gate or scoring rule.

## Read the result of a desk round

In `chat summary ROUND` compare `acceptedByScope` and `proofProgress` in the
total, route and skill combination reports. Count submitted assignments
with a recorded accepted or merged verdict by reported scope. A proof of
a reduction child or a step assignment counts as `stepProof`. A submitted
reduction counts as `reduction` even when the assignment is a root.
Missing scope stays unknown. These are diary observations, not new verdicts.

Progress counts attempts excluding skips. `withClosure` counts attempts
reporting at least one resolved obligation, including negative results.
It is null without observations. Inspect the evidence class and independent
review before attributing improvement. A group includes the whole attempt's
time and usage. Groups can overlap and do not establish causal skill effects.

## Record a real observation

After actual work, keep readable statements of the route, first unsupported
implication, resolved obligations, scope and exact evidence in the normal
private research attachment. Use stable SHA-256 identifiers of those exact
statements; reuse an identifier for the same mathematical obligation rather
than for a rewritten file or another conjecture. For a bounded test, use an
exact digest of a canonical description of the actual tested population,
bounds and test (not the changing output file or number of successful runs).
Changing the test or scope changes its identifier. Never hash private data for
external sharing: these fields stay in the private observation.

The optional `proofProgress` object contains:

| Field | Meaning |
|---|---|
| `routeSha256` | Stable identity of the exact proof route and target statement. |
| `firstMissingBefore` | Exact first unsupported implication when entering this work. |
| `firstMissingAfter` | First unsupported implication after work; null only if this tracked route has no remaining link and the starting link is in `closed`. |
| `closed` | Distinct obligation hashes actually resolved on this route; [] means observed none, never unknown. A refutation may resolve an obligation negatively; see evidence class. |
| `evidenceClass` | One of `bounded-example`, `general-proof`, `reduction`, `counterexample`, `stronger-bound`, `witness-preservation`, `ruled-out-approach`, `obstruction`. Report the actual scope, not the hoped-for theorem. |
| `scopeSha256` | Stable digest of what the evidence actually addresses, including any bound or assumptions. |
| `evidenceSha256` | Exact selected evidence artifact or native attachment digest, as described below. |

All digest fields are 64 lowercase hexadecimal characters. A finite success
can establish a finite obligation or aid a proof, but cannot close an
unbounded obligation from repetition alone. A counterexample must satisfy all
hypotheses of the claim it refutes. To record no observation or an unknown
first missing link, omit `proofProgress` or set it to null. Do not fabricate
historical data or fill in missing costs.

- **Dot:** add this object to the existing `dot-observer close` JSON.
  Its evidence digest must be an exact selected artifact in that close.
  Use the unchanged `researchSeconds` from the close; unknown is null. A
  bounded-only round eligible for advisory repetition uses artifact kind
  `observation`; proof/reduction/witness/counterexample results must instead
  be classified at their actual scope. The existing canonical Vault round
  and immutable supplements already preserve/restore these fields. No new
  events, extra archive or duplicate result identity are necessary.
- **Native:** add this object to the existing `chat record` item's
  `observation`. Its evidence digest is the SHA-256 of the exact canonical
  JSON `report.work` (the existing Python `fingerprint(work)` encoding).
  Optionally include `researchSeconds` for actually measured research within
  assignment seconds; omit or set null when unavailable. This number is not
  inferred from whole assignment elapsed time, token estimates or from
  configured agent counts.

The reported closure metric counts unique obligation IDs scoped to exact
target and route, separately by evidence class. The reviewed-evidence
closure metric counts those whose selected artifact or native attachment
has actual linked review evidence (or actual official acceptance for Dot).
A hash association and an observer classification alone are **not** a
mathematical check of implication coverage; inspect the independent review
and exact proof. Ordinary Lean pass alone does not upgrade this metric.
Official verdicts remain separate. Missing measurements stay null and do not
count as failures or successful closures.

## Advisory method selection and evaluation

With private observation and an enabled Method Strategist, request:

    lts-research --project PROJECT strategy preview TARGET --gap stall --proof-progress EXACT_PUBLIC_REVISION

Only the newest two measured, distinct non-overlapping rounds within an
exact target/revision and comparable recorded team, method and budget can
offer `consider-method-switch`: both must have the same route, unchanged
first missing implication, unchanged bounded evidence scope, no closed
obligations and actual positive research time. Mixed substantive artifacts,
incomplete Dot rounds, native non-incomplete/contribution/lemma signals,
different scope/method, genuinely new evidence, a changed gap, missing
actual data or a closed obligation do not trigger it. Native Evolve trials
continue to exclude repeated mathematical roots from effectiveness comparisons.
Dot and native histories never form a joint fictitious cohort. A same-scope
advisory is a suggestion to try a distinct falsifiable test, not a command to
abort, switch a skill automatically, dispatch another agent, or relax checking.
The lead still decides. The option is absent by default.

For phase 5, compare methods using the existing matched cohort reports.
Their optional proof-progress metrics report measured/unknown observations,
unique reported and linked-reviewed closures, evidence classes, and actual
research seconds only when known. Keep independent core outcomes, official
Lean/acceptance, total cost and coverage beside these measurements. Compare
equal budgets and unseen independent roots; raw bounded-example totals and
arithmetic closure counts alone never establish a methodological improvement.
Historical records without the optional field remain readable, unmeasured
rather than retroactively labelled.

## Research inspiration and limits

Hugh Armstrong, [Witness State Theory, pinned research snapshot](https://github.com/theblobinc/Witness-State-Theory/tree/572e946fdc3676c5ece4a39b88ebf35ef6bc9b73) (documentation CC BY 4.0; code MIT):
the [Collatz state head](https://github.com/theblobinc/Witness-State-Theory/blob/572e946fdc3676c5ece4a39b88ebf35ef6bc9b73/labs/wst-collatz-lab/STATE_HEAD.md)
records consecutive **conditional** rounds 720 and 721 followed by a
redirection to the P2 core; the
[hyperbolic typing adjudication](https://github.com/theblobinc/Witness-State-Theory/blob/572e946fdc3676c5ece4a39b88ebf35ef6bc9b73/labs/wst-collatz-lab/docs/hyperbolic-typing-adjudication-2026-12-25.md)
separates tested CEGIS evidence from a proposed proof; the
[corpus correction](https://github.com/theblobinc/Witness-State-Theory/blob/572e946fdc3676c5ece4a39b88ebf35ef6bc9b73/labs/wst-arithmetic-synthesis-lab/run140b_corpus_collatz_correction.md)
illustrates why one statistic cannot justify a wider claim. These motivate
more precise evidence feedback, not an assertion that WST's conjectural
claims are proved or that any fixed number of rounds mandates termination.
