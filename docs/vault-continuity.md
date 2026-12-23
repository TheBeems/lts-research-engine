# Vault continuity

A connected private Vault has two complementary branches. The default branch stores the reviewed file and provenance. The research-vault branch stores immutable attempts and dated outcome records. An earlier candidate may differ from the latest verified version.

## Read

Use `archive sync` with the approved network connection. Both Git heads and all cached objects are checked before the SQLite transaction commits. Upgrading a cache that predates dossiers requires one sync. Search stays local.

- `archive find "PR 123"`, `archive find "MO 123"` and `archive find "short phrase" --all` search identifiers, note bodies, supplements and skip reasons. The default returns three cards. Read the refs and cache status before reuse.
- `chat screen` includes the dossier on the problem. `chat recall ID` adds historical suggestions. `--full` explicitly includes original work, which can be superseded. A text match is not an approval.
- Open PROBLEMS.md or NOTES.md on research-vault, and DELIVERY.md on main. These are projections. The original receipt and exact current upstream file determine which version to examine.

## Write with explicit private authority

- For a private auto-merge installation use `archive seal UPSTREAM_PATH PROJECT_FILE REVIEW_JSON` after independent review, before public staging. Use the review schema in the submit skill. A new upstream revision requires fresh review even for identical bytes. Repeating the same approved revision is idempotent. Statement receipts from the next route use the assignment kind or observed contribution. Public approval, full preflight and exact attribution remain separate. Without auto-merge use the reviewed stage and gate path and reconcile the approved file before delivery. No command in this guide publishes public work.
- For detailed chat archives the engine records follow-ups on archive close and on later outcome updates. Give each receipt its full upstream PR URL and head. Use `archive reconcile 123 456 --handle PUBLIC_HANDLE` to reread these PRs and official tracker outcomes. No timer or background service runs. A changed public version needs matching private review. If the private file has advanced, an earlier verified event can still support outcome updates for its exact PR, head, path and blob. Preserve the exact head in outcome evidence. Never infer a file verdict or points from a PR state.
- After inspecting contents use `archive supplement RECORD_ID reports/checked.md proofs/check.js`. It accepts named small files only. Archive no personal details. Scripts are stored as evidence and never executed by search. Choose a new filename for a changed attachment.
- `archive catalog` refreshes generated navigation from synchronized evidence. Keep manually maintained material separate. If a request loses its response, inspect the existing PR, head and merge before retrying. Repeat synchronization to recover a stale cache. No duplicate file or public resubmission is required.

## Migration and rollback

Existing round snapshots and contribution history stay intact. Historical imports are ineligible for the dispatch gate. Backfill by matching the upstream path, exact head or merge, independent approval and digest. Preserve failed files as research evidence only. Never change earlier verdicts in place. Use a new dated event. Older clients can read the original records but ignore supplementary events. Keep the previous environment, project backup and SQLite copy together. Roll back by reopening the backup with its own interpreter, without operating both writers at once.
