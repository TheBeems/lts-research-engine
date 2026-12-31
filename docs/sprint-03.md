# Sprint 03 · Exact targets and proof dependencies

**Decision on 17 December 2026.** Ship the local resolver and planning preview. [Baseline 5d85d8c](https://github.com/TheBeems/lts-research-engine/commit/5d85d8c6814a319ea7bcdaadda66d39ccbc40e49) had no offline path resolver. [Candidate d124ff5](https://github.com/TheBeems/lts-research-engine/commit/d124ff5c717cc57b7d20019e7ff634b63efc83db) establishes the first target timing reference. The implementing agent checked the literal answer key and test results. GitHub checks and review are recorded on the PR. No live LTS evidence or independent mathematical verification was obtained.

[CLI demo and format](targets.md) · [Raw measurements](sprint-03-results.json) · [Regression tests](../tests/test_targets.py) · [Fixture generator](../lts_research/evaluation/target_fixture.py)

## Correctness

The prediction was that indexing complete paths would retain catalogue roots without files and distinguish identical declarations without inventing closures. The cheapest falsifier was the five-row example. Any wrong path, blocker, dependency, permission or closure stops acceptance. The [frozen S01 generator](../tools/studies/fixtures.py) supplies expected IDs, ancestors, siblings and statuses for the full check. Seed 173 and all input and answer digests are recorded in the report. Coverage matched path by path.

| Recorded state | Expected | Actual | Eligible |
|---|---:|---:|---:|
| Open roots, half catalogue and half extra | 2,500 | 2,500 | 2,500 |
| Reduced intermediate paths | 2,500 | 2,500 | 2,500 |
| Proved leaves | 2,500 | 2,500 | 0 |
| Missing evidence | 2,500 | 2,500 | 0 |
| **Total** | **10,000** | **10,000** | **5,000** |

**Zero lost eligible paths and zero invented closures.** The literal example checks sibling identities, identical text and byte-exact UTF-8 output with CRLF and hypotheses. Separate controls cover a proven ancestor, refuted root, held Wiki origins, missing parent, changed content, mismatched source, mixed revisions and missing pages. Updating `catalogue/0/R1` invalidated its two descendants. Replacing just those three results matched a full rebuild across all 10,000 paths.

All nine labelled strategies retained their order across Quick, Focused and Persistent. Tests cover assignment precedence, unavailable inputs and permissions, state preservation, Solo and parallel planning, early feasibility, strategist restrictions, cycles, duplicate questions and review reserves. The test corpus is synthetic. A signal such as `last` has no independent evidentiary value.

## Performance

Windows 11 ARM64, Snapdragon X X1E80100, 12 logical CPUs, 16 GiB, Python 3.14.3. Nearest-rank p95. Warm lookup had five warmups. Batches used the same in-memory index and fixed inputs. The planner used Advanced with four specialist roles, 250 ready tasks at peak, 250 waves and a 100,000-token, 3,600-second synthetic budget. No model or local Lean execution.

| Operation | n | Median ms | p95 ms | Gate ms | Result |
|---|---:|---:|---:|---:|---|
| Resolve 10,000 paths | 20 | 65.59 | 75.18 | <1,000 | Pass |
| Warm exact lookup | 100 | 0.0064 | 0.0072 | <5 | Pass |
| Plan 1,000 questions | 20 | 12.48 | 22.29 | <100 | Pass |
| New CLI process and full snapshot validation | 20 | 629.82 | 699.89 | No S03 limit | Measured |

Each fresh process opened the 5,562,826-byte file and verified its digest with default Quick research and Balanced settings. OS caches stayed warm. The runner wrote the file once and read it once per cold command. Physical I/O and child peaks were unmeasured. Peak runner RSS was 93.01 MiB. Upstream requests were zero. Reusing an index is the next performance test for S04.

### S02 regression

The [unchanged baseline](sprint-03-baseline.json) and [candidate replay](sprint-03-replay.json) used the same S02 fixture and gates. All passed. These sequential runs support a regression check only.

| p95 in ms | Baseline | Candidate |
|---|---:|---:|
| Fresh run preview | 157.99 | 147.30 |
| Role resolution | 0.0705 | 0.0303 |
| Team resolution | 0.0043 | 0.0043 |
| Save and reopen profile | 6.62 | 5.67 |
| Save and reopen team | 6.65 | 7.38 |

## Token efficiency

The [audit](../tools/studies/target_bench.py) tokenized independent canonical payloads offline with tiktoken 0.14.0 and `o200k_base`. It charged a full four-row root graph for each separate request, including the snapshot reference. Each compact answer keeps its path, revision, blockers, sibling count and evidence references. The second comparison charges all 5,000 eligible declaration reads to the compact route. The baseline already includes those statements. The handoff comparison uses one simulated reducer question per root with or without the parent transcript.

| Same requests | Full input tokens | Compact input tokens | Reduction |
|---|---:|---:|---:|
| 10,000 explanations | 8,412,264 | 1,594,341 | 81.05% |
| Same explanations and 5,000 declaration reads | 8,412,264 | 1,767,341 | 78.99% |
| 2,500 reducer handoffs | 2,405,526 | 359,960 | 85.04% |

The routing gate was 60%. Deterministic work produced zero specialist prompts. No runtime schemas, retries, model calls or live handoffs were involved. Shared parent contexts, cache effects, additional evidence reads, actual session costs and correct research outcomes per token remain unmeasured.

## Reproduce

```sh
python -B -m unittest discover -s tests
node --test
python -B -m tools.studies.offline_bench bench verify --suite S03 --offline
python -B -m tools.studies.offline_bench bench compare --suite S03 --offline --output new-results.json
python -B -m tools.studies.offline_bench bench report --suite S03 --input docs/sprint-03-results.json
```

Choose an unused output path. Add `--revision` with the full Git SHA for recorded trials. To independently recount the frozen payloads, use an environment with the tokenizer and encoding already cached.

```python
import tiktoken
from tools.studies.target_bench import AUDIT, audit, population
assert audit(population(), tiktoken.get_encoding("o200k_base").encode) == AUDIT
```

Revert the squash through a PR to roll back. Preserve user snapshots. Existing settings and run formats are unchanged.
