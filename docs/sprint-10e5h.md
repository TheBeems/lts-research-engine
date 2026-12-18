# Sprint 10E.5h · Reasoning effort and cache efficiency

## Five reviewer variants

Hypothesis. A cheaper requirements pass with selective escalation can reduce measured net tokens per correct verdict without missing more invalid proofs. Compare the following policies in isolated, ephemeral, tool-free Codex threads. Keep production settings unchanged.

| Variant | Model | Independent requirements | Review | Unresolved cases only |
| --- | --- | --- | --- | --- |
| A | GPT-6.2 Sol | Max | Max | None |
| B | GPT-6.2 Sol | High | High | None |
| C | GPT-6.2 Sol | Medium | High | Max |
| D | GPT-6.2 Sol | Low | Medium | High then Max |
| E | GPT-6.3 Astra | Medium | High | Max |

The synthetic [case bank](../lts_research/review_cases.py) has ten examples each for lemma transfer, reduction, gaps, witnesses, static Lean diagnostics and strategy. It includes sanitized analogues of earlier indexing, predicate mismatch, natural subtraction, aggregate versus pointwise and finite extrapolation errors. No private problem file, model response or original Vault note is bundled. Each item has a frozen answer and grading reason. The balanced screen contains twelve examples, development has 36 disjoint examples and holdout has twelve. Keep evaluation cases and their grades out of prompts during development. These are short, curated tasks. They cannot establish proof acceptance, live scientific yield or performance on an unseen field.

Preview a fixed plan with `python -m lts_research.review_screen --split screen --seed 17`. The plan records the case and protocol digests and randomized order. Arm identity and grades are unavailable to each reviewer. All five receive identical questions and proposals in the same order. Only a complete, measured requirements answer unlocks proposals. Each arm handles a block of cases in one context. A follow-up sees only the IDs it marked UNSURE, on that same thread. Neither the answer key nor the other arms influence escalation. Keep all retries and corrections in the cost. Cases within a thread share context and are not independent replications.

Before live use, verify authorization, reserve, remaining allowance and signed-in settings. Supply `--live --output private/new-run.jsonl` with a fresh private destination. Use `--reserve` in weekly percentage points and `--cap` for the **remaining** authorized net tokens across all splits. The default reserve is 20 and the per-invocation maximum is 150,000. Run one journal at a time. Never reuse the full cap after an earlier run. The same 15,000-token headroom and asynchronous accounting limitations as the effort probe apply. Stop new turns after 45 minutes. A review turn has a six-minute host timeout. A transport or settings failure requires reconciliation. Never automatically repeat a pending request.

The private journal includes final model responses for reason inspection. Keep it outside version control. The model-blind scorer uses only case labels and final verdicts. Count OK on an invalid argument as a missed error and BAD on a valid one as a false rejection. UNSURE earns no credit. Report these separately. Missing or malformed responses make the comparison incomplete. Net includes initial and continuation input less cache reads plus all output, including reasoning. Durations sum model turns and exclude host setup. Report cold-start sensitivity separately because fresh threads may still share provider caches. Do not select a default from a single screen. Roll back by discontinuing the standalone command.

## Reviewer startup and follow-up cache

Hypothesis. A fixed reviewer instruction block and an evidence-first message with host identifiers kept outside the prompt improve first-turn reuse. Keep the same Sol 6.2 Max effort, stable role instructions, empty tool and skill lists, and isolated fresh threads for each case. Test the message layout separately. No context is carried between assignments. Every second turn must remain on its original thread.

### Opt-in handoff

For a screened proposal, add `"reviewLayout":"stable-v1"` to the proof_reviewer session reserve request. The adapter returns reviewContext, its digest and message. Use the fixed developerInstructions once when starting a fresh read-only reviewer. Pass the message as the first user turn. Do not copy the host envelope, caller's question, proposal, Vault or prior transcripts into that turn. Bind the task and session in the host. Keep all existing isolation, budget and role checks. This layout supplies neither tool schemas nor skill bodies. Keep extra evidence on demand through authorized follow-ups. No access is granted by a handoff.

The packet preserves the exact statement, definitions, declaration, revision, source and pin. Oversized messages are refused without truncation. For a larger target select the existing full route deliberately. Use the standard measured requirements turn, session revise, proposal digest and correction protocol. Never assume a cache hit when reserving tokens. The standard message stays the default. To roll back, omit reviewLayout on future reservations.

