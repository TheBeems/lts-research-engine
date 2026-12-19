# 0012 — Optional token ceilings for periodic Codex research

**Date** — 2026-12-19

**Status** — Proposed

**Related** — Sprint 11, [delivery modes](0011-delivery.md)

## Context

The original controller divided a numeric ceiling among research, review and closeout. A token count alone cannot predict the remaining weekly allowance. A separate periodic controller now reads that allowance between turns. The readiness display also conflated a saved publication choice with the live checks on a particular file.

## Decision

For confirmed periodic rounds, a null cap means no aggregate token ceiling. Keep the deadline, weekly floor, finite specialist reservations, time for review and closeout, usage observations and paid-credit checks. A campaign still requires a round count and total time. Respect the lowest explicit cap. Hard host controls still require a numeric ceiling.

Show saved Autonomous approval separately from per-file authorization. The lead submits eligible proofs and counterexamples without another user prompt. Retain the same approval binding and all delivery checks. A new statement requires its own selection, source comparison, review and delivery contract.

The public protocol embeds three live catalogue counts. Three captures on 18–19 December differed only in those numbers. Replace only those decimal fields in the exact introductory paragraph before hashing. Keep the upstream source commit, all instructions and the entire Wiki guide pinned. A missing or malformed paragraph fails closed.

## Alternatives

A large implicit ceiling would still impose an arbitrary stop. Disabling metering would lose evidence of spending and independent review. Automatically enabling publication on installation could publish private work.

## Consequences

An in-flight turn can cross the reserve. Missing counters or account evidence still stop work. Uncapped campaign capacity is null. Completed rounds retain their measured costs. Previous ceilings remain unchanged.

## Verification and rollback

Exercise capped and uncapped sessions, reserve stops, missing usage, stale approval and automatic delivery with synthetic providers. Restore a numeric ceiling with `configure --tokens N` and confirm the preferred mode again. Close or reconcile active sessions before changing installations.
