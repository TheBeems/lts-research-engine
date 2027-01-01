# Sprint 06 · Private Vault and reliable recovery

[Baseline edb670f](https://github.com/TheBeems/lts-research-engine/commit/edb670f60deb4090268d4c979479c16eb6c2c6ad) · [Candidate 757a1f1](https://github.com/TheBeems/lts-research-engine/commit/757a1f1682c5dc58a5b5b56cba150e38cd958b92) · [Measurement report](sprint-06-results.json)

## Use a private workspace

Choose a new directory outside your checkout, with access restricted to its owner. Files contain plaintext. Keep backups private. The following example uses only a synthetic target. Replace ATTEMPT with the digest returned by record.

```sh
lts-research snapshot import examples/targets.json --output pinned.json
lts-research vault init private-history --profile deep-research
lts-research vault record private-history pinned.json catalogue/alpha examples/attempt.json examples/targets.json --assumptions "positive n" --profile deep-research
lts-research vault rebuild private-history --profile deep-research
lts-research vault search private-history "upper bound"
lts-research vault resume private-history ATTEMPT pinned.json catalogue/alpha --assumptions "positive n"
lts-research vault artifact private-history ATTEMPT
lts-research vault import private-history restored --dry-run
lts-research vault import private-history restored --profile deep-research
```

Record the actual worker, role, task and measured usage in the [entry](../examples/attempt.json). Use --team for the active roster. Unknown counters stay null. Evidence levels are author reports. Resume checks integrity only. Artifact writes verified raw bytes to stdout. Only display trusted text. A stale search requires rebuild. Matches suggest analogies until ID, snapshot digest, revision, statement, definitions and assumptions match. Recheck even a nearby result.

**Storage decision.** One local writer commits immutable records and shared SHA-256 blobs together in history.sqlite. A separate disposable FTS5 file avoids coupling recovery to indexing. Rebuild under a writer lock. After a crash use writable access for SQLite journal recovery. Import supports this v1 archive format and copies verified history into a new workspace without active leases or the index. Retain the source. Never sync live files. Hashes detect corruption, they do not authenticate an untrusted author. Reverting the PR leaves private workspaces in place.

## Failure tests and privacy

The [recovery test](../tests/test_vault.py) committed a trace, killed a process before commit of a 4 MB second artifact (exit 23), reopened, removed the projection and rebuilt in another process. One record survived. The restored bytes equalled the original and the first dependency was boundary 196. Import checks every source and restored record digest and referenced blob against the same manifest. A corrupt blob stops import before destination creation. Superseded assignments reject late replies. Reviewer briefs exclude attempts. Delta reuse needs an acknowledged context with the same worker, assignment, target, team revision, model and effort.

Disabled access fails before opening history. Read-only uses SQLite mode=ro. CLI extraction, resume, import preview, denied writes and settings deletion preserved source bytes. Profiles remain in their separate settings database. No private traces, remote reads, models or Lean processes were used.

## Trial

The prediction was that a verified compact handoff could retain every scoped next step at lower total cost. Reject a single missing key fact or a failed token gate. S05 had no Vault. Compare a full plan, report and declaration from the same four attempts with the exact resume payload. Twenty generated holdouts (70001–70020, seed 173) are disjoint from timings and unit cases but share one construction. This checks serialization and recovery, with no claim about unseen mathematical reasoning.

| Attempts | Lookup p95 | Resume p95 | Rebuild p95 | Archive + index bytes |
|---|---:|---:|---:|---:|
| 1,000 | 2.31 ms | 4.84 ms | 106 ms | 2,527,232 + 708,608 |
| 10,000 | 11.30 ms | 5.70 ms | 807 ms | 15,601,664 + 7,217,152 |

Warm resume read 1,049,683 and 1,049,697 logical bytes respectively, including the 1 MiB artifact. Physical I/O is unknown. Cold resume including interpreter startup and test pin generation took 192.82 ms p95 across 20 fresh processes with OS caches retained. Full versus delta assembly p95 at 10k was 0.077 versus 0.116 ms. Computing the delta costs extra work.

Full histories used 26,588 tokens. Initial plan/report/declaration used 12,427 versus 4,072 summary tokens (67.2% less). Include 2,047 source tokens for compact handoffs plus 400 shared trace and next-test tokens in each arm, zero retries and no exposed tools. Totals were 12,827 versus 6,519 (49.2% less). All 20 recovered scope, evidence, break, surviving fact and next test. A continuing worker used 4,274 delta tokens plus 400 shared tokens given the prior record. Two hashes made those updates slightly larger than summaries alone. Actual session usage remains unknown.

## Reproduce

Windows 11 ARM64, Snapdragon X X1E80100, 16 GiB. See the [benchmark protocol](benchmark-protocol.md) for the sample rules and cached o200k_base audit. The JSON includes medians, p95, maxima and process peak memory. Use an unused output path.

```sh
python -B -m tools.studies.offline_bench bench verify --suite S06 --offline
python -B -m tools.studies.offline_bench bench compare --suite S06 --offline --revision 757a1f1682c5dc58a5b5b56cba150e38cd958b92 --output result.json
python -B -m tools.studies.offline_bench bench report --suite S06 --input result.json
```
