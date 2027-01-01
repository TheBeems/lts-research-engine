# Sprint 02 · Local profiles, teams and run controls

**Decision on 17 December 2026.** Ship the offline CLI editor. [Baseline b0f5768](https://github.com/TheBeems/lts-research-engine/commit/b0f57688fae5380cac372684975880c4857d2f03) had no settings editor. [Candidate adc9a24](https://github.com/TheBeems/lts-research-engine/commit/adc9a24bb86c5e9f3599856a7301e5db01b7f124) establishes its first timing reference. The implementation and local evidence were reviewed by the implementing agent. Hosted checks and review are recorded on the PR.

## Try it

Follow the [PowerShell demo](modules.md#cli) in separate CLI processes. After disabling Hawktalktech, scout search prefers SQLite with a snapshot fallback. Disabling SQLite leaves the snapshot alone. The bound record retains personal profile revision 2 across Solo → Advanced, Focused → Quick and One Proof Away → Counterexample. Reopening the run after a rename, reset and deletion returns the same saved preview. Missing owner evidence remains visible.

The [regressions](../tests/test_config.py) cross four profiles, three teams, three modes and nine strategies. All 324 distinct combinations preserved their selections and profile grants. Tests rejected stale writes, name collisions, malformed imports, unknown models, unsupported reasoning choices and invalid limits. An interrupted write rolled back. Personal teams round-tripped. A v1 run opened in Solo. Imported profiles and missing Lean settings resolved to off. Explicit opt-in still had no executable backend.

With each provider removed in turn, its descriptors disappeared. Process, socket, HTTP and netrc spies saw zero calls. The preview uses declared availability and the [example teams](orchestration.md). No requested model or reasoning setting was executed. Host availability, adapter behavior, task outcomes, proof verification and learning remain unmeasured.

## Timing

[Raw S02 measurements and checksums](sprint-02-results.json) · Windows 11 ARM64, Snapdragon X X1E80100, 12 logical CPUs, 16 GiB, Python 3.14.3. Temporary SQLite database with 100 personal profiles and 100 personal teams. Warm resolutions used Deep research and Advanced, template revision 1. Fresh previews used their personal copies, Focused and One Proof Away with local Lean off. Each warm case had five warmups and 100 observations. Each save included commit, close, reopen and equality check. Cold measures 20 new processes including JSON output and parsing, without flushing OS caches.

| Operation | Median ms | p95 ms | Maximum ms | p95 gate | Result |
|---|---:|---:|---:|---:|---|
| All configured roles, 100 registrations | 0.0291 | 0.0311 | 0.0451 | <10 | Pass |
| Resolve Advanced team | 0.0043 | 0.0051 | 0.0058 | <10 | Pass |
| Save and reopen profile | 4.48 | 8.22 | 10.44 | <100 | Pass |
| Save and reopen team | 4.07 | 8.15 | 138.24 | <100 | Pass |
| Fresh CLI preview | 134.14 | 153.52 | 170.14 | <500 | Pass |

The team-save maximum exceeded 100 ms. The agreed target covers p95. Track the tail when testing other disks. Final database size was 647,168 bytes. Peak runner RSS was 47,542,272 bytes, excluding child process peaks. Physical disk I/O was unmeasured.

## Token audit

The prediction was that exposing only the scout's eligible primary operations would at least halve the full registry's schema cost. Reject any disabled descriptor or reduction below 50%. The offline audit used tiktoken 0.14.0 with cached `o200k_base` on canonical UTF-8 JSON. The [runner](../tools/studies/config_bench.py) checks the payload hashes before reusing those counts. To audit again with a cached tokenizer, run this Python snippet in the checkout.

```python
import tiktoken
from tools.studies.config_bench import payloads
from lts_research.ledger import canonical
enc = tiktoken.get_encoding("o200k_base")
for key, data in payloads().items():
    raw = canonical(data)
    print(key, len(data), len(raw), len(enc.encode(raw.decode())))
```

All seven simulated providers expose 15 descriptors (2,541 bytes, 550 tokens). Deep research exposes five to its scout (843 bytes, 188 tokens), **65.82% fewer schema tokens**. This passes for these synthetic schemas only. Editing and selecting used zero model calls. No library, unselected team, retry, expansion or other prompt was sent. Live MCP schema costs and net tokens per successful investigation remain unknown.

## S01 regression check

The [unchanged baseline](sprint-02-baseline.json) missed the 5% optional collection limit for one and three agents in all three trials. The [candidate replay](sprint-02-replay.json) aggregates validated ledger fields once per batch inside the timed interval. Mandatory accounting, deduplication and the frozen reference stayed the same. Each trial alternated metrics off and on for 20 measured pairs after warmup, with 10,000 synthetic events per workload.

| Agents | Baseline overhead by trial | Candidate overhead | Extra ns per event |
|---|---|---:|---:|
| 1 | 5.21%, 5.15%, 6.52% | 1.90% | 290 |
| 3 | 5.50%, 5.19%, 6.25% | −0.12% | −19 |
| 5 | 4.98% | 0.78% | 118 |

All three candidate trials passed. Treat the small negative value as measurement noise. S01 startup p95 rose from 124.51 to 146.18 ms and peak RSS from 62,181,376 to 64,442,368 bytes. Recheck startup before adding the S03 target resolver.

## Reproduce and recover

```sh
python -B -m unittest discover -s tests
node --test
python -B -m tools.studies.offline_bench bench verify --suite S02 --offline
python -B -m tools.studies.offline_bench bench compare --suite S02 --offline --output .cache/s02-new.json
python -B -m tools.studies.offline_bench bench report --suite S02 --input docs/sprint-02-results.json
python -B -m tools.studies.offline_bench bench report --input docs/sprint-02-replay.json
```

Create the output directory first and choose an unused filename. Pass `--revision` with the full commit hash when recording new measurements. The [S01 protocol](benchmark-protocol.md#offline-runner) also applies to the two replay files. Reading the preserved baseline returns exit code 2 for the missed gate.

To roll back, revert the squash through a PR. Retain the private settings database for a later compatible build. The previous CLI has no settings reader. No Vault or provider migration is required.
