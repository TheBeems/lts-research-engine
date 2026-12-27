# 0033 — Optional public mathematics literature discovery

**Date** — 2026-12-27

**Status** — Proposed

**Related** — [method selection](0032-method-strategist.md),
[operator guide](../strategy-guide.md#optional-public-math-literature).

## Decision

Keep one optional project-local, revision-pinned catalogue of publicly
available OpenAI Math metadata. Use only fixed repository reads and validate
each exact file's Git blob ID. Explicit refresh is the sole network boundary
and requires the existing lead verification.read permission. No query,
credentials, Vault evidence, manuscript downloads, or model calls are sent.
Use local lexical retrieval and compact references with declared formalization
scope and withdrawal flags. Preserve previously pinned revisions and the last
successful snapshot on partial refresh. No automatic dependency import or
benchmark, method-ranking, proof or submission authority changes.

## Verification

Synthetic tests cover exact bytes, partial refresh, withdrawn and historical
results, permission/cooldown and local query isolation. An opt-in smoke read
of the current public catalogue verifies format compatibility, not scientific
claims or the efficacy of the selected research method. The maintainer must
review actual source theorems and independently check their transfer.
