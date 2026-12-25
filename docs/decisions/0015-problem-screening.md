# 0015 — Screen the exact problem before research and publication

**Date** — 2026-12-19

**Status** — Accepted. [Timed research](0016-timed-research.md) updates the refresh, retry and delivery rules below.

**Related** — Sprint 11L, [automatic choice](0014-automatic-choice.md)

## Current screening behavior

The engine checks the exact contribution path before work and again before delivery. A changed Wiki build time alone does not invalidate a capture. When a revision advances, the engine checks the problem family, dependencies and shared inputs. A comparison at the 300-file limit requires both complete trees. In continuous discovery, five candidates form one shortlist. The engine can refill it within the remaining budget.

A closed PR on the same path requires attribution review. The lead and independent reviewer receive the earlier file, author and discussion. Incomplete or changed history holds publication of that file. During a Wiki rebuild, the engine can continue private work where the pinned source and desk provide sufficient evidence. See [ADR 0016](0016-timed-research.md) for the current limits and recovery steps.

## Context

The first capture enumerated every upstream pull request, including historical batches. Paging at 25 PRs per request can exhaust a GitHub allowance or the five-minute evidence window before screening a single candidate.

## Decision

The built-in collector searches the upstream repository for the full node ID in titles, bodies and comments across all PR states. Each proof and first statement has its own search. Read the complete changed files of every hit, including previous paths for renames. Bind file lists to repository, number, base SHA, head SHA and file count. Check the comparison identities again before saving. Repeat discovery before claiming and again before opening a PR. Never reuse a search miss.

The problem-v1 scope describes a completed search, with historical batch coverage limited to indexed mentions. It makes no assertion of exhaustive history. Incomplete, unstable, oversized or foreign results fail closed. A file match on an open PR to main blocks duplication. Other matching history needs review. Main, desk, Wiki, independent review, private history and delivery gates still apply. Explicit full inventory reads and existing full evidence packets remain supported.

Quick Wins orders every eligible catalogue root before any atlas leaf. When that tier fills all screening slots after exclusions, omit lower-ranked pages and report the catalogue pool only. Read the catalogue via its pinned blob. A lagging Wiki requires a complete forward comparison of fewer than 300 added or modified proofs, statements or reductions in the pinned tree. Reject candidates affected by changes to their problem, sibling obligations or cited lemma files. Reject shared changes, removals and renames globally. Changes during capture still invalidate the packet.

Within the Quick Wins catalogue tier, prefer problems without a reduction tree before comparing declaration lengths. This limits the number of sibling files needed to validate a candidate. For mixed Quick Wins, break ties between equally difficult first statements by hashing the pinned revision and public ID. This avoids repeatedly spending the same two slots on short titles with desk conflicts. Fixed assignments, difficulty ordering and the five-candidate limit are unchanged.

Wiki problem and frontier GETs may return a temporary 404 during discovery. Retry 404, 408, 500, 502, 503, 504 and timeouts after 4, 8 and 16 seconds, subject to the shared request interval and the original capture deadline. A Retry-After header defers the request to a later capture. Log the endpoint without query strings or headers. Never replay writes, retry invalid evidence or treat an unavailable dossier as empty. A persistent error rejects that candidate. A revision change still invalidates the capture.

Pinned Lean registry declarations are extracted only from the exact registered namespace. A file may contain earlier, separately named and balanced helper namespaces with ordinary theorem/lemma declarations. Root/inter-block declarations, nested or unnamed scope endings, reserved declaration identifiers in helper blocks, aliases, syntax-changing commands, and unsupported attributes fail closed. Comment removal preserves lexical separators and line positions; the intentionally restricted lexical subset is not a general Lean parser. Wiki declaration identity, desk statement and skeleton agreement, and all existing exact-source and duplicate checks remain required by their selected route. This lexical extraction is not Lean verification.

## Alternatives

An exhaustive scan can find opaque batches but needs a separate indexing service at current scale. A title-only search is cheaper and misses references included only in batch descriptions or verdict comments.

## Consequences

GitHub indexing can be delayed. Batches without an indexed mention can be missed. No result establishes novelty. Search results over 300 hits, truncated comparisons, missing file pages and stale heads require fresh evidence. Network grants and submission authority are unchanged. The local public SQLite cache gains an independent comparisons table. No history or credentials enter search queries.

## Verification and rollback

Exercise mixed discovery, path collisions, incomplete pages, changed heads, cold and warm reads, Wiki drift and the final preflight with synthetic evidence. Revert the change and restore the matching project and environment after closing active sessions. The legacy cache reader ignores the extra table.


For an explicitly selected low-traffic connector source route and its exact public anchor retention, see [connector source cache](../connector-source-cache.md).
