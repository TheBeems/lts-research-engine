# Sprint 10E.5h · Reasoning effort and cache efficiency

## Paired role results

On 18 December 2026 both policies returned eight valid answers on twelve author targets. Each passed all six controls and two of the six cases without a matching pinned proof file. Both also judged all six fixed proposals correctly with sound reasons. **No new official contribution or award was measured.** The private study tests research and review behavior. It cannot estimate a rate of accepted submissions.

The [aggregate report](sprint-10e5h8-results.json) binds the study digest and [upstream revision](https://github.com/lefttosolve2/open-math-agents/tree/8fdc1aa75fda4b2569375a918fc94dd3cbafa6be). All twelve R1.H1 roots were disjoint from the previous fourteen. The trial retained the original H1-specific reviewer prompts throughout. The merged interface generalizes the wording to the selected hypothesis. The three invalid proposals included an unjustified application of Bertrand, a forbidden endpoint and a zero witness.

### Comparable tasks

The eight author pairs and six reviewer pairs below have complete counters on both sides. Model time is the sum of confirmed turn durations. Credits use the frozen Standard rate card. Net tokens equal input less cached input plus output.

| Role | Policy | Valid on matched pairs | Net tokens | Model seconds | Estimated credits | Initial cache hits | Score |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Author | Sol High twice | 8/8 | 54,123 | 385.30 | 6.221 | 5/8 | 95.84 |
| Author | Astra Medium then High | 8/8 | 18,706 | 201.19 | 11.711 | 8/8 | 91.09 |
| Reviewer | Sol High twice | 6/6 | 29,045 | 104.87 | 2.527 | 5/6 | 96.00 |
| Reviewer | Astra Medium then High | 6/6 | 9,835 | 70.83 | 4.327 | 6/6 | 91.07 |

At equal full-result count Sol cost 46.9% less for author work and 41.6% less for review. Astra used 65.4% and 66.1% fewer net tokens and took 47.8% and 32.5% less model time respectively. Across all author starts initial cache hits were 8/12 and 12/12. Repricing only the first-turn cache hits at full input rates yields 8.361 versus 22.017 author credits and 4.272 versus 11.915 reviewer credits. Sol remains the advisory choice for both roles. This sensitivity calculation cannot simulate cold latency.

### Work outside complete pairs

- Sol timed out on four author tasks. Astra timed out on one of those and returned three partial arguments on the others. Both timed out on A302334. The sublinear exceptional-set argument on A175402 leaves individual exponents open. A187563 still needs a uniform twin-prime estimate. A204814 lacks a proof of the required additive bound. These partial results earn zero in the full-result count.
- Two independent exact implementations matched 6,349 ordered witnesses on four finite targets. A164338 covered all 5,000 seeds by index 60. Its source already mentions this range. R2 has a separate 300-seed step. The A239546 reduction also describes a prior proof. Neither result establishes novelty or closes its parent.
- The 38 jobs took 1,546 seconds including two primers. The research round including discovery and review took 32.6 minutes. Of 76 attempted turns, 71 returned final counters. Measured totals across jobs are **lower bounds** of 156,302 net tokens and 37.993 estimated credits, including 12,040 primer tokens. Five interrupted turns lack final totals. Lead and specialist usage are unavailable. The observed balance moved from 12% to 10% during concurrent work. No per-model weekly cost follows. Paid extra credits were zero.
- Replaying all 256 persisted prefixes of the per-task measurement streams preserved the last confirmed counters and kept interrupted totals unknown. The first in-memory pass took 5.015 ms and the median of 50 warm passes was 5.635 ms. This checks accounting after a cut, without testing automatic process recovery.
- Private Vault readback reproduced the digest and advice from 64 rows. The earlier 24 reviewed observations were augmented from original evidence with one partial result, two interruptions and one unstarted job. The current 36 scored jobs exclude primers. Historical author advice from eleven complete pairs favored Sol. There was no prior reviewer recommendation.
- The [official profile](https://lefttosolve.com/a/TheBeems#proofs) and [second page](https://lefttosolve.com/a/TheBeems?proofs=2#proofs) recorded eleven verified steps, 18 awarded points and 74 held. All eleven paths were present on the pinned upstream tree. Some PR file-list requests failed. No record maps to this private trial. Held points, review accuracy and historical acceptance never count as new awards.

### Longer runs

Use supervised rounds of at most 60 minutes. Recheck balance, stop conditions, exact source pins, previous attempts and lease state before each round. Preserve a closeout margin. Start with Sol for bounded work and routine review. Consider Astra for a different method on difficult cases where a partial result has value. Keep Observe and require a separate authorization for delivery. Test host restart, lost final usage, duplicate dispatch and budget enforcement across rounds before unattended operation. Validate a real submission cohort before optimizing for points. No production default changes.

## Role and Vault study

Sprint 10E.5h.8 asks whether the cheaper policy retains quality on unfamiliar problems and whether the same choice works for review. A missed endpoint, an unsupported proof or a wrong review verdict can disprove that expectation. Primary outcomes are verified LTS steps and awarded points per isolated weekly percentage point. A private trial measures intermediate results only.

### Protocol

Freeze the target statements, definitions, revision, review proposals and answer key before dispatch. Compare B (Sol High twice) and E (Astra Medium then High) at Standard speed. Use a fresh thread per job. Give each model one identical primer, account for it separately, then use `policy_study.paired_order` within each role. The first model alternates across targets. Identical schedules cannot ensure identical cache hits. Count first-turn hits and repeat the credit calculation charging first-turn cached tokens as fresh input. This sensitivity check leaves elapsed time unchanged.

The registered trial has twelve new OEIS roots, six with a proof file as positive controls. Both models attempt each hypothesis without seeing existing answers. Reviewers assess the same six fixed proposals, three valid and three flawed. Use `adaptive.trial(..., proposal=text)` to derive requirements before revealing the proposal. Demand the right verdict and sound justification. Blindly grade author responses and reproduce finite checks independently. Keep proof of a hypothesis, closure of its parent and official verification separate.

Limit each job to 90 seconds and 20,000 net tokens, with no Max retry. Stop dispatch before 48 minutes, at 400,000 net tokens including reservations for interruptions, at 8% remaining from a 12% opening balance or on uncertain authorization, meter or allowance. Include closeout in 60 minutes. These are study limits. Production settings, Lean, public submission and spending permissions are unchanged.

### Replaying advice

Use `tools.studies.policy_study` from an authorized operator process. This API has no automatic dispatch. Keep learning on Observe.

1. Select the reviewed v1 references explicitly. `historical(vault, refs)` reads author records from the local Vault. Keep interruptions and unstarted jobs explicit when reconstructing a complete schedule. An interrupted counter is a lower bound and belongs in the private event journal.
2. For new observations use a SHA-256 study digest and a pin digest covering the exact source packet and any review proposal. Include role, target, family, arm, grade, turn count, milliseconds and cumulative input, cached input and output once per task. `firstCached` is part of total cached input. Leave it null for unknown history. Inspect `encode(rows)` before any authorized publication. Only the closed metric schema for OEIS hypotheses is supported. Preserve raw prompts, responses, IDs and private evidence locally.
3. With explicit permission, call `propose(remote, parent, rows)` on an identity-checked private `archive_remote.Remote` at the selected research-vault head. Review the single metrics file and squash the archive PR separately. The path is write-once. Pin the reviewed commit and SHA-256 of the bytes. `read_remote(remote, commit, expected)` verifies the blob and schema. Disable by omitting the call or revert to a prior local selection.
4. Call `compare(rows, "author", exclude=current_root, family="finite")` or select `"reviewer"` independently. Repeat with `cold=True` to remove known initial cache discounts. Exclude the current root across paths. Freeze advice before evaluating a holdout. Never infer advice for unmeasured roles.

Only paired, fully metered observations from the same pin and study enter the score. Invalid or incomplete arguments earn zero. A valid answer earns 70 plus 20 times the cheaper cost divided by its cost plus 10 times the faster duration divided by its duration. Rank by valid count first and then mean score. A policy with fewer valid results over all available jobs cannot win. Abstain on ties, no successes or fewer than two pairs. Report unpaired observations and missing coverage separately. Small samples and unknown cache history limit interpretation.

Use `verified_outcomes(records, links, weekly_drop)` only after independently checking the official profile, PR and source. Bind an award to the exact target, PR and Git blob in the trial manifest. Keep held credit and historical results outside trial awards. Leave the rate unknown without matched evidence and an isolated positive denominator.

The local baseline on 24 existing observations (8,225 bytes) took 1.30 ms on first parse, validation and author comparison, 0.77 ms median and 1.60 ms p95 over 300 warm runs. One separate tracemalloc run peaked at 38,590 bytes. These measurements exclude transport, import and model work. Local scoring consumes zero model tokens.

## Adaptive field trials

Sprint 10E.5h.7 tests whether an independently approved change of method can justify a Max retry within a fixed task deadline. Expect Sol High to cost less and Astra Medium → High to finish sooner. Check valid results before speed or cost. A missed endpoint, unsupported claim or timeout counts against the scheduled task.

### Vault advice

`python -m tools.studies.adaptive ARCHIVE REFS.json ROOT FAMILY METHOD --objective credits` reads an explicit list of private Vault references. Choose `time` for the fastest historical route. The command has no dispatch capability. A disabled archive (`advise(None, ...)`) returns no recommendation and incurs no reads. Learning remains on Observe.

Use `adaptive.record` with an authorized writable local archive, the full Vault pin, family, method, policy, independent grade, Standard-speed turn deltas and frozen study ID. Supply complete paired tasks including failed attempts. Retain timeouts separately. The compact record stores the model, effort sequence, aggregate counters, duration and grade. No prompt or answer text enters the record. Select references before testing new roots and preserve them for rollback. Recompute advice only for subsequent studies.

The scorer checks both blobs and records, matches family, method, exact historical pin, study and policy, excludes the current root and rejects duplicate root/arm entries. It abstains below two distinct pairs, on ties and when neither policy succeeded. Compare number of valid results first, then summed estimated credits or duration at equal sample size. An incomplete pair cannot establish a preference. History quality, grade validity and representativeness require independent review.

### Authorized trial interface

Use `adaptive.trial` with a disposable tool-free probe host, explicit arm and pinned packet. Supply a durable append callback for a new journal per task, an allowance and permission guard that raises on failure, and an independent route decision callback. The operator owns all dispatch and budget decisions. No live CLI or production default is enabled.

- The task has a 150-second default shared across setup, route, solution, decision and retry. Shorter host limits still apply. The guard checks before starting the thread and each turn. The host checks its deadline on RPC sends and waits. External callbacks must return promptly. The 20,000 net token default is enforced at host updates, so late usage can exceed the threshold.
- Policy E may request Max only following GAP, with at least 45 seconds left, one different method from `METHODS`, a concrete step, a separate falsifying test and explicit approval. The retry has at most 45 seconds. The operator must check substance. Missing approval ends the task without escalation. Policy B stays at High.
- Save pending starts, cumulative usage notifications, confirmed receipts and terminal status. `adaptive.recover(events)` reads a single ordered trial stream. It keeps the latest counter value and confirmed cost separately. Never sum cumulative snapshots. A missing terminal receipt leaves total usage unknown. The adapter requests interruption when a started turn is still active. Close the host, reconcile and never blindly retry. No intermediate usage is recoverable if the host emitted none.
- Freeze recommendations and assess them on later roots. Run both arms on identical packets, randomize or counterbalance starting order and grade anonymized answers. Compute the advisory selection from the corresponding measured runs. This reuses observations and cannot establish how a standalone routed run would cache prompts. Report official awards and acceptances per weekly point only after separate authorization, exact evidence and allowance isolation.

## Adaptive trial results

**Sol High remained the least expensive policy.** On five roots where both models started, selecting the Vault's preferred run would have cut elapsed task time by 18.3% versus Sol and used 29.6% fewer net tokens. It would also have cost 26.6% more estimated credits. The policies produced the same four valid results. The historical recommendations were replayed on held-out runs, without a third live arm.

| Five common starts | Sol High | Astra Medium → High | Vault selection |
| --- | ---: | ---: | ---: |
| Valid / started | 4/5 | 4/5 | 4/5 |
| Measured net tokens | 37,666 | ≥ 13,374 | 26,506 |
| Estimated credits on receipts | 4.273 | ≥ 8.406 | 5.410 |
| Summed task time | 248.0 s | 216.9 s | 202.6 s |
| Timeouts | 0 | 1 | 0 |

Task time includes setup inside the task, allowance checks, route decisions and waits until completion or cutoff. The timed-out turn has no terminal usage, so Astra's token and credit figures are lower bounds. The allowance guard stopped Sol before A388408. We excluded that root from the paired comparison. All six scheduled targets, missing data and both comparison subsets are in the [aggregate report](sprint-10e5h7-results.json).

On the **four fully completed pairs** each policy returned two correct refutations, one informal proof and one verified finite procedure. Sol used 21,235 net tokens and 2.454 estimated credits against Astra's 8,974 and 5.083. Sol cost 51.7% less. Astra took 86.9 seconds against 145.4 seconds. The different mix of hard tasks and initial cache hits precludes a trend claim across sprints. Initial cache misses affected Sol on A084562 and A160433 and Astra on A388408.

### Interruption and coverage

The study opened at 15% remaining. The account reached 14% before the first model start and 13% before the last scheduled Sol thread. The guard prevented that dispatch. Of twelve scheduled jobs, eleven started and ten finished. The 22 confirmed turns used 65,093 net tokens and 20.337 estimated Standard credits. One Max retry remains unmetered. Supporting roles and total token usage remain unknown. No paid credits or public submissions were used. Official acceptance and awards remain unknown. Weekly efficiency remains unattributable.

Astra High on A160433 proposed counting survivors after a sieve in place of its first interval argument. An independent decision authorized a different step and a specific falsifier. The retry timed out at 45 seconds. The host emitted no usage event inside that retry. We recovered both earlier receipts and preserved the High answer for separate review. The previous trial allowed 420 seconds on a different problem. The new retry limit is 375 seconds shorter. One timeout cannot establish the value of Max. On A388408 the remaining time was below the required 45 seconds and no retry started.

The Vault choice was frozen before dispatch. The first implementation grouped dotted IDs correctly but could confuse slash-delimited hypotheses with separate roots. The reviewed implementation uses the repository's shared problem parser. Replaying all six recommendations reproduced the original design digest.

### Design and interpretation

On 18 December 2026 we selected six first hypotheses from existing R1 reductions on [the pinned upstream revision](https://github.com/lefttosolve2/open-math-agents/tree/6cac15c98bf21ca9a191d806099caecc94a8a3ee). Each root is distinct from the eight in the previous trial. The holdout is a deliberate mix of edge cases, finite verification, a structural proof and challenging number theory. A brief already flagged the zero case on A084562. These are new benchmark inputs for the two policies. Previously known mathematics earns no new credit here.

The operator checked the statements, briefs, Wiki frontier and Git blobs. Author packets contained the statement namespace and exact H1, assembled as in the previous field study. They excluded desk notes, earlier attempts, grader criteria, Vault text and competing answers. A reviewer derived a rubric before seeing anonymized answers. Static feasibility review checked separate sibling obligations. Local Lean stayed off.

We froze 14 fully metered, independently reviewed task outcomes from 10E.5h.6 in an isolated local Vault. Five matched historical pairs used structural deduction and two used finite enumeration. The unmatched pair was excluded. Before dispatch, we chose to maximize verified results, then minimize credit estimates on structural tasks and time on finite tasks. This selected Sol High on four tasks and Astra Medium → High on A084562 and A162417. Six lookups over those records took 8.99 ms median and 11.59 ms p95 over 100 warm passes on the corrected version with 38,773 bytes peak traced Python allocations. Advice used zero model tokens.

We scheduled both policies on six inputs in counterbalanced blocks of three. Each started task used a fresh tool-free thread and cumulative metering. The budget was 150 seconds and 20,000 net tokens per task, including any independently approved Max attempt of up to 45 seconds. The study allowed 160,000 measured author tokens and no further starts at 13% remaining. The private controller flushed journal events to disk, preserved interruptions and closed the host between jobs. The advisory column reuses the observed run for each preselected policy. Standalone cache behavior could differ.

The author window lasted 604.4 seconds within a 19.4-minute research round. Astra's sixth task added 14,053 net tokens, 7.658 estimated credits and 124.5 seconds outside the comparison. The ten fully measured outcomes were retained in the isolated local trial Vault. The incomplete retry and missing dispatch remain in the journal.

### Independently checked mathematics

- [A084562.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a084562.R1.lean) excludes zero from its proposed list. Zero is even and has zero partitions into two odd primes. Independent checks of all 1,001 even inputs through 2,000 found zero as the sole discrepancy. This says nothing against the original upper bound of 68.
- [A350856.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a350856.R1.lean) demands a prime triple in every interval of some fixed width C. The C+1 integers starting at (C+2)! + 2 are all composite. This refutes the bounded-gap hypothesis and leaves infinitude open.
- [A162417.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a162417.R1.lean) compares consecutive primes bracketing each square for n from 2 through 100. Two independent computations agreed on all 99 triples. The smallest margin in the strict inequality was 2. The tail above 100 requires another argument.
- [A390228.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a390228.R1.lean) requires one modulus separating a finite prefix. The coefficient argument must justify increasing the truncation and strict growth. It leaves primality of the least discriminator open.
- [A160433.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a160433.R1.lean) needs a nonempty set of bad offsets and primality of the first offset above one. Establishing only the former does not prove the lower bound.
- [A388408.R1.H1](https://github.com/lefttosolve2/open-math-agents/blob/6cac15c98bf21ca9a191d806099caecc94a8a3ee/reductions/oeis-a388408.R1.lean) requires excluding every exponent other than two. A periodic argument must also cover the higher exponents congruent to two, even though the two primes at exponent two are allowed.

### Partial result on A388408

Astra's modular sieve bounds the upper density of possible counterexamples by **95/966**, about 9.83%. For odd k one of the two numbers is divisible by 5. At zero, 129 is composite. For even k = 2n with n positive, exclude n congruent to r modulo m using each triple (divisor, m, r) below.

```text
(7,3,2) (17,4,3) (11,5,3) (19,9,7) (23,11,3) (31,15,6) (43,21,0)
(47,23,21) (71,35,14) (89,22,10) (113,28,14) (137,34,33) (401,100,9)
```

For each divisor, both 9^m and 128 · 9^r are congruent to either 1 or −1. This gives a proper divisor of at least one candidate throughout the class. Explicit enumeration and independent inclusion-exclusion using the Chinese remainder theorem both leave 5,329,500 out of 27,096,300 residues for n. Multiply by one half for the density among all k. The surviving classes still contain infinitely many exponents. The brief records earlier covering attempts. We make no novelty claim.

### Decision

Retain Sol High for credit-sensitive experiments. Test Astra on bounded tasks with a time objective. Keep the 45-second ceiling and require a justified change of method before any further Max experiment. The advisory selection cost more than Sol and had no quality advantage here. Keep Observe and production defaults unchanged. Before a policy change, compare larger samples with balanced cache starts and separate task families. Collect acceptance and point evidence only for independently authorized, settled contributions.

## Real LTS field study

Sprint 10E.5h.6 compares **authors** on exact hypotheses in public LTS reduction proposals. The earlier synthetic experiment tested review. Freeze a fresh roster before opening model answers. Predict that Sol High (B) costs fewer estimated Standard credits per valid result and that Astra Medium → High (E) uses fewer net tokens. Record model time, cache composition and correctness separately. Any missed assumption, wrong endpoint or uncovered case can disqualify an answer.

### Replay offline

Run `python -m tools.studies.field_study targets.json` for the plan. Add `--evidence evidence.json --reviews reviews.json` for the paired report. Neither command starts an agent. Keep input files private. The [synthetic test](../tests/test_field_study.py) includes a complete example.

1. Supply an even JSON array of unique targets. Each object carries `target` (exact declaration ID), `revision` (proposal head), `statement` and `reduction` (Git blob IDs) and `digest` (SHA-256 of the UTF-8 prompt extract with LF endings). Record the upstream revision separately. Recheck source hashes before dispatch. The plan binds the ordered roster, prompts, schedule and policies.
2. With separate research authorization, use fresh threads at Standard speed. Run B then E on the first half, E then B on the second. Use the module's `RULES`, `ROUTE` plus extract, then `SOLVE`. Only E receives `RETRY` at Max when the first solution reports GAP. Keep the two or three turns on the same thread. Honor the predeclared time, token and allowance limits. Stop on a changed window, unexpected settings or unconfirmed receipt. Never rerun an uncertain turn automatically.
3. Save `plan` and an ordered `runs` array. Extend each planned job with opaque unique `thread` and `answer` IDs, weekly percentages remaining `before` and `after`, reset epoch seconds `reset`, first solution label `initial` and `turns`. For each turn record unique `id`, confirmed `model`, `effort`, `speed` (standard), `durationMs`, `input` including `cached`, `output` including optional `reasoning`, and `net`. Preserve incomplete work and consumption separately in the private journal.
4. Derive a rubric independently. Shuffle anonymous final answers within each target and map answer IDs to `proof`, `refutation`, `finite-verified`, `partial`, `open` or `invalid`. Require both a correct exhaustive method and independent full computation for finite credit. The scorer trusts the review and the host evidence. It cannot authenticate either.

Only pairs with two grades enter comparisons. All supplied completed runs count towards total cost. Report reviewed proofs and refutations separately from checked finite procedures. A valid result concerns one hypothesis. Root solutions, official acceptances and awards need their own evidence. The primary operational measures are verified awards and accepted contributions per attributable weekly percentage point. Keep both unknown until outcomes settle and account usage is isolated. Integer meter movements during tasks or between them are descriptive. Keep learning on Observe and policy recommendations advisory.

If the host times out without a terminal receipt, preserve the original journal. Record `status: "timeout"`, only confirmed turns, a null answer and a null thread if unrecoverable. Use a null initial label before the first solution or GAP for an interrupted retry. Reconcile the shutdown, balance, remaining budget and schedule before any further work. Keep the missing turn unmetered. Both sides of that pair stay out of efficacy metrics, even if an earlier answer can be studied separately. `measuredCredits` covers the receipts available and `allEstimatedCredits` stays null after any such timeout.

## Real LTS results

**Sol High used 59.5% fewer estimated Standard credits on the seven completed pairs. Astra Medium → High used 47.7% fewer net tokens and took 26.6% less model time.** Each policy produced five valid informal proofs and two valid finite procedures on the same seven hypotheses. The hardest pair remained unresolved. Its Max retry timed out. No root problem was closed.

| Matched tasks only | B · Sol High | E · Astra Medium → High |
| --- | ---: | ---: |
| Valid / matched | 7/7 | 7/7 |
| Uncached input / cached input | 21,107 / 119,690 | 9,864 / 101,253 |
| Output including reasoning | 8,636 | 5,686 |
| Reasoning subset | 4,517 | 842 |
| Net tokens | 29,743 | 15,550 |
| Net per valid result | 4,249 | 2,221 |
| Estimated credits | 3.514 | 8.671 |
| Estimated credits per valid result | 0.502 | 1.239 |
| Summed turn time | 193.374 s | 141.859 s |
| Median time per task | 26.194 s | 20.032 s |

The direction matches the [synthetic review experiment](#matched-results). Quality on these particular tasks was tied. The authors saw different host overheads and cache states. On the first task B had no initial cache hits while E had 6,656. Omitting that pair in a post-hoc sensitivity check left six valid results each. B used 63.3% fewer estimated credits and E used 28.2% fewer net tokens and 29.0% less model time. Charging all first-turn cache hits at uncached rates instead gives 5.96 versus 17.52 credits on the seven pairs.

### What the timeout cost

Across **all eight tasks**, Sol used 51,640 net tokens, 7.744 estimated credits and 506.2 seconds. Astra used 25,971 measured net tokens and 17.447 estimated credits **before accounting for the unmetered retry**. Its 385.4 seconds of completed turns plus 420 seconds waiting for Max exceeded Sol's total turn time. The complete-pair speed advantage did not carry over to the full run. Only one task triggered Max, so its general value remains uncertain.

The controller stopped on the missing terminal receipt. The ephemeral host shut down. After reconciling the journal and weekly reset, we started only the eight untouched tasks in the second half and kept the original schedule and deadline. We reduced the cumulative measured ceiling to 140,000 to leave room for the missing usage. The 32 metered turns sum to 77,611 net tokens and 25.191 estimated credits. The unknown turn prevents certifying the original total token ceiling. Author elapsed time including recovery was 1,399.7 seconds. The research round including independent review took 30.4 minutes. The account moved from 16% to 15% remaining during the excluded pair.

**Reading the numbers.** The integer meter can move during one window because of earlier work, rounding or activity elsewhere on the account. The model-only numbers include every recorded route, solution and retry with cached input charged once at the discounted rate. They exclude unmetered coordination, independent review and verification. Full-team cost, acceptances per weekly point and points per weekly point are unknown. No existing PR, award or contribution was counted as an outcome of the experiment.

### Reviewed obligations

| Public proposal | Outcome | Scope and remaining work |
| --- | --- | --- |
| [A143589.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313701) | Both proofs passed review | Expansion length equals the sum of input digits. The uniform imbalance bound remains. |
| [A364284.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313745) | Both finite checks verified | The bounded prime count agrees through 10,000. Two tail hypotheses remain. |
| [A371904.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313626) | Both proofs passed review | At the first appearance of a power of two, its unused exponent is the least admissible choice. Omitted exponents still require the other three hypotheses. |
| [A330005.R1.H3](https://github.com/lefttosolve2/open-math-agents/pull/313799) | Partial / timed out after partial | The running maximum may still jump by more than one when several chain lengths contribute. |
| [A350768.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313559) | Both proofs passed review | Group positions by equal frequency. Growth and eventual domination remain. |
| [A056888.R1.H3](https://github.com/lefttosolve2/open-math-agents/pull/313169) | Both finite checks verified | The finite digit-sum histogram agrees. Finiteness and an explicit tail cutoff remain. |
| [A331022.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313381) | Both proofs passed review | Complete each subset of 1 through floor(√k) with one larger part. Eventual nondivisibility remains. |
| [A064237.R1.H1](https://github.com/lefttosolve2/open-math-agents/pull/313671) | Both proofs passed review | Expand the central binomial coefficient modulo the prime square. The unbounded-primes hypothesis remains. |

On A330005, Sol established the single-half-length case and a bounded prefix. Direct replay through term 101 confirmed record indices 1, 3, 8 and 39. The record of 3 at 39 also covers later scores up to 4. Astra High identified a repeated prefix after a new record. Extending its synchronization argument requires excluding chains that reach back to the square at the doubled prefix. Neither argument controls the sum over several half-lengths at every later record. Both initial answers were reviewed separately from the paired scores.

### Scope and reproducibility

This was a paired author study on 18 December 2026. All eight [upstream statements](https://github.com/lefttosolve2/open-math-agents/tree/3abcede9fffd6347daa16624ddaebd8776d1c29c/statements) were matched to existing open reduction proposals at selection. Each target is one exact hypothesis in a proposal. These proposals came from earlier work and were already known to the team. No proposed reduction was treated as accepted. Neither author was shown earlier answers, the Vault history, the rubric or the other author's work. This small, deliberately selected sample does not estimate the success rate on arbitrary LTS problems.

The [aggregate file](sprint-10e5h6-results.json) includes the statement and reduction blob IDs, proposal heads, normalized packet digests, frozen protocol digest, grades and checksums. Reconstruct each extract from the statement starting at its OMA namespace, trimmed at the ends. Append two LF characters, `Target from separate reduction, with statement namespace opened:`, one LF and the exact H definition through its last nonblank line. Use UTF-8 with LF and no final newline. The envelope hashes the sorted compact JSON result with SHA-256. Private answer text, logs and identifiers are excluded.

The author limit was 320,000 net tokens, 50 minutes from round start and a stop before new work after a three-point drop in the integer weekly meter. The enclosing round allowed 60 minutes including review. Both authors used Standard speed, fresh threads per task, a short route and a solution. The sequence was four B, four E, four E, four B. Ordering balances which policy saw a problem first. It cannot remove caching, shared account activity or differences in reasoning effort. One separate reviewer derived criteria from the statements before reading anonymized answers. A static feasibility review mapped the sibling obligations. No local Lean, public submission, paid credits or changes to production routing were involved.

### Independent finite checks

Two implementations agreed at every index. The first used exact powers and a sieve. The second used decimal digit multiplication and trial division. The hashes in the aggregate use compact JSON arrays of integers in increasing index order. External arithmetic establishes these finite claims. Official verification of a formal proof remains separate.

- **A056888.R1.H3** — Enumerate all 1,200 exponents from 0 to 1,199. Count occurrences of digit sum `9(i+1)` for each of the 99 data indices. All 99 counts match. The bins cover 206 exponents and the remaining 994 are outside the bins. Finiteness and the tail cutoff above this range require separate arguments.
- **A364284.R1.H1** — For each integer from 1 through 10,000, count primes `p ≤ n` for which both `n ± (p · np(n) − 1)` are prime, using natural subtraction. One implementation discarded offsets above `n−2` because the lower value then fails primality. The other examined all 6,554,833 eligible pairs. The 10,000 counts sum to 335,344. Exactly the 13 specified indices have count one. The tail above 10,000 remains outside the check.

### Recommendation

Use Sol High as the first candidate for credit-sensitive work and Astra Medium → High for time-sensitive, well-bounded tasks. Before Max, require a concrete new route and a time limit proportional to the value of the remaining obligation. The single escalation here consumed more elapsed time than all fourteen matched Astra turns combined.

**Decision.** Keep both policies selectable and learning on Observe. For the next study, draw fresh proposals across unrelated families, balance initial cache state, pair within difficulty and randomize which arm starts each block. Test escalation on multiple unresolved cases with the same per-problem budget. Preserve intermediate answers for blind review. Measure official outcomes only on separately authorized contributions, reconcile exact paths and credit once after settlement and record other account use. Do not spend extra allowance to move the meter.

## Cost-aware adaptive reasoning

The reference reviewer is B (GPT-6.2 Sol High for both turns). The speed candidate is E (GPT-6.3 Astra Medium then High, using Max only for unresolved items). The hypothesis is that B will use fewer estimated credits per correct verdict and E will be faster. Check invalid proposals accepted, valid proposals rejected and unresolved proposals before comparing efficiency. Keep this advisory and leave production settings and learning unchanged.

### Measuring efficiency

`lts-research telemetry run.json --standard-correct 12 --weekly-drop 2 --awarded-points 5` replays private perRole reports offline. The figures in this example are illustrative. Supply the verified correct count across all selected reports at Standard speed. Omit optional measurements if unavailable. Count each official award once, excluding pending or withheld credit. An accepted verdict does not imply a point award. The command trusts these outcome inputs. Use only reconciled reports covering the same period.

- Token efficiency is net tokens per correct result. Net excludes cached input.
- Cost efficiency is estimated Standard credits per correct result. Apply the [Codex rate card](https://learn.chatgpt.com/docs/pricing#token-rates) dated 18 December 2026. Per million uncached input, cached input and output tokens the rates are 50, 2.5 and 250 for Sol, or 200, 10 and 1,000 for Astra. Reasoning belongs to output. Unknown models or unavailable counts produce a null cost.
- Weekly efficiency is correct results per observed percentage point. Use awarded LTS points per observed percentage point as the primary research metric once verified points are available. Synthetic runs have no award data.
- Time efficiency is correct results per hour of summed model turns. Report elapsed time separately for a live study.

A zero denominator yields null. A zero change on the integer weekly meter is below resolution. [Included usage](https://learn.chatgpt.com/docs/pricing#included-usage) depends on the plan and workload. The credit estimate cannot predict an exact weekly percentage. A movement during one panel may include account activity, delayed metering and rounding from earlier panels. Treat it as descriptive only.

### Matched comparison

Preview `python -m tools.studies.cost_study --reserve 0` offline. The fixed design alternates B–E–E–B and E–B–B–E. Each block contains three independent twelve-item threads. Both policies receive identical requirements and proposals on matched threads. The first half covers the 36 development items held out of the five-policy run. Subsequent cycles shuffle and repeat those items. The second half uses 36 generated arithmetic arguments per cycle, in six families with independently enumerated checks. Parameters change, templates repeat. A complete cycle gives 72 judgments per policy. Scoring uses final labels, not explanation quality. No external tools, local Lean or LTS activity.

Only after authorization, add `--live --output private/new-study.jsonl` with a fresh private destination. The default reserve is 20. Use the explicitly authorized floor. The maximum is four cycles, 300,000 net tokens, 45 minutes to start new turns or a three-point account drop, whichever comes first. Stop at a complete cycle if both policies show a positive observed drop. The existing 15,000-token headroom and delayed accounting limitations apply. No paid credits. Never retry a pending turn without reconciliation. Include measured unmatched costs in the run total and use only matched panels for comparisons. The journal contains model replies and must stay private. To roll back, omit efficiency flags and discontinue the optional study.

On the prior 22 recorded turns, plain aggregation took 22.3 µs median. Adding all four metrics took 106.1 µs median, 180.9 µs p95 and 1,496 traced peak bytes across a separate allocation check. A simulated 12-thread cycle took 8.58 ms median. No model calls were used for these timings.

### Matched results

18 December 2026. [Implementation](https://github.com/TheBeems/lts-research-engine/pull/43) · [Aggregate measurements and SHA-256](sprint-10e5h5-results.json). The policy comparison used Standard speed and isolated Codex threads. We checked the recorded design against the plan, matched both question and proposal digests, independently parsed the final responses and reconciled requested settings, distinct thread and turn IDs, net totals and estimated charges. Only aggregate counts are committed. The JSON uses the benchmark envelope with a study-specific reference digest. The digest covers all planned panels, policy definitions and prompts.

Four cycles completed with 24 matched pairs, 48 threads, 96 turns and 576 verdicts. Each policy saw 180 distinct questions and 108 deliberate repeats. The 36 development items recur in each cycle. The 144 generated items share six templates. No repeated item was counted as independent evidence of generalization.

| Measured outcome | B · Sol High | E · Astra Medium → High |
| --- | ---: | ---: |
| Correct / assessed | 288/288 | 288/288 |
| Missed invalid / rejected valid / unresolved | 0 / 0 / 0 | 0 / 0 / 0 |
| Uncached input / cached input | 131,008 / 356,356 | 40,141 / 347,062 |
| Output, including reasoning | 20,671 | 11,438 |
| Reasoning subset | 9,534 | 1,372 |
| Net tokens | 151,679 | 51,579 |
| Net per correct verdict | 526.66 | 179.09 |
| Estimated Standard credits | 12.60904 | 22.93682 |
| Estimated credits per correct verdict | 0.04378 | 0.07964 |
| Model seconds | 479.205 | 312.831 |
| Correct per hour of model turns | 2,164 | 3,314 |
| First-turn / follow-up cache | 52.36% / 92.28% | 85.25% / 93.75% |
| Estimated credits without first-turn hits | 18.42760 | 53.28818 |

B had a lower estimated credit cost in every matched pair, saving 45.0% overall. E took 34.7% less model time and used 66.0% fewer net tokens. Restricting the comparison to first exposures gives the same direction with 45.4% lower estimated cost for B and 28.0% less time for E. Nine B starts and no E starts had zero cached input. The sensitivity row reprices startup hits as uncached while keeping outputs and subsequent cache hits fixed. No cold-start time comparison is possible for E.

**Weekly result is inconclusive.** One visible account-wide point was consumed, from 17% remaining to 16%. The boundary fell during the first Sol panel of cycle three. The mechanical figure of 288 correct per observed point for B and null for E describes where the counter moved. It cannot attribute that point to B or establish zero usage for E. There are no official LTS awards in this synthetic study. Neither the credit ratio nor the time ratio establishes a weekly savings rate.

**Run integrity.** The closing allowance check for thread 39 stopped after both Astra replies were recorded. The precise host error was unavailable. The original journal was preserved. We verified all 39 completed sets of replies, the plan, settings, absence of an outstanding request and the first 153,463 net tokens. Two fresh reads confirmed 16% in the same window. We recorded the delayed observation separately and sent only the nine outstanding panels, respecting the original deadline and remaining budget. No model turn was repeated for recovery. The complete run used 203,258 of 300,000 net tokens, 35.54586 estimated credits and 1,035 seconds elapsed including recovery. No paid credits, LTS submissions or local Lean were used.

**Decision.** Prefer Sol High for cost-sensitive review and Astra Medium → High for time-sensitive review in further experiments. Keep the existing production settings. Neither policy made a label error and Astra never requested Max. This sample cannot distinguish difficult-proof quality or the value of escalation. For weekly efficiency, observe normal workloads in separate model windows across several meter movements, log other account activity and compare officially awarded points only after outcomes settle. Do not spend extra allowance solely to move the meter.

## Five reviewer variants

Hypothesis. A cheaper requirements pass with selective escalation can reduce measured net tokens per correct verdict without missing more invalid proofs. Compare the following policies in isolated, ephemeral, tool-free Codex threads. Keep production settings unchanged.

| Variant | Model | Independent requirements | Review | Unresolved cases only |
| --- | --- | --- | --- | --- |
| A | GPT-6.2 Sol | Max | Max | None |
| B | GPT-6.2 Sol | High | High | None |
| C | GPT-6.2 Sol | Medium | High | Max |
| D | GPT-6.2 Sol | Low | Medium | High then Max |
| E | GPT-6.3 Astra | Medium | High | Max |

The synthetic [case bank](../tools/studies/review_cases.py) has ten examples each for lemma transfer, reduction, gaps, witnesses, static Lean diagnostics and strategy. It includes sanitized analogues of earlier indexing, predicate mismatch, natural subtraction, aggregate versus pointwise and finite extrapolation errors. No private problem file, model response or original Vault note is bundled. Each item has a frozen answer and grading reason. The balanced screen contains twelve examples, development has 36 disjoint examples and holdout has twelve. Keep evaluation cases and their grades out of prompts during development. These are short, curated tasks. They cannot establish proof acceptance, live scientific yield or performance on an unseen field.

Preview a fixed plan with `python -m tools.studies.review_screen --split screen --seed 17`. The plan records the case and protocol digests and randomized order. Arm identity and grades are unavailable to each reviewer. All five receive identical questions and proposals in the same order. Only a complete, measured requirements answer unlocks proposals. Each arm handles a block of cases in one context. A follow-up sees only the IDs it marked UNSURE, on that same thread. Neither the answer key nor the other arms influence escalation. Keep all retries and corrections in the cost. Cases within a thread share context and are not independent replications.

Before live use, verify authorization, reserve, remaining allowance and signed-in settings. Supply `--live --output private/new-run.jsonl` with a fresh private destination. Use `--reserve` in weekly percentage points and `--cap` for the **remaining** authorized net tokens across all splits. The default reserve is 20 and the per-invocation maximum is 150,000. Run one journal at a time. Never reuse the full cap after an earlier run. The same 15,000-token headroom and asynchronous accounting limitations as the effort probe apply. Stop new turns after 45 minutes. A review turn has a six-minute host timeout. A transport or settings failure requires reconciliation. Never automatically repeat a pending request.

The private journal includes final model responses for reason inspection. Keep it outside version control. The model-blind scorer uses only case labels and final verdicts. Count OK on an invalid argument as a missed error and BAD on a valid one as a false rejection. UNSURE earns no credit. Report these separately. Missing or malformed responses make the comparison incomplete. Net includes initial and continuation input less cache reads plus all output, including reasoning. Durations sum model turns and exclude host setup. Report cold-start sensitivity separately because fresh threads may still share provider caches. Do not select a default from a single screen. Roll back by discontinuing the standalone command.

### Five-variant results

On 18 December 2026 we ran both evaluation panels on the signed-in Codex host. Each contained one valid and one invalid argument in each of six families. The screen (seed 17, D E C A B) cost 47,666 net tokens. We then used the same policies, rubric and escalation rule on a previously untouched holdout (seed 18, B D C E A). We gave it only the remaining 102,334 tokens. The screen predates the explicit split flag. Its original case and protocol digests match the screen plan in [the merged implementation](https://github.com/TheBeems/lts-research-engine/commit/1ac423dda0e8e522bd56edffee6705fd7034b3a3).

| Policy | Screen correct / net | Holdout correct / net | Total correct | Total net | Net per correct | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 12 / 26,228 | 12 / 19,808 | 24/24 | 46,036 | 1,918 | 326.36 |
| B | 12 / 3,570 | 12 / 3,252 | 24/24 | 6,822 | 284 | 53.25 |
| C | 12 / 11,644 | 12 / 2,455 | 24/24 | 14,099 | 587 | 41.46 |
| D | 11 / 3,993 | 12 / 2,167 | 23/24 | 6,160 | 268 | 52.83 |
| E | 12 / 2,231 | 12 / 2,134 | 24/24 | 4,365 | 182 | 25.88 |

Every policy caught all 12 invalid proposals. None rejected a valid one. Only D escalated. On screen item 08, it recognized the transitivity type but questioned whether the unqualified lemma was imported. High and then Max added 1,640 net tokens and 26.20 seconds without settling this. The rubric asked about type and mathematical validity, so we kept the original OK key and scored UNSURE as unresolved. Excluding that item gives all five 23/23, with E still cheapest at observed costs. This tests static reasoning only.

We checked the two panel digests, re-parsed the final labels against separately enumerated invalid IDs and reconciled all 22 turn records on ten distinct threads. Requested and observed model and effort matched throughout, including D's four settings on one thread. All follow-ups stayed on the original thread. There were no missing replies or retries. The live holdout cost 29,816 net tokens. Both panels together used 77,482 of 150,000 net tokens and 499.78 seconds of model turns. Weekly allowance rounded to 18% remaining at both endpoints with an authorized zero floor. This does not imply free usage. No paid credits, local Lean or LTS submissions were involved.

| Policy | Input | Cached | Output | Of which reasoning | Startup cache | Follow-up cache | Net without startup hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 49,656 | 19,642 | 16,022 | 15,001 | 0.00% | 65.46% | 46,036 |
| B | 41,235 | 36,794 | 2,381 | 1,433 | 87.30% | 90.99% | 23,974 |
| C | 40,568 | 28,218 | 1,749 | 807 | 43.65% | 93.89% | 22,675 |
| D | 61,935 | 57,919 | 2,144 | 1,173 | 87.30% | 96.41% | 23,312 |
| E | 32,489 | 29,076 | 952 | 120 | 84.41% | 94.29% | 17,677 |

The last column adds first-turn cached input back to observed net while holding every other counter fixed. This is a sensitivity calculation. We did not force a cold cache. E used 90.5% fewer net tokens than A and 36.0% fewer than B. Those differences shrink to 61.6% and 26.3% without startup hits. B and C even reverse order. A missed both startup caches. Different models also received different amounts of host context, so these results compare whole policies and cannot isolate a causal effort effect.

**Decision.** Keep production defaults and learning unchanged. Prioritize E for another blinded trial with B as the fixed Sol reference and C as the same-effort Sol comparison. Max produced no additional correct verdict here. Neither C nor E invoked its Max fallback, so the value of escalation remains unknown. Correct labels can also hide differences in explanation quality. For example, on holdout item 01 only A and E supplied a concrete bounded counterexample to the expectation claim. Score decisive evidence separately in the next trial. Include longer near-correct arguments, explicit import assumptions, multiple randomized orders and fresh held-out cases. These 24 items are now exposed. Ten threads on short examples cannot establish equivalence or justify a production switch.

We kept all 36 development fixtures offline. For planning, the average panel cost without startup hits was 66,837, including 47,181 first-turn input tokens. Keeping that input fixed and tripling the rest for a single 36-item block gives roughly 106,149 net tokens across five policies, before extra prompt length or dispatch headroom. That exceeds the 72,518 remaining. This extrapolation is uncertain and gives no spending authority.

## Reviewer startup and follow-up cache

Hypothesis. A fixed reviewer instruction block and an evidence-first message with host identifiers kept outside the prompt improve first-turn reuse. Keep the same Sol 6.2 Max effort, stable role instructions, empty tool and skill lists, and isolated fresh threads for each case. Test the message layout separately. No context is carried between assignments. Every second turn must remain on its original thread.

### Opt-in handoff

For a screened proposal, add `"reviewLayout":"stable-v1"` to the proof_reviewer session reserve request. The adapter returns reviewContext, its digest and message. Use the fixed developerInstructions once when starting a fresh read-only reviewer. Pass the message as the first user turn. Do not copy the host envelope, caller's question, proposal, Vault or prior transcripts into that turn. Bind the task and session in the host. Keep all existing isolation, budget and role checks. This layout supplies neither tool schemas nor skill bodies. Keep extra evidence on demand through authorized follow-ups. No access is granted by a handoff.

The packet preserves the exact statement, definitions, declaration, revision, source and pin. Oversized messages are refused without truncation. For a larger target select the existing full route deliberately. Use the standard measured requirements turn, session revise, proposal digest and correction protocol. Never assume a cache hit when reserving tokens. The standard message stays the default. To roll back, omit reviewLayout on future reservations.

### Paired synthetic protocol

Preview offline with `python -m tools.studies.effort_probe --review-cache --seed 17 --cap 100000`. The usual separate preflight and live authorization rules apply. Supply a new private journal for each authorized run. Four interval exercises are each assigned to both layouts in counterbalanced order. The control serializes the standard fields plus a declaration to match the available evidence. The alternative uses the same packet builder as session reserve. Both use a fresh marker, a common synthetic output instruction and a deliberately incomplete argument withheld until the follow-up. Check the two required boundaries first and then identify the omitted endpoint from the proposal. This narrow exercise does not assess general proof quality.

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

Run `python -m tools.studies.effort_probe` for the offline plan. No host starts by default. Use `--preflight` for signed-in catalogue, tool inventory and quota checks without any model turns. This standalone experiment has no role in the research scheduler. It never changes team settings or the learning policy.

Only with a separate live budget and sufficient weekly balance, run the following in a private environment with the installed engine. Choose a new output file. Use the actual authorized reserve.

```text
python -m tools.studies.effort_probe --live --reserve 20 --cap 60000 --seed 17 --output private/effort.jsonl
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
