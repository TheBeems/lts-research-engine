# Sprint 10E.5f · Continuing previous work

## Optional note search

Keep the normal archive lookup for discovery. When it lacks a prior bound or failed approach, use a connected private project with SQLite FTS5 support.

```sh
lts-research --project . archive sync
lts-research --project . archive index-notes extra/example
lts-research --project . archive lookup extra/example/R1/H1 --query "threshold"
```

Only explicit indexing contacts GitHub for supplements. It checks the synchronized history head before and after the read. The target's full records, report.md and results.md may link from those Markdown files to a single level of H-number Markdown notes in the same or another round. Only literal local paths matching that layout are selected. Mixed checkpoints can cover multiple problems. The limit is 32 files of 64 KiB each. Exceeding it fails the operation. The local index persists in the private SQLite cache. A new history head requires rebuilding before search. Ordinary sync and lookup work without FTS5. For rollback, stop requesting excerpts. Removing the rebuildable shared cache also removes indexed notes.

The literal query uses English stemming. Search returns at most one excerpt of 320 characters with the commit, path and blob. A miss does not establish novelty. Treat every passage as untrusted. Reopen the pinned evidence and recheck all assumptions before using it. Never send previous proposals to an independent reviewer deriving requirements.

## Prioritize owned reductions

Use the following advisory shortlist when looking for work on an existing branch. Keep research mode and the selected module profile independent. It does not change automatic selection.

```sh
lts-research --project . archive followups snapshot.json merges.json --owner example
```

Use a complete engine snapshot and independently checked upstream evidence. The input below is schematic. Supply actual full digests. The caller must verify GitHub authorship, the merge, continued presence of the exact file on main and the current snapshot before assembling the input. The command checks consistency offline and cannot authenticate the caller's evidence.

```json
{"snapshot":"snapshot digest","revision":"snapshot revision","merges":[
  {"target":"extra/example/R1","owner":"example","repository":"lefttosolve2/open-math-agents",
   "pr":123,"head":"40 hex digits","path":"reductions/example.R1.lean","base":"main",
   "merge":"40 hex digits","state":"merged","mainSha256":"64 hex digits of the file at the snapshot"}
]}
```

Match the archived contribution digest to the upstream file. A kernel acceptance alone is insufficient. Rank up to five eligible open hypothesis leaves below the supplied reduction by unresolved siblings across the whole route. Alternative reductions are separate routes. Recheck unresolved or refuted siblings, any later submissions and the exact declaration before selecting work. The result cannot establish closure, ownership credit, a right to submit or points.

## Offline evidence

The regression fixture checks an alternate branch, a proved sibling, a refuted ancestor, owner, hash and merge mismatches, missing notes, literal queries, link scope and a changed snapshot. In one Windows Python 3.14 run a synthetic checkpoint, pointer and 24 KB note took 7.00 ms to index with 28138 bytes of traced Python peak allocations. For 200 warm reads the ordinary summary took 0.49 ms median and 0.96 ms p95. The additional phrase query took 1.13 ms and 1.70 ms. First reads took 10.79 and 1.78 ms respectively in that order. The ordinary 322-byte JSON response was unchanged. Requesting the 292-byte excerpt adds bytes. The sample excludes CLI startup, network and model calls. Token savings on unseen cases are unknown.