### Paired synthetic protocol

Preview offline with `python -m lts_research.effort_probe --review-cache --seed 17 --cap 100000`. The usual separate preflight and live authorization rules apply. Supply a new private journal for each authorized run. Four interval exercises are each assigned to both layouts in counterbalanced order. The control serializes the standard fields plus a declaration to match the available evidence. The alternative uses the same packet builder as session reserve. Both use a fresh marker, a common synthetic output instruction and a deliberately incomplete argument withheld until the follow-up. Check the two required boundaries first and then identify the omitted endpoint from the proposal. This narrow exercise does not assess general proof quality.

Only complete matched pairs enter comparisons. Charge all measured turns to the budget, even in unmatched cases. A failed requirement, marker or settings check stops dispatch. The performance targets for the alternative are at least 40% first-turn cache, at least 85% follow-up cache and at most 9,000 median first-turn net tokens. Report targetsMet only with four complete pairs. These checks do not change production defaults.

### Live reviewer observations

18 December 2026, seed 17. The private pilot observed 15 of 16 planned turns on eight isolated threads. The 15,000-token headroom stopped the experiment at 89,711 net tokens within the 100,000 cap. All 15 observed settings and marker checks passed. All seven supplied proposals had the omitted endpoint identified. Both first-turn variants had zero cached tokens in every observed thread. No marker leakage was observed.

| Three complete pairs | Control | Stable |
| --- | ---: | ---: |
| First-turn input tokens | 28,969 | 28,851 |
| First-turn cache | 0% | 0% |
| Median first-turn net tokens | 10,251 | 10,316 |
| Follow-up cache | 93.16% | 91.69% |
| Combined net tokens | 33,891 | 34,267 |
| Sum of turn durations | 64.95 s | 66.12 s |

The partial fourth pair cost 21,553 net tokens. It is included only in the experiment total. Matched input fell by 118 tokens on first reads, yet total net cost increased by 376 tokens (1.11%). Small samples and variable reasoning costs rule out a reliable savings estimate. The first-read goals were missed in the observed pairs. Keep the default. The results do not isolate an effort effect or a provider caching policy. Before reconsidering the default, compare fixed effort levels on the same blinded tasks with independent quality checks.

For one fixed synthetic marker the initial message was 730 bytes in control and 643 bytes in stable. Warm local construction across 200 runs took 12.9 and 20.6 microseconds median respectively. The process caches only the installed instruction text. It never caches evidence or answers.

## Synthetic effort probe

Hypothesis. An effort change between turns can retain context on the same thread. Cache reuse may still fall. Falsify the first claim by checking a random per-case marker and the host settings after each turn. Falsify a cache benefit by comparing matched follow-up costs, cache ratios and latency. These arithmetic checks cannot determine proof quality.

Run `python -m lts_research.effort_probe` for the offline plan. No host starts by default. Use `--preflight` for signed-in catalogue, tool inventory and quota checks without any model turns. This standalone experiment has no role in the research scheduler. It never changes team settings or the learning policy.

Only with a separate live budget and sufficient weekly balance, run the following in a private environment with the installed engine. Choose a new output file. Use the actual authorized reserve.

```text
python -m lts_research.effort_probe --live --reserve 20 --cap 60000 --seed 17 --output private/effort.jsonl
```

The experiment uses GPT-6.3 Astra and GPT-6.2 Sol with standard service, synthetic arithmetic and an identical table. Within each block the order is randomized by seed. The full schedule contains 42 turns across 22 isolated ephemeral threads. The ceiling may stop the experiment after a subset.

| Arm | Thread | Requested effort |
| --- | --- | --- |
| A | Same | High, High, High |
| B | Same | High, Medium, High |
| G | Same | High, Medium, omitted to check inheritance |
| E | Fresh on each turn | High, High, High |
| F | Fresh on each turn | High, Medium, High |
| C | Same | Medium, High, Max |
| D | Same | Max, Medium, Low |

Use the last complete JSONL snapshot. Expect the original marker on a continuing thread and NONE on fresh follow-ups. No answer or marker text enters the journal. Both settings and arithmetic must pass. Comparisons are test minus control on turns two and three for complete pairs within each model. Compare B against A and F against E for switching. Compare E against A and F against B for fresh threads. Cache ratios weight input tokens. Different histories, warm caches, quota rounding and single samples preclude causal or statistical conclusions.

