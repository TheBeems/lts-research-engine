# Sprint 04 · Offline search and compact results

[Baseline ac7047c](https://github.com/TheBeems/lts-research-engine/commit/ac7047c5fff7be763cdbff2401fcf80428e303eb) · [Candidate fa421ff](https://github.com/TheBeems/lts-research-engine/commit/fa421ff091b7aea4032077f2457933d38ef0c140) · [Measurement report](sprint-04-results.json)

**Offline alpha, 17 December 2026.** The CLI and stdio facade use the same search service. Install Python 3.11+ with SQLite FTS5 and the trigram tokenizer. The core needs no external package, server or account. Try the [sample](../examples/targets.json) in a fresh directory for outputs, from a checkout.

```sh
python -m lts_research snapshot import examples/targets.json --output pinned.json
python -m lts_research catalogue build pinned.json --output search.sqlite
python -m lts_research catalogue search search.sqlite "ℕ"
python -m lts_research catalogue detail search.sqlite catalogue/alpha/r/x
python -m lts_research catalogue search pinned.json "ℕ" --provider snapshot
python -m lts_research catalogue serve search.sqlite
```

Select `--profile`, `--role` and optionally an authorized `--provider`. Fresh defaults use Quick research and researcher. The role's first eligible route is the default. Choose a matching input file. For build, `--pin` checks the input snapshot. For reads it checks the returned catalogue digest. Build again with `performance.incrementalSync` enabled to update changed, reordered and deleted records transactionally. Keep databases separate. Switch to a new session after a refresh. Use trusted engine-created databases. A pin identifies imported content and provides no authentication of a modified SQLite file.

The read-only MCP session exposes `problem_search` and, when supported, `problem_detail`. Requests accept only the query, offset, size and expected detail count, or an exact ID for detail. The session rechecks the run digest. A changed selection requires reconnecting. Session reads use a bounded cache and an optional shared fetch keyed by provider, revision, content pin, profile, role, permissions, scope and request. Cancellation detaches a waiter. Each recipient still pays for its copy.

For optional Hawktalktech use `catalogue serve FILE --profile deep-research --role scout --provider hawktalk --hawk-python PATH` with a trusted Python environment containing lts-mcp 0.1.4 and a prepared Hawktalktech database. The adapter opens an isolated backup and only calls `lts_find_problems`. No updates, refresh, credentials or desk operations. Search uses the provider's own matching and ordering. The first 100 rows can be paged. Details are explicitly unavailable. Reopen for a new backup. No execution settings come from tool arguments.

## Results

Windows 11 ARM64, Python 3.14.3, Snapdragon X X1E80100, 16 GiB. Seed 173. The [runner](../tools/studies/search_bench.py) attaches synthetic evidence to the S01 catalogue. Both sizes matched the literal file-order scan on the first two pages of all 16 queries, including Unicode, short symbols, ties, misses, fields, sources and counts. S03 checks passed. The [tests](../tests/test_search.py) cover stale pins, denied starts, cancellation, privacy boundaries, MCP, refresh parity and preservation of foreign databases. After review, catalogue import rejects missing pages before a partial search can look exhaustive. The previous index remains intact. All 38 Python tests passed. Timings cover the measured candidate before this completeness check.

The first development pilot scanned wide rows and missed at 88.37 ms p95 for 40,000. After splitting text from full records, page selection precedes record reads. The same pilot measured 9.26 ms with unchanged answers. The frozen measurements below include the search service with result caching off, five warmups per query and 20 repeats per query. SQLite uses trigrams for three or more characters and a literal scan for shorter terms. On disposable copies ANALYZE left both query plans unchanged. The in-memory reference scan was faster on this small synthetic text. It excludes service and database overhead.

| Rows | Index bytes | Build ms, one run | Scan p95 ms | Native p50 / p95 ms | p95 target | Cold exact ID p95 ms |
|---|---:|---:|---:|---:|---:|---:|
| 4,000 | 3,862,528 | 178 | 0.51 | 1.91 / 3.53 | <20 | 243.05 |
| 40,000 | 38,318,080 | 1,482 | 5.61 | 7.24 / 10.07 | <75 | 241.45 |

Cold calls used 20 new processes and warm OS caches. On the [S03 fixture](sprint-03.md), exact indexed detail took 230.62 ms p95. S03 cold explanation with full snapshot validation took 699.89 ms. The two operations have different verification scope. Peak runner RSS was 268,627,968 bytes. Physical I/O was unmeasured.

Five simultaneous reads on 40,000 rows used one fetch instead of five. Across 100 groups p95 went from 11.60 to 7.61 ms. Separate allocation probes measured 111,157 versus 45,588 peak Python bytes. The real local Hawktalktech 0.1.4 process matched IDs, source, status, count and continuation on two pages each for prime, graph, bounded, sparse and absent. Startup including backup, negotiation and shutdown took 318.73 / 340.08 ms p50 / p95 over 20 processes. Persistent calls took 3.03 / 4.94 ms over 320 requests including the local empty-query shortcut. Reproduce in the isolated provider environment with `python -B -m tools.studies.search_bench`.

## Response tokens

Counted delivered JSON with cached tiktoken 0.14.0, o200k_base. Recount with `python -B -m tools.studies.trials S04`. Verification checks exact payload hashes. No model calls, retry charges or live research outcomes. MCP transport and tool schemas are outside this response-only comparison.

| Details requested per nonempty page, limited by available rows | 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| Compact plus details | 2,191 | 5,584 | 8,708 | 11,844 | 14,951 | 18,064 |

Full pages used 13,744 tokens. One expansion saved 59.37%, passing 50%. Four lost the advantage. Adaptive mode with `--details 5` used 13,766 tokens, 0.16% over full and below the 5% cap. This threshold is specific to these rows. Use a full projection for heavy reads. Revert through a PR to roll back. Snapshots and the external provider database remain independent.
