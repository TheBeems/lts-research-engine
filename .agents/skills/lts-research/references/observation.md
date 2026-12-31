# Observation and optional learning

## Before substantive work in Evolve

In Evolve, before substantive work call `chat plan ROUTE KIND TARGET --skill LEAD_SKILL`.
Omit --skill if none. Add `--fit NAME ...` only for optional lead methods judged suitable
for this problem, feasible within budget and safe to omit. For example, a finite search
can justify lts-certificate-design, a conjectured pattern can justify lts-pattern-to-proof.
For repeated configurations or dynamics consider lts-symmetry-analysis. For an
impossibility test via a necessary condition consider lts-structural-obstruction.
At an analytic or discrete tail gap, consider certificate-design only with
a justified remainder/cutoff theorem. For a candidate exact recurrence or
structure constants consider differential-reconstruction; for rational
symmetry breakers or a dimension drop consider symmetry-analysis.
Select the matching gap tag in the method workflow, not all three by default.
Store the exact evidence scope and remaining obligation in the existing
round handoff; no additional submission condition.
Nomination alone never requests a tool or authorizes a new assignment.
If skillTest is returned, copy it unchanged into observation. Keep the primary method alone
for control, add exactly the returned extra for candidate. Always preserve required checks.
If the plan no longer fits, omit skillTest and record actual use. Never force a method.
Use only the returned adjustment for its named role on
this problem. A control gets the unchanged task. Preserve the trial object in observation. If the
plan is unavailable, keep the original task. No experiment changes route, verification, privacy,
grants, delivery, model, team size, time or budget. Three distinct roots support a suggestion.
Trials require five comparable roots across two or more rounds. Never apply two changes to one role.

## Observable work

With storage and learning enabled, record a real empty response via
`chat empty ROUND ROUTE --seconds N`. Never count an outage as empty. No assignment number is used.
A confirmed `steps_paused` assignment pause is neither an empty response nor an uncertain
desk incident. Follow the local pause guidance in the native research skill; it adds no
assignment number or route-quality observation.
For each assignment add an observation object alongside the report, for example

```json
{"roles":{"lead":{"effect":"pivot","skills":[{"name":"lts-proof-progress","value":"helped"},{"name":"lts-countercheck","value":"neutral"}],"seconds":12,"tokens":null},"proof_reviewer":{"effect":"caught"}},"cause":"types","contribution":"reduction"}
```

