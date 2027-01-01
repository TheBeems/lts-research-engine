# Sprint 01 scorecard

[Scope](sprints.md#s01) · [Measured candidate 5397af3](https://github.com/TheBeems/lts-research-engine/commit/5397af3d9359326a5ad41aa80c34e3afd021f072) · [Reference](../tools/studies/reference.json) · [Machine-readable measurements](sprint-01-results.json) · [Reproduction commands](benchmark-protocol.md#offline-runner)

**Decision on 16 December 2026** — Accept the offline reference for S02. All three collection workloads passed the [predeclared rule](benchmark-protocol.md#performance). Five-agent overhead varied enough to warrant recording every comparison. This sprint measures accounting and instrumentation on synthetic inputs. Live study costs and research quality remain unknown.

## Correctness

- Python 3.14.3 passed 12 tests. Node.js 26.14.0 passed 20 policy checks, seven configuration tests and five team tests. The 324 combinations exercise static settings.
- Generated the seed-173 fixtures twice. The 11 SHA-256 entries agreed with the pinned manifest. Its canonical digest is `e5f7380870748b973aaf39033522ed420bf723d67b733874a95365437d6bae83`. Verified reference digest `9feff74bb041378c3229b59a4f87c3a7bcbd6a28a1dbece83204cb882bb7146a`.
- Checked 10,000 distinct synthetic paths, nested siblings with identical statement text, 4,000 metadata rows, 16 full-scan queries and independent ordered-ID and pagination examples.
- Negative controls rejected a wrong target, revision, content hash, conflicting usage, excess reservation and a changed result. Increasing one measured median by 1 ns in a copy made the report command exit 1. Identical usage counted once. Removing one child counter left 2/3 measured, 20 tokens reserved and the total unknown.
- Concurrent reservations respected the slot and token caps. Cancellation released a slot, quarantined late evidence and retained the budget reservation until late usage settled exactly once.

## Collection overhead

Windows 11 build 26200 on Snapdragon X X1E80100, 12 logical CPUs, 16 GiB RAM. Each arm replayed the same in-memory JSONL lines with five warm-up passes and 20 measured fresh ledgers in alternating order. Each trace contains 2,500 calls and 10,000 events. The concurrency levels are interleaved starts in a single writer. There were no live workers or network requests.

Both arms decode records, validate evidence and enforce the budget. The on arm also collects queue time, latency, handoff volume and event counts. Each arm must agree on 27,500 uncached input plus output tokens, complete coverage and zero held tokens. The measured difference excludes setup, file I/O, summary generation and offline tokenization.

| Agents | Run | Off median / p95 (ms) | On median / p95 (ms) | Median overhead | Extra ns/event | Result |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 1 | 161.34 / 196.10 | 165.38 / 195.06 | 2.51% | 404 | Pass |
| 3 | 1 | 159.11 / 184.63 | 161.41 / 189.26 | 1.45% | 231 | Pass |
| 5 | 1 | 162.41 / 197.44 | 172.10 / 198.00 | 5.96% | 969 | Miss |
| 5 | 2 | 161.28 / 175.08 | 162.37 / 193.53 | 0.67% | 108 | Pass |
| 5 | 3 | 160.77 / 205.43 | 166.96 / 183.70 | 3.85% | 619 | Pass |

A timing miss triggers two repeats. Two misses in three would fail. Preserve this workload and repeat it for S02 before attributing a speed difference to a design change.

- Fresh Python processes running the CLI version command with the normal OS disk cache, 20 samples, measured 123.36 ms median and 134.23 ms p95. This excludes fixture generation.
- Peak resident memory of the parent process was 58.85 MiB, including verification and fixture generation. Input sizes were 2,191,119, 2,221,107 and 2,242,119 bytes respectively. Timed replay wrote zero files.
- A separate instrumented pass found request decoding and reservation slowest by median, 22.0–22.6 µs. The largest single event took 7.436 ms. Summaries took 2.94–3.46 ms at the median across runs.

## Token accounting

The [fixed transcript](../tools/studies/fixtures.py) uses separately tokenized text segments. Hand-calculated totals, simulated provider counters and an independent offline tiktoken 0.14.0 pass with `o200k_base` agreed on all three calls. Offline tokenization after five warm-ups took 31.2 µs median and 86.6 µs p95 across 100 passes.

| Call | Uncached input segments | Cached input | Output | Session measure |
|---|---|---:|---:|---:|
| Lead | Schema 3 + tool response 4 | 4 | 4 | 11 |
| Scout, failed | Handoff 4 + schema 3 | 0 | 3 | 10 |
| Scout, retry | Prompt 3 | 4 | 4 | 7 |
| Total | 17 | 8 | 11 | **28** |

The three calls include 36 input and output tokens including cached reads. The reporter adds zero tokens to the agent transcript. It prints a separate local result without modifying the input or calling a model. No paid inference or official verification is part of this test. Tokens per real solution, allowance savings and independently verified closures are unmeasured.

## Reproduction and limits

Run `python -B -m tools.studies.offline_bench bench report --input docs/sprint-01-results.json` to validate the published measurement. Run the [offline commands](benchmark-protocol.md#offline-runner) into new destinations to repeat it. The fixture hashes and accounting answers are deterministic. Timings depend on the machine.

The installed Python package reproduced the reference from outside the checkout. Windows application control blocked the generated console launcher on this host. Use the Python module command here. CI exercises the installed console command on Linux. No Windows policy was changed.

Rollback the runner and CI changes together through a revert PR if exact replay or privacy checks regress. Keep S01 as a separate reference when S02 adds profile and team configuration.
