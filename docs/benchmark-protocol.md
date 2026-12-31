# How to evaluate each sprint

> Historical design, superseded in 1.0.0rc2. Use the [current workflow](research-workflow.md) and [method guide](strategy-guide.md) for active projects.

[Implementation plan](sprints.md) · [Measured integration results](evidence.md)

Use this protocol for each increment. The targets in the plan are starting hypotheses. Until an actual run is attached, the result is **unmeasured**. Keep the fixture version, baseline and decision rule fixed for the duration of a comparison.

[Sprint 00](sprints.md#s00) measures development overhead using the existing synthetic suites and the size of the agent instructions. Product benchmarks start in S01. Keep those two sets of measurements separate.

## 1. Freeze a reference before optimizing

S01 creates a small reference implementation using plain files, a full scan, complete JSON responses, full handoffs and a fixed method order. As a feature becomes available, add the simplest equivalent reference path before optimizing it. Keep the reference on the same input population and give it the same permissions. For a regression check also compare the previous accepted build. State which comparison each claim uses.

| Fixture family | S01 seed and later extensions | Independently checked answer |
|---|---|---|
| Profiles and runs | [Three templates](../lts_research/templates/profiles.json) and a personal profile across [three teams](orchestration.md#team-templates), three modes and nine strategies. Test custom teams separately. Include blank, imported and edited configurations and stores of 100 profiles and 100 teams. | 324 distinct run combinations, pinned revisions, permission decisions, explicit missing inputs and an independent list of allowed operations for each role. |
| Delegation | Replay one, three and five active workers including the lead. Add an unavailable model, inherited tools, cancellation, a repeated brief and an out-of-order response. | Permitted starts, peak slots, expected task ordering, exact budget deltas, isolated reviewer input and unresolved checks. |
| Targets | 10,000 synthetic paths across catalogue roots, extra files and nested reductions. Include duplicate printed statements with different paths. | Hand-labelled boundary cases plus a generator manifest of expected ancestors, siblings, missing evidence and outcomes. |
| Search | 4,000 deterministic metadata records, then 40,000. Sixteen fixed queries spanning broad, rare, multiword, Unicode, symbol-only and empty matches. | Expected ordered IDs per query, total, continuation flags, exact declaration and source identifiers. |
| Providers | Four public query shapes from the [integration study](evidence.md), synthetic responses and a second revision. Include an absent row state, an unavailable provider and incomplete pagination. | Complete and deliberately incomplete pages, expected source calls, visible fields and refused decisions. |
| History | 1,000 then 10,000 synthetic attempts, shared evidence blobs, contradictory revisions and 20 held-out handoffs. | Exact artifact hashes, permissible conclusions, first unresolved dependency, accepted next tests and tests to avoid. |
| Skills and evidence | 24 method cases, a 1,000-node graph, 100 guide excerpts and 10,000 usage, verification or decision events per relevant suite. | Critical scope errors, permitted calls, expected unique outcomes and manually computed usage examples. |

Build fixtures with a recorded seed and SHA-256 manifest. Store synthetic inputs and sanitized summaries in Git. Keep private Vault data, raw agent traces, access tokens and machine-specific state out of the repository. Treat prior lab measurements as feasibility evidence. For example, [the four CLI previews](evidence.md) used 2,161 tokens versus 2,220 for the same fields in tabular JSON. That comparison cannot predict complete research costs.

## 2. Run three levels of tests

1. **Every change.** Run the existing Node checks and the increment's offline correctness cases with the network disabled. Compare stable IDs, fields and evidence, not just row counts. Use an independently prepared expectation or a second simple implementation for decisive comparisons. Include one deliberate failure that must be detected.
2. **Before closing a sprint.** Run the relevant fixed workloads, including the previous sprint's critical regression cases. Keep network time separate. Where a live integration is involved, perform a small read-only smoke test recording the observed revision and exact operation. Report unavailable services as unverified. Use a fake adapter for local Lean in this workspace. No paid extra credits, public assignments or submissions.
3. **At a research milestone.** Use paired agent sessions only when authorized within the available allowance. Use fresh contexts, the same model, effort, role limits, snapshots and time cap. Randomize baseline-first versus candidate-first. Isolate Vault copies and caches between arms. Keep both versions blind to later outcomes. If only replay is available, mark model behaviour and realized cost unmeasured.

### Witness preservation

For a blind pass, supply only the [synthetic requests](../tests/witness_cases.json)
and the [skill](../.agents/skills/lts-witness-preservation/SKILL.md) including its
optional examples to an independent reader. Ask which requests fit. Return
`SKIP` for unrelated work and the skill's scoped verdict otherwise. Request
one JSON object keyed A through T, then separate evidence for each decision.
Keep the scoring key and other runs out of the reader's context.

Pipe the JSON object alone to `python -B tools/check_witness.py`. The five
groups each have four cases. Review evidence separately, especially a rejected
valid implication, a counterexample outside the domain, a repair treated as
proved, or finite observations extrapolated to a theorem. A correct label with
invalid evidence fails review. Unit tests exercise the scorer and integration.
Only a fresh pass measures agent decisions on this fixed set.

In an eligible Evolve round, nominate `--fit lts-witness-preservation` when
a reduction might discard a required distinction. Follow the [existing comparison
rules](decisions/0030-skill-selection.md). Record only actual use. A change in
the installed skill set starts a fresh comparison context.

### Differential reconstruction

Give a fresh reader only the [20 requests](../tests/differential_cases.json)
and the [skill](../.agents/skills/lts-differential-reconstruction/SKILL.md)
with its references. Keep the key, tests and earlier responses hidden.
Request one verdict per case A through T in a JSON object, using `SKIP`
for unrelated tasks. Ask for a separate derivation or counterexample
for each decision. Pipe just the object into
`python -B tools/check_witness.py --differential`.

Review the reasoning separately. Check data availability, branch and
parameter ambiguity, exceptional inputs, initial values, forcing terms
and whether the recurrence uses only the requested coefficients. Reject a
right label with invalid evidence. This measures a fixed synthetic pass.
To compare research outcomes, nominate `--fit lts-differential-reconstruction`
only on suitable assignments under the [Evolve rules](decisions/0030-skill-selection.md).

### Structural methods

Give a fresh reader the [20 synthetic requests](../tests/structural_cases.json),
[symmetry](../.agents/skills/lts-symmetry-analysis/SKILL.md) and
[obstruction](../.agents/skills/lts-structural-obstruction/SKILL.md) guides with
their examples. Withhold the key and previous runs. Request the verdict for
the requested operation, `SKIP` for unrelated work, and separate evidence.
Pipe the A–T JSON object alone to `python -B tools/check_witness.py --structural`.
Review evidence independently. Require a valid return to the target and
reject any promotion of a failed method to a refutation of the parent.
Scorer tests do not measure agent quality.

For eligible Evolve assignments, choose only a justified primary and
optional addition. Example after assignment, using the actual route, kind and ID:

```sh
lts-research chat plan step step Example --skill lts-symmetry-analysis --fit lts-structural-obstruction
```

| Primary | Optional addition | Prediction to test |
|---|---|---|
| Symmetry analysis | Witness preservation | Fewer accepted reductions that lose a required distinction |
| Symmetry analysis | Differential reconstruction | More ambiguities resolved with available data |
| Symmetry analysis | Structural obstruction | More entire families excluded with proof |
| Structural obstruction | Countercheck | Earlier detection of a faulty necessary implication |
| Structural obstruction | Pattern to proof | More isolated failures generalized with valid scope |
| Symmetry analysis | Arithmetic tensor | More decompositions yielding a stronger certified bound |

Use [the matched trial rules](decisions/0030-skill-selection.md). Keep
[coverage review](../.agents/skills/lts-lean-review/references/coverage.md)
mandatory in both arms. Inspect the actual handoffs to evaluate these
predictions, including false exclusions. The aggregates alone cannot
establish validity. Compare progress, total seconds and measured tokens
on held-out tasks. Stop after the assigned block or when fit is lost.

With observation enabled, record the first supported decision consistently in
both arms in `observation.roles.lead.routeExit`. Examples:

- `{"kind":"route","seconds":35}` for a blocked argument, measured from assignment start.
- `{"kind":"family"}` for a whole family excluded without a known time.
- `{"kind":"target","seconds":90}` for a refuted assignment. Its parent can remain open.
- `{"kind":"none"}` for a tracked attempt without an exit. Omit the field for unknown tracking.

Check `routeExits` in `observer status` under each skillTests arm and in
`chat summary ROUND` under skillCombinations. Counts cover all reported
kinds and unknowns. The timed count and mean seconds use measured events
only. Read missing means as unknown. These are assignment-level events,
even in overlapping role groups. Never add them to total time, credit a
particular worker or infer time saved from early stops. Compare whole-arm
costs alongside reviewed outcomes. An exit never promotes a method.

<a name="offline-runner"></a>
### Offline runner

[S10D](sprint-10d.md) compares complete offline workflows and reports each team separately. Use the same three commands with `--suite S10`. The one-hour [stability run](../tools/studies/soak.py) is separate.

[S09](sprint-09.md) covers learning in observation mode. Use the offline verify, compare and report commands with `--suite S09`.

[S08](sprint-08.md) covers official evidence and separate outcomes. Use the offline verify, compare and report commands with `--suite S08`.

[S07](sprint-07.md) covers static research, team simulation and isolated review. Use the offline verify, compare and report commands with `--suite S07`.

[S06](sprint-06.md) covers private vault and reliable recovery. Use the offline verify, compare and report commands with `--suite S06`.

[S05](sprint-05.md) covers public wiki discovery and staged codex previews. Use the offline verify, compare and report commands with `--suite S05`.

[S04](sprint-04.md) covers offline search and compact results. Use the offline verify, compare and report commands with `--suite S04`.

Use Python 3.11 or newer. These commands work from the checkout. An optional installation via `python -m pip install .` inside a virtual environment also exposes `lts-research` in place of `python -m lts_research`. Packaging may fetch build tools. The runner has no third-party runtime dependencies. S01 covers offline replay. [S02](sprint-02.md) covers configuration and run previews. [S03](sprint-03.md) checks the imported graph, exact paths, ready tasks and brief sizes. Use the same verify, compare and report commands with `--suite S03`. The S03 runner generates its own fixtures.

```sh
python -B tools/test_tiers.py core
python -B -m tools.studies.offline_bench bench verify --suite S01 --offline
python -B -m tools.studies.offline_bench bench fixtures --directory .cache/s01
python -B -m tools.studies.offline_bench bench verify --directory .cache/s01
python -B -m tools.studies.offline_bench bench compare --suite S01 --baseline reference --candidate current --offline --output .cache/result.json
python -B -m tools.studies.offline_bench bench report --input .cache/result.json
```

All commands run offline. S01 accepts a fixture directory. S02 uses a temporary settings database for `bench verify --suite S02` and `bench compare --suite S02`. Check its saved measurements with `bench report --suite S02 --input FILE`. CI checks the exact descriptor hashes against audited token counts. A changed payload requires a new tokenizer audit. Choose unused destinations for fixtures and results. To identify a measurement, pass the full Git SHA to `compare --revision`. Exit codes are 0 for success, 1 for invalid evidence or file errors and 2 for a missed performance gate or invalid command syntax. CI gates on deterministic correctness. Run the timing comparison on a stable reference host before closing a sprint.

The [generator](../tools/studies/fixtures.py) produces UTF-8 files with seed 173. The [frozen reference](../tools/studies/reference.json) pins each SHA-256, full-scan answer digest, session totals and negative controls. Check the answer key independently before accepting a new fixture version. Never refresh expected values automatically during verification. The reference uses fixed method order, complete rows in file order, literal substring matching and uncompressed handoffs. Later workload extensions in section 1 belong to their respective sprints.

**Record contract v1.** Each JSONL event carries `v`, session, agent, request ID, kind and data. A request reserves uncached input plus output tokens for one attempt. Reuse its ID for delivery retries and allocate a new ID for a separately charged call. Keep the same task ID for another attempt on that task. The context pins profile and team revisions, module digest, strategy, mode, local execution and limits. [Request, observation and usage records](../lts_research/ledger.py) define the remaining fields.

The single writer accepts a request first. Success requires matching evidence before completion. Usage may precede or follow termination. Release the slot on termination and the budget reservation only after both termination and complete counters. Late observations stay outside accepted evidence. Report unknown totals and measured coverage if usage is missing. For cumulative sources compute `Usage.delta` on adjacent snapshots from one ordered stream before submitting a usage event. The fixture provider uses per-call counters. Schema, tool and handoff costs already included in input are never added again.

The v1 measurement file contains a result and the SHA-256 of its canonical JSON (sorted keys, compact separators, UTF-8). The report command checks integrity, reference identity and timing decisions. The checksum detects accidental corruption and provides no authentication. Share only synthetic aggregates. Raw inputs stay outside reports. See the [measured reference](sprint-01.md).

<a name="performance"></a>
## 3. Measure performance on comparable runs

- Record commit, OS, CPU, memory, runtime versions, provider versions, profile ID and revision, effective module digest, research mode, search strategy, requested and effective Lean access, dataset hash and seed. Vary only the setting under study. Run baseline and candidate on the same machine, alternating their order. Report Windows and Linux separately. Do not mix local CPU work with external service latency.
- Measure profile selection, save and reopen separately from startup. Check that disabled modules incur zero launches and zero schema tokens. For [S07](sprints.md#s07), measure permission handling with a simulated backend. Only in a separately authorized environment, compare the same drafting tasks with local Lean off and on. Report cold launch, warm diagnostic latency, peak memory, teardown, schema and diagnostic tokens, retries and final evidence. Keep simulated results separate from live timings. Local diagnostics never count as verified progress.
- For warm operations, warm up five times and measure at least 100 calls per case or 20 repetitions per query in the sixteen-query suite. For fresh processes and large batch jobs measure 20 independent runs. Define cold as a new process with a documented disk cache state. Include index creation only in import or rebuild tests.
- Report median, nearest-rank p95, sample count, peak resident memory, read and write volume and upstream request counts. For a long soak test report the time series, maximum, final worker count and errors instead of a percentile over a single run.
- When a timing misses its target, rerun the same comparison twice and publish all runs. Treat two misses in three as a performance failure. Investigate noisy measurements before changing a limit. Block a release on any incorrect result, private-data leak, forbidden invocation or false verification.

## 4. Count tokens at the right boundary

| Quantity | Calculation | Use |
|---|---|---|
| Payload tokens | Count the exact text delivered to the agent with the same pinned tokenizer, initially `o200k_base`. Include schemas when exposed, summaries, details, retries and handoffs. | Deterministic output comparisons. |
| Uncached input | Provider input minus cached input only if provider input includes cached reads. Keep unknown fields null. | Session cost comparison. |
| Session measure | Sum uncached input plus model output over unique calls from the lead and all specialists. Report cached input separately. | Primary token-efficiency metric. |
| Tokens per success | All measured session tokens across the evaluation, including failed cases, divided by distinct successful tasks. | Detect cheap failures and costly retries. Undefined if the denominator is zero. |
| Verified research yield | Distinct officially verified root closures per measured weekly percentage point. Separately report verified useful reductions per fixed budget, independent review coverage, correction rate and points. | Evaluate actual scientific progress when evidence is available. |

Deduplicate by session, agent and request ID. For cumulative counters take validated deltas. Do not add tool text again if provider input already includes it. Do not add reasoning tokens again when included in model output. Use a separate line for unattended infrastructure work and record paid credits as zero only when verified. Report coverage as measured calls divided by expected calls. Missing material usage makes the aggregate comparison inconclusive.

For any reduction target calculate `100 × (baseline total − candidate total) / baseline total` over the same tasks. Declare an undefined result for zero baseline. Always publish both totals. For example, a 500-token shortlist followed by 2,000 tokens of details costs 2,500 tokens. It loses to a 2,200-token full page. Use independently scored completion and evidence coverage to decide whether two results are comparable.

<a name="prospective"></a>
## 5. Separate faster software from better research

**Offline evaluation.** Reserve at least 30 unseen tasks across at least five problem families for S10, separate from development fixtures. Split by root, shared construction and time. Keep all descendants of one root on the same side. A reviewer who did not author the route scores completion and critical omissions from the original question before seeing which configuration produced the answer. Count cancellations and timeouts. Do not treat a replayed verdict as a newly solved problem.

The [S09 evaluation plan](prospective-v1.md) freezes the planning assumptions. Advice remains disabled.

**Prospective evaluation.** Before S09 advice can influence decisions, define the primary objective, minimum useful effect, sample size justified by pilot variability, fixed review date, stopping rule and handling of delayed verdicts. Use distinct eligible roots, stratified by family and difficulty and randomized under equal allowances. Never duplicate a live claim. The prototype's illustrative minimum of 20 roots per arm is not a study-size calculation. Separate accepted reductions from root closures and track whether a reduction belongs to a live branch.

**Decision.** Keep observation mode when there are too few outcomes, missing usage, substantial differences in access, failed review or uncertain gains. Any recommended change must be limited to the tested scope, reversible and explicitly reviewed. A new recommendation cannot grant tools, alter spending limits or replace independent verification.

<a name="team-evaluation"></a>
### Team evaluation

**Compare whole teams.** Use the same held-out offline tasks for Solo, Balanced and Advanced. Rotate the order across tasks. Reset caches, Vault copies and contexts between arms. Keep module grants, mode, strategy, source revisions, tool versions, time and total token and allowance limits equal. Split the budget among all workers. The template's model mix and concurrency are part of the treatment. A result here cannot identify the effect of one model. For live trials use the distinct-root protocol above.

**Isolate one choice.** Hold the team and task fixed and vary one specialist's model, reasoning level or concurrency limit per comparison. Use the same accepted input and outcome criteria. Distinguish tool latency, queue delay, first useful result and total wall time. Compare serial and parallel execution only when the questions are independent. If the host applied another setting, report the mismatch and exclude the pair from causal claims.

**Score independently.** Use a separate blinded evaluator for every arm, including Solo. Report evaluation costs separately and uniformly. Include all in-run review costs in the team total. Preserve missing independent checks, cancellations, wrong answers and delayed verdicts. A self-check or replay cannot generate official credit.

| Report | Required breakdown |
|---|---|
| Team and workload | Pinned team and profile revisions, study arm, task family, method, selected skill, requested and effective models, efforts and maximum active agents |
| Time and resources | Time to first useful result, p50 and p95 elapsed time, concurrent slots, peak memory, failed starts and external reads |
| Tokens | Per-role and total uncached input plus output, cached input, brief and handoff size, retries, unused results and coverage of usage records |
| Quality | Independently correct outcomes, missed critical errors, duplicate investigation rate, remaining obligations and review coverage |
| Yield | Total measured tokens per successful reduction, distinct verified results per measured weekly allowance point and official closures separately |

Count repeat investigations with the same target, assumptions, mechanism and inputs divided by all investigations. Label deliberate independent checks separately. A zero denominator or missing required usage makes a ratio unknown. Predeclare acceptable quality, costs and the minimum useful effect. Keep the existing choice if a faster team loses critical evidence or the comparison remains inconclusive.

## 6. Sprint scorecard

Use the [S01 result envelope](sprint-01-results.json) for machine-readable measurements and the following template for the reviewed interpretation. Preserve the schema version, suite, reference digest and candidate revision when extending the suite-specific measurements. Use one immutable report per candidate commit and link the accepted one from the sprint checklist. Public reports contain aggregate or synthetic evidence only.

```markdown
# Sxx · Short description
- Baseline and candidate commits, date, reviewer
- Profile and team revisions, effective modules, roles, concurrency, research mode, search strategy and local Lean access
- Requested and effective model and reasoning per role, delegation failures and usage coverage
- OS, hardware, runtime and model
- Fixture manifest hash, seed, cache state, sample sizes
- Demo and evidence links, negative control, live verification boundary

| Check | Target | Baseline | Candidate | Sample / coverage | Verdict |
|---|---|---|---|---|---|
| Correct outcomes and critical errors | | | | | |
| Cold and warm p50 / p95 | | | | | |
| Peak memory, I/O and network calls | | | | | |
| Response tokens including expansions | | | | | |
| Uncached input, output and cached input | | | | | |
| Correct tasks and tokens per success | | | | | |
| Official closures and useful reductions | | | | | |

- Decision and evidence for each missed or unmeasured target
- Enabled scope, withheld capabilities, rollback and next test
```

Use **pass**, **fail**, **unmeasured** or **not applicable** with a reason for each row. A sprint can deliver a bounded feature with its unverified integration disabled. A failed correctness or permission check cannot be waived by a performance improvement.
