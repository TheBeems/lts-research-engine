# Skill evaluation (K01)

Run `python -B -m tools.skill_baseline` from the checkout. The panel in
[selection_cases.json](../tests/selection_cases.json) records one gap, a focal
role, an independently chosen desired first method (null for abstention) and
the reason. The reason is for reviewers only. The selector receives just the
gap and five roles, without history. Inspect all 95 first choices and the
19 focal comparisons. Inspect later choices separately before concluding
that an alternative is missing.

At d3312205fc3e78775917386e28bf5763d23442ac, the 33 installed guides total
135,195 UTF-8 bytes (LF checkout). The 77 packaged skill files total 355,777
bytes. There are 18 CFSG and 12 Collatz cards. Fifteen focal choices agree.
Rank suggests tensor geometry, certificate suggests countercheck, and both
periodic and infinite Collatz gaps have no hint. These are four review
targets, never a requirement to reproduce a mistake. Selection does not
measure use, correctness, model tokens or official outcomes.

## Selection review after K11

A bare `rank`, `matrix-rank` or `certificate` leaves the route open. Supply
`tensor-rank`, `group-rank`, `rank-drop`, `certificate-design` or
`certificate-review` only when the corresponding step is known.
For `odd-group-order`, inspect the order obstruction and the separate
Sylow option if eligible and extra suggestions are enabled. Periodic and
infinite Collatz gaps trigger a realizer check. The 19 focal choices now
match this development panel. Keep unseen evaluations independent.

## Blind comparison protocol

The witness, differential and structural sets each have 20 public development
prompts. Pass only the questions to the solver. Use `tools/check_witness.py`
afterward (default, `--differential`, `--structural`). The keys live outside
the installed skills. These sets are unsuitable as unseen evaluation data.

Before future trials freeze unseen problem families, source revisions, budget,
model and expected first gap with admissible alternatives. Keep prompts,
solutions and traces separate from installed guidance. Randomize order and
hide the variant and proposed route from the independent evaluator. Require
a reason for each judgment on scope, first unsupported implication, valid
hypotheses and a discriminating test. Report valid progress and unsupported
universal claims separately. Keep timeouts and missing observations in the
denominator, track time, retries and total tokens where observed. Stop at
the fixed budget or on evidence leakage. A routing improvement alone cannot
justify changing research defaults. No live trial is part of this baseline.

## Five-arm offline pilot protocol

The coordinator privately freezes twelve new families and five distinct
bundle digests. A uses the baseline guides, B the revised entry points,
C adds examples, D adds source pointers and E adds scoped theorem cards.
Keep all other inputs fixed. Use a separate context per ticket. Prevent
cross-family contamination, including variants that paraphrase public
development prompts. The tool rejects literal reuse of those prompts.
Require independent screening for semantic overlap.

Run `python -B -m tools.skill_experiment STAGE private.json` locally. It
reads one file and prints JSON. Keep all files and output outside the
repository. The synthetic schema example is in
[the tests](../tests/test_skill_experiment.py). No step launches a model.

1. **freeze** takes `plan` with a private random seed, model and effort
   identifier, reviewer identity, reviewModel, engine revision, per-ticket
   seconds, tokens and retries, five SHA-256 values under variants A–E
   and cases with family, question, gap and alternatives. Keep the returned
   frozen digest and shuffled allocation private. Check supplied bytes
   against the assigned bundle digest. Use `solver` with plan, frozen,
   ticket and bundle (a UTF-8 string hashed without JSON quoting). Give
   the solver only that output. Keep expected answers and variant labels
   out of the bundle and use anonymous, separate sessions.
2. **review** takes plan, frozen and answers. Each row gives the ticket,
   solver identity, status, answer text (null on nonresponse), and total
   seconds, tokens and retries across attempts. Use null for missing costs.
   The coordinator must enforce the budget during work. Stop immediately
   on unauthorized work, leakage, exhausted resources or a STOP request.
   Preserve failed and missing slots. Screen answer text for identifying
   information before sharing only the shuffled review output.
3. **score** adds judgments with code, reviewer, progress, overclaim,
   reason and four independent objects (scope, gap, hypotheses, test).
   Each contains a Boolean `pass` and a reason. Judge the first unsupported
   implication without seeing the expected route. Reconcile alternatives
   against the private key only after judgments freeze. Check reviewer
   independence separately. A distinct name alone cannot establish it.

Read valid progress against **all twelve** planned slots per arm. Report
timeouts, unjudged answers and overclaims alongside cost coverage. Missing
costs leave totals unknown. These are descriptive counts. No paid trial,
automatic learning, promotion or change in research authority follows.
