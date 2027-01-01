# Sprint 07 · Static research, team simulation and isolated review

[Baseline c2d43c7](https://github.com/TheBeems/lts-research-engine/commit/c2d43c7d8f92052351568e9546f6622a21ec4784) · [Candidate dff7942](https://github.com/TheBeems/lts-research-engine/commit/dff7942e781ca8b298c932cdee51b456f6843ffb) · [Measurement report](sprint-07-results.json)

## Try the static beta

```sh
lts-research snapshot import examples/targets.json --output pinned.json
lts-research research next pinned.json catalogue/alpha examples/experiment.json --skill template/mathematical-research
lts-research research simulate pinned.json catalogue/alpha/r/x --profile deep-research --team balanced --tokens 6000 --seconds 900
lts-research research review pinned.json catalogue/alpha --profile formalization --author a --reviewer b
```

[Example](../examples/experiment.json) records the failed enumeration. Positive naturals have no finite upper limit. Keep the checked subset, challenge the proposed cutoff and test a different mechanism by substituting zero into the strict inequality. The tool selects the first structural obstruction supplied by the researcher or an unresolved peer in the graph. It cannot infer a proof or parse informal mathematics. Provide a rival with a prediction and stop rule. Omit --skill for manual work. Select --source-role scout --role formalizer --skill lean4/draft with Deep research for drafting guidance.

[Reading cards](../lts_research/research/research.py) are local paraphrases of the [pinned methods](evidence.md) scoped by role, skill ID and text digest. Only one selected card enters the brief. Request a further card for a distinct obstruction. Deep research needs an explicit --source-role scout for a researcher without its own snapshot route. Draft and review require formalizer and reviewer grants respectively and a permitted source reader. No installation, scripts, project edits or execution. Save the selected digest and observed outcome with the Vault brief.

Use `research draft pinned.json catalogue/alpha body.txt --profile formalization` to append a proposed body to an unchanged statement. Keep the resulting JSON private. In a fresh context start with the review command above. Record requirements before receiving draft material. Repeat with --requirements requirements.txt --proposal draft.json to check identity and digest. The operator must enforce fresh contexts and identity. The review stays pending until independently assessed.

## Limits and failure tests

The [simulation](../lts_research/research/scheduler.py) consumes the S03 plan. A single ledger reserves before each wave and keeps 20% for review and 10% for closeout. --cancel gap invalidates dependent tasks and quarantines late output. --lost prior leaves 400 tokens reserved with unknown usage after simulated shutdown. Neither retries. A missing reviewer leaves review pending. No new host permissions, threads or paid calls. Use --cap 2 to reproduce a tighter host.

The build blocks live local diagnostics even with --lean on. Only an injected fake can simulate an explicit start against a permitted pinned project. Tests include denied roles, unavailable tools and immediate cancellation, with 20 starts and 20 shutdowns. Off exposes zero tools, tokens or starts. Lean Tools remains unavailable. Live launch, memory, diagnostic latency and teardown require separate authorization elsewhere. No local signal can supply an official verdict. Revert to manual S06 handoff without changing profiles or archives.

## Measurements

Prediction was that one relevant reference would preserve the first failing obligation with fewer tokens. Reject any missing labelled error. Twenty-four synthetic inputs cover six structured conditions with four parameter values each. A deterministic answer key checks the named obligation and falsifier without a treatment label. No human-blind or paired live model pilot was performed. The simulator tests coordination separately from the token replay.

| Team and host cap | Peak including lead | Serial → waves (simulated s) | Sum queued (s) | First result (s) |
|---|---:|---:|---:|---:|
| Solo, 5 | 1 | 484 → 482 | 63 → 60 | 64 → 62 |
| Balanced, 5 | 3 | 664 → 602 | 63 → 0 | 64 → 62 |
| Advanced, 5 | 3 | 664 → 602 | 63 → 0 | 64 → 62 |
| Advanced, 2 | 2 | 664 → 662 | 63 → 60 | 64 → 62 |

Task durations are plan bounds. Solo omits independent review. More capacity gave no benefit beyond three agents. On a resident 1,000-node graph and a registry with 10 approved and 90 ineligible entries, selection and assembly took 0.030 ms p95 versus 0.021 ms manual. Startup and graph import are outside this warm measurement.

All four permitted researcher cards cost 10,536 tokens versus 2,692 selected. Both arms include the abandoned route in the lead input (1,372), delegation (3,696), response (3,584) and review (7,088). Total replay was 26,276 versus 18,432 with no extra reads or retries. Delegation and review averaged 154 and 295.3 tokens per correctly matched case. Actual cost per independently verified research result remains unknown. Twenty fake diagnostic changes including the common initial log took 3,219 versus 10,878 tokens (70.4% less), retaining exact added locations and messages.

## Review follow-up

A profile with a selected snapshot provider but no permitted route could reach the loader. Shared pre-read checks now reject that profile and missing research roles. All 59 Python tests passed on rerun, p95 was 0.034 ms and payload digests were unchanged.

## Reproduce

Windows 11 ARM64, Snapdragon X X1E80100, 16 GiB. See the [benchmark protocol](benchmark-protocol.md) for the sample rules and cached o200k_base audit. The JSON includes medians, p95, maxima and process peak memory. Use an unused output path.

```sh
python -B -m tools.studies.offline_bench bench verify --suite S07 --offline
python -B -m tools.studies.offline_bench bench compare --suite S07 --offline --revision dff7942e781ca8b298c932cdee51b456f6843ffb --output result.json
python -B -m tools.studies.offline_bench bench report --suite S07 --input result.json
```
