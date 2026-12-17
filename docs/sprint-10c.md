# Sprint 10C · Local research workspace

Run `python -m lts_research ui` and open the private URL printed in your terminal. See [local access and profiles](sprint-10b.md). The default workspace has five synthetic paths, no attached Vault and no live connection. Ctrl+C ends the session.

## Choose a team and simulate a run

1. **Teams** opens the selected roster. Start from Solo, Balanced or Advanced, or choose New team for just the lead. Enable individual specialists. The model selector limits reasoning levels. If a level becomes invalid, select a new level explicitly. Effective team shows the intersection with the current profile, available models and concurrency. The limit includes the lead. A roster entry grants no tools.
2. **Save as** creates a personal team. Saving and selecting are separate. **Research** lets you combine any profile and team with a mode and strategy. Select Apply settings to persist those four choices for the CLI and future sessions. A changed revision invalidates an older preview. Check with `python -m lts_research run preview`.
3. **Dashboard** shows the first ranked candidate, known ancestry, shortlist and attached history. In Research filter by path, declaration or statement. Check the exact source, revision, dependencies and sibling count. Strategies that require unavailable evidence show the missing input.
4. Set one token and time budget for the entire plan, including review and closeout. **Simulate plan** shows the schedule and illustrative costs. The host preview cannot confirm account availability. Try `ui --limit 1` or `ui --unavailable-model gpt-6-luna` to test constraints. In-run review stays pending until there is actual independent evidence. The UI starts no model, Lean service, extension or submission.

## Resume your own work

Attach only trusted local files. The browser cannot supply paths. A sample workflow from the checkout, using unused paths and an explicit profile, is shown below.

```sh
python -m lts_research snapshot sample --output pinned.json --profile deep-research
python -m lts_research vault init private-history --profile deep-research
python -m lts_research vault record private-history pinned.json catalogue/alpha examples/attempt.json examples/targets.json --assumptions "positive n" --profile deep-research --team balanced
python -m lts_research vault rebuild private-history --profile deep-research
python -m lts_research ui --snapshot pinned.json --vault private-history --evidence examples/verdict.json
```

Choose Deep research and Balanced in Research and apply. **Vault** shows the latest attempts in pages of 20 or the top 100 indexed hits. Open a record, inspect its failure, surviving facts and first unresolved dependency. Enter current assumptions independently. For the sample use `positive n`. A match checks the entire pin and stored artifact. A mismatch requires revalidation. Resume only displays the checkpoint. Rebuild stale search indexes with the CLI.

**Insights** groups the most recent 1,000 records by role, reported evidence level and method frequency. As in the usage ledger, input includes cached tokens. Known worker cost subtracts cached input and adds output. Records with missing counters stay outside this subtotal. The attached verdict is an independent replay file with its own scope. Rejection, root closure, independent review, merge, attribution and points are separate. No history or evidence edits are available here. Keep all personal inputs and links private.

## Checks and limitations

Run [the browser test](../tools/browser_check.py) as described in [10B](sprint-10b.md). It exercises personal settings across restarts, changing mode and strategy separately, incompatible reasoning, host constraints, unknown usage, search, a matched and changed checkpoint and an unchanged history database. The test uses synthetic local data. Browser interaction adds no model messages or tool schemas. Live costs and scientific yield remain unknown.

On Windows ARM64 and Edge 159, with five warmups and 100 measured selections per kind, profile median and p95 were 57.5 and 62.4 ms. Team median and p95 were 59.6 and 75.9 ms. Both passed 200 ms. Each population contained 100 private test copies plus templates and the personal example. The previous profile-only build measured 63.8 ms p95. Team p95 varied from 80.9 to 136.6 ms before removing a redundant full listing per preview. The final preview also checks the active profile digest. These samples do not isolate the effect of this change.

The interface revalidates attached snapshots on demand. Large JSON snapshots may load slowly. Use the indexed catalogue for bulk queries. To roll back, stop the server and use the CLI against the same settings. No schema migration is required.
