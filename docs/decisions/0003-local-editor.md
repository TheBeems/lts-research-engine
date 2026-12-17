# 0003 — A local browser for the shared CLI settings

**Date** — 17 December 2026

**Status** — Accepted for Sprint 10B

## Context

The three templates and personal copies need a visual editor on Windows and Linux. The CLI already validates settings, commits revisions and resolves effective access. Duplicating those rules in a second store would permit drift.

## Decision

Use Python's standard HTTP server on 127.0.0.1 with an ephemeral port by default. Serve an explicit asset list, use same-origin JSON POST, validate Host and Origin and require a random session secret. Keep it in the initial URL fragment and tab session storage. Clear the fragment upon entry. Suppress request logging. No remote scripts, fonts, CORS or browser access to arbitrary filesystem paths. Each request opens the shared SQLite settings store after authorization. Frontend identifiers remain stable across languages and display labels are kept separately. Playwright is a test-only dependency.

## Alternatives and consequences

A hosted service would expose a different privacy boundary. An embedded desktop shell would add a runtime and platform-specific packaging. A local web application requires a modern browser, a trusted local user account and a private link. It has no remote authentication and must never be exposed via a reverse proxy or shared port. Compromise of the user account or browser is outside that boundary.

## Verification and rollback

[Profile tests and measurements](../sprint-10b.md) cover browser round trips, rejected requests and stale revisions. Stop the local process to invalidate the session. Reinstall the previous CLI package to remove the interface. Preserve the settings database and private history.