Include lead and every participating role in observation.roles. With a frozen method
plan run chat models after start and append --round ROUND --assignment NUMBER --attest
to every local worker check including follow-ups. Omit threads on record and use
--measure-from for host usage. For legacy records without attestations include
its latest dispatch reference in a top-level `threads` map on the record input, for example
`{"wiki_scout":{"id":"<child UUID>","since":<integer from chat models>}}`. Use the timestamp saved
before that dispatch. The helper reads the lead automatically, checks each reference again and
discards the entire map. Never fill in runtime yourself. Report any roles in the returned attention
list and their actual status. If no reference is available omit it and disclose the unknown.
List every actually applied engine or bundled MCP skill in each role's skills array, primary
first, once per name across follow-ups. Omit the list if none. Reading a catalogue, planning
or assigning a skill does not establish use. A name alone is sufficient. Omit ratings
unless the effect is known. Reuse observed facts when available. Never run extra
steps to populate metrics. Optional firstTestSeconds measures time to the first
substantive test. Per-role netTokens counts uncached input and output. For reuse
record the exact source digest and an effect of avoided-repeat, changed-test or
reused-step. Use null for checked history that did not affect the decision.
Omit the field when unknown. Keep private references out of public submissions.
For submitted work record contribution as proof, reduction or statement.
Use proof only for a proof of the exact assignment. For a substantive attempt
with traceable evidence, use the existing [proof progress](../../lts-proof-progress/SKILL.md#optional-observer-feedback)
observation to distinguish resolved obligations from open assumptions.
At closeout compare acceptedByScope and proofProgress per skill combination.
A route ruled out can be useful even when the theorem stays open.
Record time and tokens once per role. Give each entry a name and a value of helped, neutral,
blocked, prevented-error or unknown with each skill. Seconds and tokens may be null. Report elapsed
assignment seconds once including selection, never sum parallel durations. Use unknown for missing
effects. The effects below describe specific observed events.

- lead continues, changes approach or stops (continue, pivot, stop)
  When tracking a substantive attempt in either arm, put the first supported mathematical
  exit in observation.roles.lead.routeExit, e.g. `{"kind":"route","seconds":35}`.
  Use route, family or target for a blocked argument, excluded family or refuted assignment.
  Give the evidence and surviving claim in the report. Use pivot or stop for such exits.
  Measure elapsed seconds from assignment start through the decision, within total time.
  Omit seconds when unknown. Use `{"kind":"none"}` if tracked with no exit. Omit routeExit
  if untracked. Exclude timeouts and service failures. This never confers a review or verdict.
- wiki_scout finds relevant, duplicate, irrelevant, unindexed or outage
- reducer gives useful, redundant or gap
- lean_formalizer gets first-pass, rework or failed only with actual compiler evidence
- proof_reviewer records caught, missed or clean with evidence
- search_engineer reports witness, exhaustive, partial or gap
- strategist reports pivot, useful or redundant
- ci_reader reports duplicate, diagnostics, runner or rejected

After a caught error retain caught. Only after fresh independent approval of the exact corrected
bytes, save the final candidate and review in report.work and copy the reviewer's approved
lowercase SHA-256 of the candidate UTF-8 bytes into observation.reviewedSha256. Any change
requires fresh review. This attestation is separate from the official verdict.

For observed attempts including skips, append `--measure-from MS` to chat record using the saved
pre-claim timestamp. Set token fields to null and include all participants and latest references.
Use one dedicated thread per role for the attempt, including follow-ups. For shared, missing or
ambiguous coverage keep usage unknown. Counts cover logged cumulative deltas through the last
reading per participant. They exclude later calls and do not establish the weekly account balance.

Include observed signals in observation.mcp. Omit unmeasured fields. Never paste raw responses.

```json
{"index":"fresh","reviews":"current","history":"warning","team":"split","reuse":"avoided-repeat","stall":"watch","logged":"direct"}
```

Index may also be stale or missing, reviews last_known, history none, team reused, reuse new-angle,
stall continue/refresh/reassign, logged automatic. Use unknown for uncertain data and unavailable
for a failed operation except index. Omit team on simple tasks. Logging once covers one attempt.

Optional cause is duplicate, source, scope, premise, types, time, wiki or other. Contribution is proof,
reduction or statement. Record at most one evidenced signal for a task, skill or missing skill from
source-gap, translation-gap, missing-lemma, duplicate-work, broad-search, type-mismatch, late-formalization,
missed-boundary, counterexample, lemma-transfer, induction or repeated-gap. Omit speculative signals.
When off, omit observation and skip all observer commands.

## Observer at closeout

After releasing the research specialists and within the authorized time and budget, call a separate
visible read-only observer agent in this chat when learning and storage are enabled. Give it the
`chat summary ROUND` counts and sanitized findings, including failed methods and earlier comparable
evidence. Compare MCP signals across like routes and kinds, including avoided repeats, team outcomes,
stall responses and skill value by role. Separate exact skips from legacy duplicate labels.
Compare avoided work, refuted steps and LTS confirmations separately from awards. Flag missing
observations. Compare skillCombinations within the same route, kind and level. Separate matched
and unverified groups. Role and team rows overlap. Never sum overlapping categories.
Read skillTests in observer status for local Evolve comparisons. Report both arms, missing costs
and the candidate minus control difference only after completion. No automatic adoption.
Ask for four concise English lines covering what worked, wasted effort, the next falsifiable
test for a named role or skill and open evaluations. Distinguish samples from causes. Do not give it
tools to change files, assignments or submissions. No background agents. If unavailable or out of
time, preserve the measured diary and report the missing analysis. Pipe its checked private JSON
object (worked, loss, next, open, each up to 180 printable characters) to
`chat reflect ROUND --observer THREAD SINCE`. Report the observer's verification as well.
Keep advice private until requested. Never let missing observations block research or archiving.