The host must be signed in, with no paid credits available. Check the weekly balance before each thread and turn. Stop on the reserve, window change, unsupported settings, unexpected access, failed recall, incomplete receipts, timeout or insufficient headroom. Reserve 15,000 net tokens before each turn and stop new work after 25 minutes. Interrupt on a reported overrun. Counts arrive asynchronously and the host cannot enforce an exact provider-side token ceiling. Do not start when an absolute invoice cap is required.

The host must supply usage after the last answer or completion. The adapter keeps the current turn bound across the settings reply and drains late events until 250 ms of quiet within five seconds. This is a bounded check on an ordered stream. A missing terminal receipt or a subsequent unbound event stops the experiment.

Exit 2 indicates a partial budget or time stop. An error or pending journal entry needs reconciliation. Treat observed costs as a lower bound. Never automatically repeat a lost request. Keep the journal and include earlier spending before approving a further trial. To roll back, stop using the standalone probe. Production defaults stay fixed.

## First live pilot

18 December 2026, seed 17. The operator explicitly selected zero reserve for this experiment. Exhausted quota remains a hard stop. The probe completed 24 of 42 turns on 12 threads. The 15,000-token headroom stopped dispatch at 53,357 net tokens within the 60,000 cap. All 24 setting, arithmetic and marker checks passed. Across 247,792 input tokens, 194,782 were cached. Output included 19 reasoning tokens out of 347. No proof quality inference follows.

| Model | Follow-up cache A | Follow-up cache B | B minus A net tokens | Extra fresh thread costs |
| --- | ---: | ---: | ---: | ---: |
| Astra 6.3 | 89.049% | 89.040% | +4 | E minus A +1,483 |
| Sol 6.2 | 90.787% | 90.806% | −12 | F minus B +18,656 |

Both hosts inherited Medium in G. The two fresh follow-ups in Sol F each missed cache entirely. These are single observations. Astra F, Sol E and both C and D arms were not reached. The pilot supports testing reviewer startup independently of changing the effort setting.

## Per-turn measurements

Hypothesis. A role's cumulative counters can recover the same net cost as individual host receipts. A decreasing counter, repeated turn, missing report or changed baseline can invalidate that claim. Reject inconsistent reports, mark missing metrics unknown and compare independent totals before using any findings.

Run `lts-research telemetry run1.json run2.json` on private, ordered perRole reports from separate runs. Use `--details` for individual rows. Each report contains one fresh thread per role starting at zero. Use a single copy of each run. Identical file digests are rejected. The adapter cannot detect omissions or differently encoded copies. The following example describes one turn.

```json
{"perRole":{"reducer":{"model":"example","effort":"high","turns":[{"phase":1,"seconds":0.1,"input":100,"cached":30,"output":30,"reasoning":5,"net":100,"cumulativeNet":100}]}}}
```

For native projects use `lts-research --project . session turns` to read the latest local session's recorded turns, including lead activity. The existing session meter stores a separate cumulative baseline for each turn. Repeated and late counter updates replace the current observation until the next turn. Drain notifications before using final counts. Open turns give provisional counts only. Earlier sessions retain their original aggregates. Check unavailableTurns for missing historical rows. Missing or manually recovered counters cannot reconstruct per-turn cost. Session status continues to omit the detailed records.

After draining a completed measured turn, a trusted host can pass a JSON file to `session confirm FILE` with session, thread, finalTurn, model and effort. Supply the actual thread/read settings before the next turn. This checks host-reported settings against the fixed assignment. Stop and reconcile on mismatch. The corresponding effectiveEffort field remains null without that confirmation, including on historical replay. A settings observation cannot attest to internal model computation.

Net equals input minus cached plus output. Reasoning is a subset of output. Cache ratio divides summed cached tokens by summed input. Duration sums per-turn elapsed milliseconds, including concurrent work. Native timing measures local receipt intervals. Use first turns to study startup and followUp for continuation. Neither these counters nor a missing weekly measurement determine actual account cost.

For session turns, observed sums available measurements, including provisional readings. Total stays unknown if a participant lacks metering, a counter is missing, a turn is open or records predate telemetry. Inspect unmeteredRoles separately from unavailableTurns because the number of manual turns is unknown. Use session status for settled costs.

Keep detailed records local. No prompts, proposals or reasoning text are exported by these commands. The meter requires no new permission, API or model call. To roll back, retain local reports and use the prior version for new sessions after closing the active one.
