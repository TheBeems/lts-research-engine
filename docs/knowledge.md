# Mathematical source cards

The version 1 view in `lts_research.theorem_cards` is derived on demand.
Existing source searches retain their formats. Pass a single CFSG reference
to `cfsg`, a lab result to `collatz`, or a manuscript and its snapshot
revision to `paper`. Unknown mathematical details are null. A source can have
several declarations. Read their separate hypotheses before applying them.

Source identity consists of repository, exact revision and relative path.
An optional blob identifies file bytes. Status describes the external claim,
including conditional, bounded, open and refuted material. Neither presence
in a repository nor a matching filename verifies a target. Compatibility
records the external toolchain when known. No external imports are implied.
There is no network refresh or model call in these adapters.

CFSG details are opt-in. Read the exact source header with its enclosing
section and the definitions it references. These are excerpts, without
proofs or elaborated implicit arguments. Group summaries describe a family.
In particular the order list alone cannot identify a group. The conditional
Schreier projection consumes a typeclass instance. The separate catalogue
theorem still needs membership. A changed revision or blob requires review
and regeneration of the corresponding excerpt.

## General witness questions

Use `strategy preview example --gap quotient --principle-query observation`.
The ten principles are local and independent of the target name. Search for
exactness, shared-witness, composition, cancellation, typed-zero, leading-term,
transition, finite-signature or bounded-evidence. Lab discovery remains scoped
to the exact Collatz target family. Neither changes the proposed methods.

Page numbers refer to PDF positions in the combined revision 57 identified
by [its receipt](https://github.com/theblobinc/Witness-State-Theory/blob/13a091b69ba54aaa2946d7d44f739b412a96578d/revisions/rev57/RELEASE_RECEIPTS57.txt).
Adaptations paraphrase ideas. For engine exercises the page is conceptual
background only. Examples and checks are our own. For related distinctions see
[Lean quotients](https://lean-lang.org/theorem_proving_in_lean4/Axioms-and-Computation/)
and [van Glabbeek on bisimulation](https://cgi.cse.unsw.edu.au/~rvg/pub/Bisimulation.pdf).

## Results in manuscripts

A cached paper listing, a family's Lean page and a checked declaration are
three different things. Search returns a nullable `formalScope` per candidate.
At the reviewed OpenAI Math revision,
[family 382](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/lean/docs/382.md)
excludes general tensor bounds from its Comparator statements.
[Family 385](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/lean/docs/385.md)
does not cover the simultaneous adelic comparison theorem. Follow the source
locator and find the exact TeX label. The version describes the external
Lean project. Both entries remain manuscript claims.

Unknown revisions, stale or historical records and excluded papers provide
no current theorem advice. A null scope says nothing about truth or other
formalizations. Update cards only after rechecking both documents.

## Sharing evidence

Add `--evidence` to a strategy preview. Pass just `theoremEvidence` with
the public assignment to the Strategist. It contains up to three cards
within 8 KiB. Order follows reviewed papers, principles, lab, then groups.
Narrow the query if cards were omitted. Empty means abstain.

Keep the pre-decision packet with the original private inputs. Optionally
set `context.theoremDigest` at start to its `sha256` (canonical JSON excluding
that field). It becomes part of the frozen context. The digest binds the
declared input. It cannot attest what an agent read. Before shadow replay
compare the original packet digest with that context. Abstain on mismatch
or missing material. Never rerun retrieval to reconstruct missing input.

## Method predictions

`predict` lists possible method outputs. `contributionOptions` suggests
possible contribution categories. Keep choosing a single `prediction`
independently, including `unknown` when necessary. For example, the next
test can be useful even if no lemma results. In start or choose include
`"methodPredictions":{"lead":{"lts-proof-progress":"next-test"}}`
optionally. After closure record `methodOutputs` with the same shape for
observed uses only. Reporting compares role and method pairs. Missing
labels stay unknown. These declarations cannot establish correctness,
alter permissions or promote a method.
