# Sprint 08 · Official evidence and separate outcomes

[Baseline ca35299](https://github.com/TheBeems/lts-research-engine/commit/ca35299f0250cad8bef6bb0ec0d439b85e156231) · [Candidate f180f24](https://github.com/TheBeems/lts-research-engine/commit/f180f24db9a65d2121804c313cde4f9308945fe9) · [Measurement report](sprint-08-results.json)

## Inspect evidence

```sh
lts-research verification explain --replay examples/verdict.json --brief
lts-research verification explain --profile deep-research --pr 306558 --head 4e4df2c1c4e020109ac85b01dc1129656772dce0 --path proofs/Erdos142.erdos_142.variants.lower.R12.H1.R3.H2.R2.H2.R1.H2.lean --run 50011681908 --attempt 1
```

The first command is synthetic. The second explicitly requests public upstream reads using an existing authenticated GitHub CLI. It needs network access and a lead verification.read route. No background loop, workflow action, submission, credential storage, local Lean or model is involved. Keep the GitHub and Outcomes instances alive between polls for deduplication. Replaying a complete event stream also reconstructs the projection. Separate CLI invocations do not share state.

**Trust decision.** [The adapter](../lts_research/lts/github_evidence.py) checks an individual main-targeted math PR, head, base, file and canonical check-proof workflow. Revalidate on a changed base. Match the requested current attempt and one artifact in its time window. Verify ZIP size and SHA-256, PR number and the exact structured path. Reject stale, duplicate, unavailable or conflicting data. Recheck the PR and run before returning a completed observation. Poll delays are 15, 30, 60, 120, 240 then 300 seconds with no automatic retries. Reverting the PR leaves no persistent verification state.

**Public cross-check on 17 December 2026.** [PR 306558](https://github.com/lefttosolve2/open-math-agents/pull/306558) at the head and path above matched [run 50011681908, attempt 1](https://github.com/lefttosolve2/open-math-agents/actions/runs/50011681908/attempts/1). Seven GETs including artifact 17096453809 returned one accepted file with digest `7d58a12060169f55fae870ff5043526c22709c5336c97b27451e3279b11dcde5` for the ZIP. A separate inspection matched the path and PR inside the archive. Files or artifacts may expire or change. No inference about closure, independent review, merge, attribution or points follows.

## Replay contract

Use [the example](../examples/verdict.json) for scope and proof events. Only offline replay supports historical batch rows with batch=true. Require one exact row even for a successful run. Wrong sources, local diagnostics and stale events cannot promote a verdict. The [ledger](../lts_research/lts/verification.py) retains one projected result per scope. Newer runs or attempts supersede older observations. A late artifact can resolve missing evidence. Conflicts at equal order stay unresolved. The separate independent, merge, attribution and points events use a positive sequence, source, value and evidence. These are assertions in an offline trace. Never treat a supplied replay as authenticated.

--brief offers the scoped diagnostic to the CI reader on a changed record. A missing reader leaves ambiguous evidence unresolved. Only the lead reads GitHub. No reader can write a verdict. Replays cover wrong heads, paths, omitted artifacts, timeouts, failures, retries, cancellation and open siblings.

## Trial

Prediction was that exact deduplication would preserve every changed diagnostic and use no tokens on repeats. Reject any false acceptance or missing evidence pointer. On 20 offline batches of 10,000 observations (5,000 duplicated runs), p95 was 45.61 ms. Unchanged p95 was 0.013 ms. Building an initial and a changed brief together took 0.034 ms p95. API latency and actual time to interpretation were outside the benchmark. Live reader latency is unknown.

S07 had no verifier. Forwarding 100 identical rejections followed by one change cost 12,730 payload tokens. Two reader briefs cost 200, with zero traffic on the other 99. Charge the same 24 follow-up tokens in each arm for 12,754 versus 224 total (98.2% less). This is a scripted message comparison. No live token savings are inferred.

## Review follow-up

Recheck the current network, provider and lead grants before every GET. A retained instance accepts a current permission callback or a mutable grant map. The CLI reloads the pinned profile ID before each request. Tests revoke access between polls and during a poll. All 68 Python tests and the historical check passed again. Rerun p95 was 42.21 ms for replay and 0.005 ms unchanged with the same token audit.

## Reproduce

Windows 11 ARM64, Snapdragon X X1E80100, 16 GiB. See the [benchmark protocol](benchmark-protocol.md) for the sample rules and cached o200k_base audit. The JSON includes medians, p95, maxima and process peak memory. Use an unused output path.

```sh
python -B -m tools.studies.offline_bench bench verify --suite S08 --offline
python -B -m tools.studies.offline_bench bench compare --suite S08 --offline --revision f180f24db9a65d2121804c313cde4f9308945fe9 --output result.json
python -B -m tools.studies.offline_bench bench report --suite S08 --input result.json
```
