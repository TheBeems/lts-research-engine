# 0036 — One local decision for a research assignment

**Date** — 2026-12-31

**Status** — Accepted for the refactor branch

**Related** — RF01–RF10, [official desk](0031-official-desk.md) and [method selection](0032-method-strategist.md)

## Context

Switching hosts can hide work still in progress. A missing response can cause a second
dispatch. Historical trials and earlier project formats also affected ordinary rounds.

## Decision

The conversation leads. Use `config.project_settings` for effective preferences and
`onboarding.handoff` for the next local action. Both the managed host and the event
stream use the same session ledger. External ownership stays unknown until verified by
the original client. A campaign has an explicit end time and each round has its own cap.

Use `delivery_cli.authorize_version` for the final local review of exact bytes and
scope. Each transport must also enforce its live prerequisites and persist its intent.
Keep official findings separate for each submitted version. A confirmed private merge
survives an indexing failure.

## Alternatives

Separate host policies required reconciling conflicting actions on resume. Keeping the
old installer and experiments in the package would require every project to load code
used only for transitions or comparisons. A release tool can work on closed copies.

## Consequences

A project can be opened directly in either host. An offline status may require
reconciliation. Project-bound consent must be renewed after conversion. Keep original
records and unrecognized files in the old copy. The release tool reports exclusions.

## Verification and rollback

Use the [bounded checks](../test-selection.md) and rehearse recovery with synthetic
projects. Preserve new data separately if rolling back. Reconcile every unresolved
external action before changing writers. Follow the [migration procedure](../../INSTALL.md#move-a-private-project-to-the-new-layout).
