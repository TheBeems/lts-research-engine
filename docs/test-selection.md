# Test selection for LTS

## What the merge checks protect

The fixed list in [test_tiers.py](../tools/test_tiers.py) contains eleven existing
checks. A failure in any of these areas can change what LTS receives or what we
report about the result.

| LTS risk | Required evidence | Checks |
| --- | --- | ---: |
| Incorrect submission or receipt | One complete simulated delivery with exact attribution and receipt | 1 |
| Acting without authority | Incomplete review blocks a claim, manual delivery requires permission and a matching marker | 2 |
| Unresolved claim | A successful client exit with a missing or mismatched saved lease blocks the next assignment until reconciliation | 1 |
| Continuing after a stop | STOP releases the assignment without publication | 1 |
| Disclosure or duplicate dispatch | Direct and coordinated desk requests preserve lease secrecy, refusals and cooldowns. Pending receipts, changed local bytes and uncertain GitHub writes block unsafe delivery | 2 |
| Wrong target or stale evidence | Reject invalid live file changes and recheck the inventory before publication | 2 |
| False verdict or credit | Reject stale or tampered workflow evidence and distinguish batch, merge and credit outcomes | 2 |

The single deadline includes Git checks, startup, selected tests and any relevant
JavaScript checks. The supervisor reserves two seconds for cleanup. A timeout,
missing test or skip blocks approval. Keep the timing output with the PR. Reuse
the verified tree at merge. Do not run a second suite after merging.

The lease check uses shell capture with a synthetic client on Linux. Other
platforms simulate the shell response and exercise the same file-based guard.
Live desk access through this helper remains Linux-only. The budget and usage
identity regression runs for changes to `lts_research/research/meter.py` or by explicit selection.

## How to choose a regression

1. State the concrete error and its effect on a person, submission or saved result.
   Reproduce it with a small offline example. Check whether an existing assertion
   already catches it. If so, select that test instead of adding another.
2. Select by affected path for recurring incidents. For a one-off risk, append
   `--test test_module.Class.test_method` to the merge command. Use exact names.
   The runner removes duplicates. Check the printed selection against the actual diff.
3. For a new regression, show the faulty behavior first and the corrected result
   on the same input. Prefer one direct assertion at the cheapest reliable boundary.
   Extend a fixture when only the input changes. Keep expected outcomes independent
   of the code under test.
4. Give an exception a permanent place only if it protects a distinct LTS boundary
   across unrelated changes. Document the failure, current gap, measured time and
   what can be combined or retired. Require explicit review of that change.

## Required policy for future additions

The core has a ceiling of eleven distinct checks. Changing that ceiling requires
an explicit policy decision. For a new Python unittest method in a test module,
start its docstring with `LTS risk: ` and name the specific failure. The merge
command compares test IDs with the base using syntax trees without importing the
suite. Include each new method via a matching path rule or an explicit `--test`.
This does not enroll it in future runs. Review the substance of the rationale
and any JavaScript additions in the PR.

Default to no new test for a new feature. Examples, wording, skill counts,
rankings, interface preferences, research quality comparisons and historical
benchmarks do not justify permanent checks by themselves. Keep a manual example
or a separately requested study when that is more useful.

For example, the archive-lock incident justifies a targeted test that records
the next assignment during a slow sync while refusing duplicate archive writes.
It runs when the chat implementation changes. Editing research advice alone
does not need that test.

Before retaining another test, record the failure it would prevent, why an
existing check misses it, its trigger, its runtime and when it can be removed.
Review the slowest checks when the budget comes under pressure. Remove duplicate
work first. Keep existing historical fixtures available for deliberate diagnosis.
No new test joins the default set by discovery.
