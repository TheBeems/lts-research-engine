# Offline target resolution

Use the [synthetic example](../examples/targets.json) from a checkout. Choose an unused output path outside the repository for real snapshots. For a repeatable demonstration, use a fresh working directory for settings via the global `--config-dir DIRECTORY` option before the command group.

```sh
python -m lts_research snapshot import examples/targets.json --output pinned.json --profile deep-research
python -m lts_research target explain pinned.json catalogue/alpha/r/x --profile deep-research
python -m lts_research target open pinned.json catalogue/alpha/r/x --raw --profile deep-research
python -m lts_research target rank pinned.json --profile deep-research --strategy quick-wins
python -m lts_research target plan pinned.json catalogue/alpha/r/x --profile deep-research --team balanced --mode focused --tokens 6000 --seconds 900
```

The example imports five paths. Four are eligible for offline study. The catalogue root has no statement file. Leaves `x` and `y` print identical declarations but only `y` carries a recorded proof. Explaining `x` returns the complete parent chain, one sibling and no root closure. Opening with `--raw` emits the exact UTF-8 declaration bytes including line endings. Opening without it includes the source, definitions and evidence. Treat imported text as data and never execute it.

## Snapshot contract

Import consumes the normalized v1 JSON format in the example. Live downloads and translations from external APIs are outside S03. Select a module profile allowing the snapshot provider on a `problem.search` route. These commands explicitly request a local snapshot, including when it is a fallback. No other provider starts. CLI overrides use the saved selection as a base without updating it.

- A document contains `v`, `revision`, `pageCount` and `pages`. Each page has a unique one-based number and a list of rows. A missing page invalidates conclusions across the snapshot. Malformed structures, duplicate keys and duplicate paths fail import. Valid structures with evidence gaps remain inspectable.
- Each row carries the complete path, revision, source, declaration name, exact statement, definitions, origin, status, evidence reference, explicit child paths and ranking signals. Use `catalogue/ENTRY` with that entry and a module, or `extra/ID` with a source path and SHA-256 of the UTF-8 statement. A nested row adds one path component and links its immediate parent by ID and content pin. The parent must list that child. No source path is opened as a local filename.
- Produce each row's `pin` with [row_pin](../lts_research/lts/targets.py) after fixing the child IDs, from roots down. Hash the entire row except the pin as compact, key-sorted UTF-8 JSON with Unicode preserved. The importer hashes the complete snapshot and refuses to overwrite a file. Pass its digest via `--pin SHA256` on subsequent target commands to require that exact copy. The envelope checksum alone detects accidental changes. Authenticity requires a separately trusted digest and source.
- Missing evidence, a changed definition, an unlinked ancestor or a mixed revision sets affected progress and closure to null. The importer reports invalid and eligible counts separately. A parent update with stable topology refreshes the indexed record. Descendants recheck the chain against the new pin. Rebuild the graph after a topology change.
- Eligibility means an open or reduced path can be investigated offline. A proved or refuted ancestor blocks work below it. A Wiki assignment or unknown origin on the chain blocks selection. Recorded progress and closure are snapshot observations only. Closure requires a valid explicit root verdict. No leaf count establishes it. A pinned record cannot authorize submission or replace current upstream checks.

## Rank or assign

`target rank FILE` returns the first five eligible paths by default and the total before truncation. Use `--limit N` to change the preview size. The strategy accepts the [nine saved names](modules.md). Signals are supplied discovery annotations. They carry no verification authority.

| Strategy | Preferred signal or filter |
|---|---|
| Quick Wins | `short` |
| One Proof Away | `last` |
| Counterexample | `witness` |
| Finite Certified | `bounded` |
| Lemma Transfer | `transfer` |
| High Impact | `impact` |
| Reuse Close | `reuse` |
| Own Tree Close | Only exact owner paths, then prefer `last` |
| Balanced | Ordered round preferences, then ownership |

Ties break by exact path. Pass `--context FILE` with the snapshot digest in `snapshot`, a list of exact owner paths in `owner` and ordered signal names in `priority` for Balanced. Own Tree Close only needs the digest and owner list. Keep this private file outside Git. Missing inputs return an explanation. Changing effort leaves ordering untouched. Use `--assigned ID` to bypass discovery and inspect a single path even if blocked. A blocked assignment cannot be planned.

## Plan a branch

`target plan FILE ID --tokens N --seconds N` previews a directed graph of questions and deterministic execution waves. Local checks cover pins, ancestors, siblings and child branches without specialist prompts. Prior work and reduction can run together. An early feasibility check precedes bounded search. Missing worker roles fall back to the lead for reasoning. No role acquires an extra grant. Solo keeps independent review pending.

Quick caps time at 15 minutes. Focused and Persistent cap it at 60 minutes and differ in stop conditions. Use `--blocker TEXT` for a concrete strategic question or `--opening` for a Persistent high-impact opening when the roster explicitly permits it. The planner reserves 20% for review and 10% for closeout, rounded down separately in tokens and seconds. Pairs in the output use that order. Synthetic task estimates charge full durations even in parallel. Cycles, duplicates, unknown prerequisites and overcommitment are errors. These are dry runs. No scheduler, Lean process, model call, claim or proof submission runs.
