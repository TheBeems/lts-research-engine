# 0021 — Local observation and opt-in task and skill trials

**Date** — 2026-12-22

**Status** — Accepted

**Related** — Sprint 11R. Supersedes the automatic ranking in [0020](0020-agent-discovery.md).

## Context

A method score could change selection even in Observe. It said little about repeated work, weak handoffs or recurring review failures. We want a short private account of visible agent work, with a separate decision to test changes.

## Decision

Use the existing periodic, unassigned Quick Wins and One Proof Away exploration boundary. Skip occupied targets, invalid choices and attempts that never close. Exact assignments, manual work and other strategies stay outside this observer.

Off bypasses observation. Observe and Evolve write local measurements in `vault/observer.sqlite` and append a daily Markdown summary after close. A line shows the key and desk difficulty, roles in first appearance order with summed turn time and gross tokens, task and guide fingerprints, elapsed time, outcome, diagnostic tags, trial arm and a session reference. The full hashes and order of individual turns remain in SQLite. The diary omits prompts, responses and proof text. Ordinary private reports and authorized archive records retain their own policies. Observer failures produce warnings and leave the research result intact.

On request, group repeated diagnostics by problem family, listing type, difficulty band, missing sources, strategy, mode, team, role order, available capacity, time band, token budget, effective permissions and instruction versions. Use at least three usable distinct roots per signal. Exclude repeated roots across the observer history, incomplete delegation, unknown costs, overruns, unavailable detail and unverified drafts from trials. These heuristics can miss issues or misclassify text. Inspect the referenced attempts before drawing conclusions.

Only Evolve can enroll a proposal. Use a fixed set of engine instructions derived from signals such as repeated reductions, type mismatches and recurring successful methods. Rebuild each instruction from code before applying it. A new skill is a Markdown draft in the proposal, tested in memory only with a selected lead guide. Never load diary text as instructions or rewrite installed files. Keep the reviewer, roster, settings, source checks, publication, permissions and budgets unchanged.

## Alternatives

Passive ranking costs little but confounds observation with intervention. A separately prompted critic would add model usage and expose more private content. Fixed hypotheses are less flexible, inspectable and reproducible.

## Consequences

Test a single change per group on future roots in control, candidate, candidate, control order twice. Compare four usable attempts per arm. Promote only with at least two independent approvals, no decrease in approval count, approvals per hour or approvals per million gross tokens, and either more approvals or a 10% rate gain. Check the last four active attempts after promotion. Retire on fewer approvals than control, zero approvals or a rate below 80% of the candidate rate. Small groups can remain inconclusive indefinitely. This is a local heuristic subject to selection bias. It establishes neither scientific correctness nor credit or statistical significance.

## Verification and rollback

Run `tests.test_observer` and `tests.test_exploration` for synthetic trials, passive and disabled paths, failure isolation and reviewer separation. Legacy Advise profiles resolve to Observe. Switching away from Evolve suspends all variants. Retire a version permanently in its scope with `observer rollback --version ID`. To revert the software, restore the matched project backup and interpreter. Older versions cannot read Evolve settings.
