---
name: lts-certificate-design
description: Design, generate, and replay large bounded Lean certificates using compact row data and reusable kernel-checked assemblers. Use whenever a proof requires many finite witnesses, modular residues, interval rows, primality checks, exact linear-inequality certificates, or computation traces; for unbounded analytic claims, use only after a justified tail bound or cutoff reduces the obligation to finite replay.
---

# Finite Certificates

For a concrete stitched trace or exact structural obstruction, see the
[compact certificate workflow and pinned public example](../lts-lean-formalization/references/compact-certificates.md).

When a certificate relies on a numerical optimum, see
[an exact dual check](references/boundary.md).

Read the live obligation, the exact consumer theorem, and the project's Lean
style and proof-architecture guidance before designing certificate output.

## Establish the finite domain first

Give the proof that every unresolved case lies in the proposed finite set.
Name the cutoff theorem, its endpoint conventions and the argument covering
the complement. For a statement already quantified over a finite set, identify
that set and prove that the enumeration covers it. Connect this reduction
to the exact consumer before designing a certificate format, generating
rows or timing an assembler.

For example, if the analytic theorem covers every integer $n>N$ and the
claim starts at $n=2$, the remaining set is $2\le n\le N$. The endpoint
$N$ still needs coverage when $N\ge2$. A search with a configured limit of
$N$ supplies no such reduction. If the cutoff is missing, return to the
[mathematical argument](../lts-mathematical-research/SKILL.md). Preserve a
useful diagnostic separately.

## Required architecture

Build the non-generated certificate interface before generating data. Define a
small row or chunk type, its local validity predicate, composition/append
lemmas, an ordered coverage predicate, and one reusable assembler that derives
the exact consumer theorem from valid covering rows.

Generated source must primarily contain compact data plus one bounded validity
proof per row. Do not generate one file or one independent proof per witness,
repeat the same branch tree for every bounded value, or duplicate large state
literals when a list, `Fin`-indexed family, array, computable owner function,
recursive trace, or checkpointed row can be checked once and reused.

Handle exceptional expensive witnesses in shared replay rows. Prove the row
property once, derive individual consequences by membership only when an
existing consumer requires their names, and keep those wrappers cheap. Never
rerun the expensive computation independently for every wrapper.

For chained computations, store each transition input once. Assemble several
steps through a generic recursive trace and retain only enough checkpoint
states to bound elaboration memory and support CI sharding. Keep logically
independent certificate families as separately cacheable targets.

## Pre-generation gate

Generate one representative row before producing the full family. Count
source bytes and declarations statically. Separate measured values from
estimates when projecting to the full domain. For elaboration time, peak
memory and kernel replay cite comparable existing measurements with their
revision and scope. Mark unavailable metrics unknown. If feasibility depends
on them, keep that risk open or reduce the proposed size.

Never submit a probe or rerun CI for measurements. Only the lead may request
diagnostics through an explicitly enabled, permitted isolated CLI under
[Lean formalization](../lts-lean-formalization/SKILL.md). Only official
upstream LTS checks establish acceptance.
Compare at least the compact-row design against the naive per-witness design.
If the compact encoding causes quadratic lookup or reduction, change the data
structure or row size; do not fall back automatically to emitted proof
branches.

Stop and redesign before full generation when the projection implies thousands
of near-identical modules, hundreds of megabytes of repeated proof syntax, or
replay units too large for the intended CI runner. File count and chunk size
are engineering parameters, not mathematical declarations.

## Soundness and provenance

Keep the generator deterministic and test the schema, domain cardinality,
boundary rows, uniqueness, complete coverage, and semantic hash. Preserve the
source archive identity and any independently checked manifest. Generated data
is not a proof until Lean checks the row validity and the generic assembler
checks coverage.

Do not use project-local axioms, `sorry`, `admit`, `native_decide`, bodyless
constants, opaque proof shortcuts, or unchecked external residue claims. Use
kernel-replayable arithmetic and inspect the final theorem's axiom surface.

## Certified analytic observations

For a numerical estimate, distinguish an approximate value from an exact
rational interval with a proved error bound. State the terminal predicate
with endpoint conventions. For a dyadic cell at precision k, for example,
check the rational endpoints lo ≤ hi and require
floor(2^k lo) = floor(2^k hi) = the specified cell. A tolerance between
two floating-point outputs is not this check. If an endpoint can cross a
boundary, refine or keep the result unresolved. Preserve the derivation,
source and result digests when available, independent replay and scope.
An exact interval or analytic identity is not a geometric comparison theorem
or proof of the original assertion.

## Optional analytic tail certificates

Use `analytic-tail`, `remainder-bound` or `dyadic-enclosure` when a
specific omitted infinite contribution could change a sign, comparison,
cutoff or cell. For an unbounded claim without a remainder theorem, return
to mathematical research; do not treat a bigger sample as a tail bound.

- Freeze the exact series, integral or recursive family, the domain,
  cutoff and endpoint conventions, and the consumer inequality.
- Prove convergence where needed, then derive a two-sided remainder
  enclosure (direct comparison, monotone integral, geometric domination,
  or a justified signed remainder theorem). State its assumptions and
  exceptional cases. For divergent quantities use an explicitly proved
  lower bound, not a fictitious convergent tail.
- Use rational outward rounding for finite terms and combine with the
  remainder. Distinguish the tail magnitude, the enclosure width and
  arithmetic precision. Compare the resulting endpoints with the exact
  consumer threshold. A narrow enclosure does not imply an exact identity.
- Stop at a certified sign, cell or strict margin; if the interval straddles
  the threshold, refine only when a proved improvement can resolve it.
  Preserve the gap when the limiting argument is missing.

Return the cutoff theorem, domain, exact endpoints and error theorem,
consumer implication, replay scope and remaining obligation. Store these
in the existing round note, with hashes of exact artifacts and independent
check when available. This is optional research advice, not a delivery gate.
See [tail examples](references/tail-certificates.md).

## Optional exact linear-inequality certificates

When a valid inequality argument is a nonnegative combination of a finite
row system, independently reconstruct A·x ≤ b and freeze its ordered rows,
assumptions, variable domain and desired conclusion before receiving
multipliers. Use the existing `verification freeze/check` family
`farkas` if helpful; preserve the reviewer's plan digest separately. For
a weighted conclusion c·x ≤ d, check λ≥0, λᵀA=c and λᵀb≤d exactly; for
infeasibility, check λᵀA=0 and λᵀb<0. Give each frozen row an exact
nonnegative weight, with at least one positive. For x ≤ 1 and x ≤ 2,
weights (1,0) certify x ≤ 1. Reject (1) as incomplete, (0,0) as vacuous,
and floating-point or negative weights. Do not conflate a weighted
conclusion with a contradiction or infer the premises are feasible.

A replay proves only the frozen linear system's algebra. Prove that the
chosen inequalities express the actual obligation; reconstruct their
typed Lean data independently and use a reusable soundness theorem.
When authorized, the optional isolated local Lean checker may diagnose
that formal proof; only the official upstream verdict is official. This
method is advisory, not a required submission gate.

## Work and migration order

Finish reusable assemblers and all other non-certificate Lean obligations
before spending work cycles on full replay. Continue independent source work while the official check is pending.

When replacing an existing verbose certificate, preserve the old generated
family until the compact replacement exports the exact consumer declarations
and replays successfully. Switch imports first, verify coverage and axioms,
then remove the obsolete family in a separate reversible commit. Never delete
build caches to make room without explicit authorization and a verified disk
diagnosis.

Review representative rows before family aggregation. Require official evidence for the final consumer and its coverage.
