# Sprint 10D · Offline workflow and team comparison

[Baseline 1beb2a6](https://github.com/TheBeems/lts-research-engine/commit/1beb2a613458eb8dbc3f319cded82da1e7feb958) · [Candidate fa89777](https://github.com/TheBeems/lts-research-engine/commit/fa8977732d4dd7dfe59862dcfd9e008844f312af) · [Windows](sprint-10d-results.json) · [Ubuntu WSL](sprint-10d-ubuntu.json) · [Stability series](sprint-10d-soak.json)

**Decision on 17 December 2026.** Keep Balanced as the general example. Solo sends less material but lacks an in-run reviewer. Advanced has no extra independent work to schedule on this workload. Keep learning in observation mode. No live model or release decision follows from this evaluation.

## What was measured

The hypothesis was that limiting handoffs to the selected source would reduce aggregate payload cost at least 25% against full forwarding without hiding critical evidence. A missed endpoint, wrong source, missing cost category, changed review coverage or wrong answer invalidates the comparison. The [S01 reference](benchmark-protocol.md#offline-runner) uses a plain file, a full scan and complete handoffs. The [extension](../tools/studies/evaluation.py) compares full forwarding with compact search and mandatory expansion for one specified target among five candidates.

- [Thirty new synthetic roots](../tools/studies/holdout.py) cover multiples, squares, residues, divisors and coprimality. Each family has six instances with inclusive bounds. The assigned path rotates. Different roots share no catalogue entries. Seed 10173 and the fixture and message hashes are recorded. These cases are separate from the S09 decision traces. They test retrieval and evidence handling. They do not measure a model's ability to solve open mathematics.
- All three teams receive every task under both treatments in rotated order. Each trial starts a fresh store, Vault, read pool and context. Deep research, Focused, Finite Certified, the finite certificate reading card, time limit of 1,200 simulated seconds and aggregate cap of 30,000 synthetic payload tokens are fixed. The output format and forwarding policy vary within each pair. Role settings and requested model IDs are in the reports. No host model is started. No extra credits, local Lean or external services are used.
- Each trial finds the exact pinned record, identifies a dropped endpoint, records a failed route, reopens and verifies the checkpoint, schedules work and returns an explicit finite certificate. A separate deterministic scorer receives only the original row and answer. It enumerates the domain independently, including exclusions. Every trial must also detect a deleted witness. Additional tests change the path, digest, scope and add an invalid value.
- The [fresh-process test](../tests/test_workflow.py) exercises the CLI from source with SQLite, revalidation after assumption changes, review requirements before static draft disclosure and a scoped synthetic rejection. Evidence from the replay applies only to the fixture file. Independent human or model review remains pending. Official outcomes, live usage, verified reductions per budget and weekly allowance remain unknown.

## Tokens and quality

| Team | Full forwarding | Adaptive | Tokens per checked answer, adaptive | Review handoffs per arm | Peak active slots |
|---|---:|---:|---:|---:|---:|
| Solo | 256,872 | 94,598 | 3,153 | 0 | 1 |
| Balanced | 286,743 | 124,469 | 4,149 | 30 | 3 |
| Advanced | 286,776 | 124,502 | 4,150 | 30 | 3 |

Each of the six arms returned 30/30 exact answers and caught 30/30 deleted witnesses. The 90 pairs use 30 distinct tasks. Every synthetic answer passed a separate exhaustive check. Every in-run independent review remains pending.

**830,391 → 343,569 payload tokens**, a 58.6% reduction against full forwarding. The largest saving comes from dropping unrelated hits from later handoffs. If the reference also filters later handoffs and discarded messages to the selected source, its reconstructed cost falls to 410,703. The remaining improvement is 16.3%, below 25%. This sensitivity calculation substitutes audited message categories. The aggregate target passes only against the specified full-forwarding reference. Adaptive retrieval needs 60 local fetches per team compared with 30 for full forwarding.

The exact canonical UTF-8 messages are counted with `o200k_base`. The cost includes simulated queries, schemas, checkpoint, every expansion and handoff, output, discarded work, review and CI reader when scheduled. Repeated polls yield a single diagnostic. A cancelled gap in five of 30 trials per arm forces a repeat of two questions. Ten of 160 investigation tasks per arm repeat (6.25%). Independent checks are excluded from this duplicate rate. The offline scorer consumes no model tokens. Its time is listed separately. Every generated message is audited. No provider cache discount or hidden reasoning estimate is used.

Review exposed a gap in the offline cap check. Only the tokenizer originally verified individual trials. The [frozen audit](../tools/studies/evaluation_bench.py) now contains every trial cost in task order and reconciles each set of 30 against the category counts. The largest trial used 12,114 tokens with full forwarding and 4,949 with adaptive handoffs. Both commands reject a cap of 12,113 even though every arm average fits. A second audit reproduced the candidate message hash and all 115 category totals. The timing reports retain the original measured revision. The additional validation runs outside the timed operations.

The reports include token categories, per-role input and output, message counts, team and profile revisions, simulated queue delays, review handoffs, first useful result and local fetches. The two operating systems repeat the same payloads. Do not add them together as new tasks.

## Performance

| Platform | Search | Cold p50 / p95 (ms) | Warm p50 / p95 (ms) | Peak MiB |
|---|---|---:|---:|---:|
| Windows | Flat file | 233.1 / 249.5 | 0.372 / 0.894 | 44.7 |
| Windows | SQLite | 234.3 / 261.2 | 0.264 / 0.458 | 44.8 |
| WSL | Flat file | 350.6 / 451.6 | 0.727 / 1.196 | 33.9 |
| WSL | SQLite | 323.1 / 441.1 | 0.123 / 0.188 | 33.9 |

Both platforms passed the 2,000 ms cold and 100 ms warm targets on this ARM64 host. Windows 11 used Python 3.14.3. Ubuntu under WSL used Python 3.12.3 with the checkout on the Windows mount and temporary trial files on Linux. WSL is a second runtime on the same machine. The two environments have different filesystem and interpreter costs. The Windows flat-file reference started slightly faster. The SQLite file was 1,323,008 bytes compared with 404,281 bytes for the flat file. Cached repeated lookups were faster on both platforms. This single query cannot establish a universal indexing advantage.

The first shortlist uses 4,000 deterministic S01 records after import. A fresh interpreter loads the same five IDs, ordering, total, continuation flag and pin in each arm. Twenty launches per arm alternate order with normal filesystem caches. Warm repeats use five warmups and 100 measured searches. The reference scans in memory. SQLite checks the current pin even when cached. Cold times include interpreter and process exit. The local browser editor and large arbitrary JSON uploads are outside this timing.

| Platform | Team | Full p50 / p95 (ms) | Adaptive p50 / p95 (ms) | First useful, adaptive p50 / p95 (ms) | Full / adaptive peak MiB |
|---|---|---:|---:|---:|---:|
| Windows | Solo | 81.9 / 105.0 | 83.8 / 114.6 | 19.6 / 25.8 | 44.2 / 44.7 |
| Windows | Balanced | 87.2 / 103.1 | 89.3 / 115.1 | 22.4 / 28.3 | 44.4 / 44.1 |
| Windows | Advanced | 86.2 / 129.2 | 81.8 / 108.1 | 18.4 / 29.0 | 44.2 / 44.4 |
| WSL | Solo | 168.2 / 229.8 | 187.6 / 224.6 | 27.6 / 40.2 | 33.9 / 33.9 |
| WSL | Balanced | 166.1 / 213.7 | 186.5 / 239.8 | 29.7 / 114.8 | 33.9 / 33.9 |
| WSL | Advanced | 191.2 / 221.5 | 193.2 / 233.2 | 29.4 / 98.7 | 33.9 / 33.9 |

The measured elapsed times do not show a consistent end-to-end speedup. Memory includes the interpreter. Linux reported the same high-water mark in every subprocess, so no Linux memory difference can be inferred. The one-hour simulator ran concurrently with the local measurements. Timings should be replicated on a dedicated host before a release.

Team timings include setup, retrieval, checkpoint, reopened archive, simulation, replay and teardown on 30 distinct tasks. First useful result means the first scoped obstruction identified after exact retrieval. Peak memory is the process high-water mark from a separate run per team and treatment. Elapsed scoring time is reported separately. The simulated schedule in seconds is separate from application latency. Neither predicts model wall time.

## Hosted browser checks

On the first 10D [Windows Edge run](https://github.com/TheBeems/lts-research-engine/actions/runs/50045277152/job/154277578572) the 100-entry selection test measured 48.4 ms p95 for profiles and 50.6 ms for teams. [Ubuntu Chrome](https://github.com/TheBeems/lts-research-engine/actions/runs/50045277152/job/154277577819) measured 32.0 and 48.4 ms. Both passed the 200 ms target and reproduced the same audit digest in the installed wheels. These are separate hosted runs on the initial PR revision. Subsequent CI runs print their own timings.

A later Windows CI run showed “Unsaved edits” after Save as. The log did not identify the failing request. A controlled browser test reproduced the symptom by allowing the save to commit and failing the following list refresh. Both editors now display the committed revision directly. The regression test intercepts the follow-up refresh, checks the save response and confirms the same ID in the browser and CLI. This covers the reproduced failure without attributing the original timeout to an unobserved cause.

The follow-up test also updates a selected personal team in place. Its access preview checks the current profile digest, so a change to the team alone cannot incorrectly invalidate the profile. A real grant change still requires reopening the editor. Applying run settings continues to require the complete preview digest.

## One-hour engine session

The [stability test](../tools/studies/soak.py) ran on Windows for 3600.04 seconds, finishing 3,581 cycles and 17,905 requests with 3,581 underlying fetches. It rotated all three templates, changed the query across 256 rows and cancelled a gap every seventh cycle. The cache reached 64 of 64 entries. Peak process memory was 40.74 MiB. The engine finished with zero errors, pending fetches or orphan worker threads.

This is a sustained test of the search pool and scheduler. It started during 10A on the unchanged simulation and read paths. The source of the test matches the file committed in [10A](https://github.com/TheBeems/lts-research-engine/blob/fdbb849ae4e95ed1818999893c3ce955ddbe228f/tools/studies/soak.py). It does not exercise a running browser or live external agents.

## Reproduce or roll back

```sh
python -B -m unittest discover -s tests
python -B -m tools.studies.offline_bench bench verify --suite S10 --offline
python -B -m tools.studies.offline_bench bench compare --suite S10 --offline --output trial.json
python -B -m tools.studies.offline_bench bench report --suite S10 --input trial.json
python -B -m tools.studies.soak
```

Choose an unused path and add `--revision FULL_GIT_SHA` to identify a specific clean candidate. Re-audit with `python -B -m tools.studies.trials S10` in an isolated environment with tiktoken and an already cached encoding. Inspect changed messages before updating frozen counts. The standard runner verifies their hash without downloading an encoder. The one-hour stability run is deliberately separate from CI. See [installation and recovery](sprint-10a.md), [profile checks](sprint-10b.md) and [team checks](sprint-10c.md). Revert the evaluation PR to remove this suite. There is no migration or change to a user's settings.
