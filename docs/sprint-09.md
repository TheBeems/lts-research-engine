# Sprint 09 · Learning in observation mode

[Baseline d4300d6](https://github.com/TheBeems/lts-research-engine/commit/d4300d69e518d3caec98006dc9237632bd397fea) · [Candidate cc4c86c](https://github.com/TheBeems/lts-research-engine/commit/cc4c86c9c2c00ae605fab50177796e3a2e7fe994) · [Measurement report](sprint-09-results.json)

## Try observation locally

From the repository root use a new private workspace outside source control. The example uses Deep research and Balanced. The optional evaluator needs Node 24. It reads private JSON on stdin. Keep the entire pipeline local. Do not pipe real exports to remote tools or logs.

```sh
lts-research snapshot import examples/targets.json --output pinned.json
lts-research vault init private-study --profile deep-research
lts-research vault record private-study pinned.json catalogue/alpha examples/attempt.json examples/targets.json --assumptions "positive n" --profile deep-research --decision examples/decision.json
lts-research learning export private-study examples/study.json examples/receipts.json --profile deep-research | node shadow.mjs
```

This demo returns retain because allowance is unknown. Ordinary Vault use stays available without --decision. Both observe and advise are capped at offline evaluation. Off denies learning access before the study or receipt files are opened. No new model call, network, automatic routing, skill write or permission change. Settings and original attempts remain unchanged. Keep a backup before downgrading. Older readers reject the optional observation field. Preserve this reader to recover extended attempts.

## Evidence contract

Freeze [study](../examples/study.json) and the original [assignment](../examples/decision.json) externally before collecting outcomes. Use integer times in a common unit. Attach the decision to the worker record when costs are available. Record all eligible skills, selected arm, probability forecast, experiment, root, shared construction, dependency digest, budget and actual total team tokens including failures. Worker input counts uncached input. Null is unknown. Every known input or output count contributes to the minimum team cost, even if cached usage is unavailable. Regression tests cover partial and unknown counters. The Vault pins reference versions, model, effort, role, team, mode, strategy and effective permissions. Renaming a profile leaves that cohort intact. Verify the decision time independently. These offline assertions do not prove random assignment or provenance.

The [receipt map](../examples/receipts.json) keys each timeline by attempt SHA-256. Each entry has at, dependency and event. Supply the decision's exact verification scope and [scoped events](sprint-08.md). A separate branch event requires kind branch, source lts, scope, evidence and boolean active. A failed trial with no submission may record the event string no-progress. Do not delete earlier receipts. Re-export after corrections. The earlier window stops at split, later assignments at cutoff. Delayed or withdrawn evidence can disqualify an earlier result. A merge alone cannot establish branch activity. Automated root scoring stays pending because S08 does not establish root closure.

[The bridge](../shadow.mjs) invokes the [existing policy](../policy.mjs) separately on the earlier and later windows. It checks root and construction separation, comparable alternatives, duplicate receipts, randomized assignment, budget, outcome and cost. The exact repeat key includes target, dependency, scope, mechanism, falsifier and chosen guide version. Independent review, active edge and measured allowance are necessary. Drift or revoked permission invalidates the comparison. Discard exports and rebuild after any change. Never apply an old recommendation to a new run.

**Decision.** Retain frozen-v1. [Prospective protocol v1](prospective-v1.md) freezes the planning assumptions. No prospectively verified improvement exists. A passing artificial comparison produces a versioned proposal with regression IDs, counterexamples and a rollback reference. Discard the proposal on regression. Example candidate edit for review only — require an explicit bound on values before enumerating a finite index. Regression cases include a finite index with unbounded output and a genuinely bounded codomain. Keep the baseline on the former until a bound is justified.

## Measurements

Hypothesis was that observation could preserve the original choice with less than 5% paired median overhead. Reject any changed assignment, grant or verification standard. The [Python trial](../tools/studies/learning_bench.py) replays 10,000 pending decisions into a cohort index in 353 ms p95 with lookup below 0.001 ms. A separate [Node 24 policy measurement](sprint-09-policy.json) using `node tools/measure-shadow.mjs` scored 10,000 settled synthetic decisions in 32.31 ms p95. Retrieving the existing result and serializing its status and reference took 0.0012 ms p95. Neither figure includes startup.

Each paired trace used a verified 1 MiB resume, simulated scheduler and new 1 MiB checkpoint, alternating arm order over 20 pairs. The overhead statistic is the median of within-pair changes. Independent tail latencies varied.

| Team | Alternatives | Off p95 ms | Observe p95 ms | Paired median |
|---|---:|---:|---:|---:|
| Balanced | 2 | 20.02 | 20.40 | +0.88% |
| Balanced | 4 | 23.14 | 20.85 | +3.28% |
| Advanced | 2 | 20.79 | 23.89 | +3.66% |
| Advanced | 4 | 22.44 | 22.55 | +3.08% |

Both default teams used three active agents at peak. A [supplementary Advanced trace](sprint-09-cap.json) with Store.bind limit=2 and the same paired function measured +2.65% with two alternatives and +0.45% with four. The p95 times increased from 20.53 to 22.92 ms and 18.86 to 20.49 ms respectively. The 5% median target does not guarantee a 5% tail bound. S08 supplies the no-scoring baseline behavior. The observation path adds zero prompt tokens. A simulated preview including the reference used 71 tokens against 150 allowed.

The positive control had 500 versus 1,500 scripted successes at 10 million tokens and 2,500 synthetic allowance points per arm on later roots. It qualifies only for prospective review. Across five completely unseen families both arms scored 40/100 with five repeats, 450,000 versus 400,000 team tokens and 100 simulated points each. That is 88.9 versus 100 successes per million tokens and 0.4 each per point. Partition and graph each dropped from eight successes to four. No family had earlier evidence. All retained the baseline. These numbers test accounting. Actual verified yield and measured allowance efficiency are unknown.

## Review follow-up

After tightening partial token accounting, the four default team traces measured 1.60–2.32% paired median overhead. Replay took 497.18 ms p95 and lookup 0.0017 ms p95. The unchanged token audit and synthetic end-to-end command passed again. Keep the original measured report above for comparison.

## Reproduce

Windows 11 ARM64, Snapdragon X X1E80100, 16 GiB. See the [benchmark protocol](benchmark-protocol.md) for the sample rules and cached o200k_base audit. The JSON includes medians, p95, maxima and process peak memory. Use an unused output path.

```sh
python -B -m tools.studies.offline_bench bench verify --suite S09 --offline
python -B -m tools.studies.offline_bench bench compare --suite S09 --offline --revision cc4c86c9c2c00ae605fab50177796e3a2e7fe994 --output result.json
python -B -m tools.studies.offline_bench bench report --suite S09 --input result.json
```
