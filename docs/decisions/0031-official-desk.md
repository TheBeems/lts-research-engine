# 0031 — Official allocation and advisory MCP

**Date** — 2026-12-26

**Status** — Accepted

**Related** — Native chat and desk work, 11U–11Y. Updates [model verification](0026-agent-models.md)
and [MCP integration](0027-mcp-core.md).

## Context

The official automatic routes supply a problem ID when taking a lease. A mandatory pre-claim
lookup needs an ID earlier. Activity counts can also include the current owner.

## Decision

Use the official client after checking owner scope, budget, unresolved work and the current
protocol. Check the returned ID and exact paths before proof work. Confirm an existing lease
through the official client. A count alone establishes neither a rival nor ownership.
Resolve pending, solved and competing work against official evidence. Reconcile the affected
target and continue within the allowed route. Without independent review keep delivery private.

Only the managed stdio process adapts upstream allocation guidance at initialization and prompt
retrieval. It retains upstream handlers, raw tool evidence, verifier and untrusted-data rules.
Use the available capabilities. A missing optional service or unsupported instruction layout
leaves official reads available within existing grants. No automatic tool installation or claims.

`chat status` reports project approval separately from per-candidate checks. It no longer
emits the constant publicAuthorized field. No status check grants permission.
`chat screen --live` sends only the generated query for a public ID through the project's
authorized GitHub reader. It repeats that query at most twice on head movement, with newly
bound aliases. Default and stdin modes stay offline. Incomplete responses remain unknown.

Runtime TOML checks accept equivalent formatting. Changed worker definitions isolate the role.
The lead's actual model and effort define the comparison group, including verified overrides.
Worker mismatches remain distinct. Only observed counters contribute to usage. The new scope
starts separate trials. Historical reports remain readable.

## Alternatives

A project guide alone leaves the contradictory server instructions in context. A package fork
would duplicate the tool implementation and require separate updates.

## Verification and rollback

Exercise initialization, prompts, unchanged tool data, a moving main, incomplete evidence,
model overrides and worker isolation offline. Upgrade recognized stock registrations side by
side. Preserve custom edits and the old environment. Verify the new interpreter and settings
before activation. Reconcile newer private work before restoring the prior project and interpreter.
Revisit the adapter when upstream supports automatic allocation directly.
