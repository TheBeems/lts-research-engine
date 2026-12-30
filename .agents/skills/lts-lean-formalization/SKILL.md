---
name: lts-lean-formalization
description: Formalize a named live obligation in Lean with narrow imports, one exact contribution file, source fidelity, and official upstream evidence. Use for Lean proof design, implementation, repair, and dependency audits; do not use for numerical exploration or merely cosmetic refactors.
---

# Lean Formalization

For a reusable proof shape, list `lts-research lean-patterns`. Read one with
`lts-research lean-patterns FiniteCoverage`, for example. Treat the text as
an unverified sketch. Check the exact local statement, allowed imports and
toolchain. Never import the engine or add an extra submission file for it.

Follow the LTS project guide. Only official upstream LTS Actions establishes an official verdict. By default do not execute Lean locally. An explicitly enabled, host-permitted isolated CLI may supply local compiler diagnostics or the exact LTS checker result; never invoke raw Lean, Lake, Elan or personal fork Actions. A read-only specialist requests the lead to run the checker.

## Choose a target

Use the [hard-theorem review](../lts-mathematical-research/references/proof-review.md)
before editing. Confirm the exact live LTS target, upstream file path,
revision, declaration and permitted imports. Identify the first unproved
input, its definitions and first consumer. Preserve pre-existing changes.
Do not add an unrelated dependency simply to make a proof easier to import.

Confirm that prerequisites exist at the pinned source revision. For a new estimate, use
the [numerical truth check](../lts-mathematical-research/SKILL.md) first.

Before formalizing a restricted branch of a full proof, run the
[full-proof check](../lts-mathematical-research/SKILL.md#cover-the-whole-claim).
Compare the actual Lean hypotheses of both cases with the proposed
case distinction and identify the declaration that will combine them.
If a legal input falls between them, address that gap first.

## Reuse external proofs responsibly

For a library import, record the pinned package, module and declaration.
For copied or adapted code, also check the license at that revision,
identify the upstream author and file, retain required notices and mark
changes as required. Credit the underlying mathematical argument separately.
If redistribution rights are uncertain, leave that code out and continue
with an independent proof where possible.

## Make one proof change

When a finite exact check or symbolic obstruction is the missing input,
use [compact certificates](references/compact-certificates.md) on demand:
independent replay, kernel-valid rows, exact stitching and the original
consumer theorem. Keep the unbounded bridge explicit.

Before editing, inspect the target file's role and every reused declaration's
exact owner, signature, namespace and hypotheses. Keep the contribution in
the one exact LTS file required by the current protocol. For a proof or
reduction, start with the exact import prescribed for the target. Every
additional import must be `Mathlib` or a `Mathlib.*` module. A first
statement imports only Mathlib or its modules. Put imports before the body.
Presence on upstream main does not authorize another LTS import.
A missing reusable lemma is a helper inside that file,
or a separate registered obligation to solve first, not a new library,
facade or auxiliary submission file. Use
[proof architecture](../lts-proof-architecture/SKILL.md) to trace cases and
dependencies, including their first consumers.

Do not add project-local axioms, `admit`, `native_decide`, bodyless constants,
opaque proof shortcuts, or `sorry`. The only exception is the exact
first-statement route described in [LTS delivery](../lts-submit/SKILL.md),
not a proof or reduction. Keep exploratory commands and tactic suggestions
out of the submitted file. Use static inspection and pinned public source. If the separate CLI is ready, the lead may run `lean compile` or `lean check` at the exact source revision and candidate path, then revise against the diagnostics.

For aliases carrying order or other typeclass instances, inspect elaborated
parameters and prove the intended direction. A type ascription can leave a
different instance in use. Check namespace resolution in the destination.
After generalizing a fixed parameter, scan both the statement and the proof
for stale literals. Recheck the consumer with the actual dependency objects.

## Verify the change

1. Inspect changed source for placeholders, discovery commands and hidden assumptions.
2. If enabled, obtain the local checker receipt for the exact digest and current source, repair any compiler or lint failure, and require a fresh receipt for every edit. Obtain official upstream evidence after submission.
3. Check available upstream axiom evidence and record any unverified assumptions.
4. Check both versions of the diff and any new source files. For example,
   from the project root in a shell that supports single quotes, run the
   following commands. Inspect each result before continuing.

```sh
git status --short --untracked-files=all
git diff --check
git diff --cached --check
git diff -- '*.lean'
git diff --cached -- '*.lean'
git ls-files --others --exclude-standard -- '*.lean'
```

Read the new files from the last command as well. A normal diff omits
untracked files. Compare changed theorem types, proof bodies, new structure
fields, definitions and actual arguments at call sites. A short application
of a previously proved lemma can be substantive. A long proof can still
assume the very estimate it claims to establish.

If the official check times out, distinguish resource failure from a
rejected proof. Inspect the exact public logs and changed source; do not
rerun official CI or submit a probe. An authorized local repair check is separate. For a current, exact rejection,
review a focused repair and use the existing individual PR route. If output
is incomplete, preserve uncertainty. Credit a proof only for the checked
implication it establishes.

## Audit the advertised LTS theorem

Compare the exact submitted declaration and its type with the registered
statement or reduction leaf at the pinned source revision. Preserve imports,
namespace, hypotheses, binder types and required metadata. Check actual
definitions rather than replacing the advertised claim with a convenient
alias or a narrower predicate. For reductions, determine the obligation of
each hypothesis and show that their conjunction implies the parent. Keep
unverified assumptions explicit.

Record official checker evidence for the exact file and head separately
from submission, merge, credit and human review. A static review or another
agent's successful proof is not a verdict for the submitted bytes.
