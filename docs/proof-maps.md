# Root-first proof maps

Sprint 11U and 11AA · Optional local bookkeeping. Use the verified project
interpreter with `-I -B -m lts_research --project PROJECT proof-map ACTION NAME`.
All writes read one UTF-8 JSON object from stdin (up to 1 MiB).
Choose a lowercase local name. No provider, agent, trial or lease starts.

1. `create grid` with `{"target":"grid","revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","statement":"Every cell has a label"}`.
2. `node grid --at 1` with `{"id":"edge","author":"alice","claim":"Boundary cells have labels","assumptions":"finite grid","status":"open"}`.
3. `show grid`, `show grid --at 1` and `history grid` read snapshots.
   Each write after creation requires the current version. A stale update fails.
   A node replaces the same ID. Use open, working, partial, blocked, candidate,
   refuted or superseded. Include a reason beyond open or working.
4. `revise` accepts the create fields for the same target. It starts an empty
   graph while retaining earlier versions for separate inspection.

Keep the private SQLite file in vault/proof-maps.sqlite. Snapshots and their
index commit together under a write lock. This trades disk space for exact
replay. Keep secrets out of records. No remote sync or official proof verdict
is implied. Roll back by retaining the database and stopping use of this CLI.
