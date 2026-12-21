# Live-first shortlist
For a Quick Wins intake, keep a small private work list instead of relying on the size or freshness of the local MCP catalogue. A work-list entry is a **candidate**, not an assignment, a lease or evidence that a task is still open.

```sh
lts-research --project . queue refresh
lts-research --project . queue list
lts-research --project . queue next
lts-research --project . prepare --from-queue
```

- **Discover:** `refresh` reads one bounded page of up to 40 public LTS entries. The default is the `known` listing; use `--kind open --offset 40` to browse another live slice. This is a shortlist, never a complete scan or a global difficulty ranking. It keeps at most 12 IDs, prioritizing explicitly added IDs, then reported difficulty. It stores only ID, difficulty, source, listing revision and observation time. No proof, private notes or credentials are sent or added to the queue.
- **Known target:** `queue add PUBLIC_ID` makes one exact public status read and queues an available ID without a Wiki lookup. `queue drop PUBLIC_ID` removes a handled or unwanted entry locally. `list` never calls LTS.
- **Recheck:** `next` checks candidates in order and stops at the first one LTS says is open and unclaimed. Resolved, held or active entries are skipped; missing status, a wrong ID, a timeout or HTTP 429 stops the check rather than trusting saved data. It never claims, launches, runs Lean or publishes. `prepare --from-queue` does the recheck itself; do not run `next` first unless you only want a preview.
- **Before starting:** the existing preparation still verifies the exact pinned declaration, dependencies, desk and nested or batch PR overlap, then checks live problem status again during that capture. An unavailable dependency does not become valid just because the live listing shows a problem. If the exact preparation blocks, inspect the reason; drop a confirmed duplicate before preparing the next entry. Follow the authorized role and scope, the existing safety screen and normal trial/session admission. Starting from a shortlist is opt-in; existing automatic selection is unchanged.
- **Before submitting:** use the existing delivery gate and exact novelty recheck. A shortlist does not bypass the GitHub, desk, independent review, visibility or official Lean requirements.

The queue is project-local. Rolling back means not using the new commands; existing snapshots, sessions and private Vault records are unchanged.

For repeated preparation in the same workspace, see the [public source cache and GitHub cooldown](source-cache.md).
