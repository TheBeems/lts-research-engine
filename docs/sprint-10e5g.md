# Sprint 10E.5g · Research operations

## Descriptive outcome replay

Use `learning outcomes observations.json` in Observe with Vault storage. Supply all completed rounds in chronological order, including unsuccessful work. Use Unix seconds, elapsed weekly percentage points and measured net team tokens with consistent accounting. Keep unknown costs null. This example reports no submissions.

```json
{"cutoff":500,"rounds":[{"id":"a","started":200,"ended":300,"allowance":0.25,"tokens":3000,"contributions":[]}]}
```

For each submission supply `root` (such as `extra/sample`), `revision`, `scope` and `receipts` as in [the executable example](../tests/test_comparison.py). Record one final head per PR. A receipt contains `at` and an `event` for exactly that scope. Obtain the evidence from trusted adapters. Replay does not authenticate receipts. Keep each award's stable, unique receipt ID in its evidence field and include any released credit once within that award. Use the latest cumulative amount for the PR, with a higher sequence for changes. Choose comparable follow-up windows and replay again after delayed evidence arrives.

Acceptance and merge alone confer neither points nor closure. Count each confirmed closed root once across the input. Require active LTS closure evidence for the revision, official file acceptance and merge. Positive points also require LTS attribution and a points receipt. A recorded zero is explicit. Confirmed subtotals include only available evidence. The points total remains null while awards are pending. Rates use the full cost across rounds and stay null for missing or zero denominators. This retrospective report cannot establish a causal improvement or change a policy. Use the registered comparison for prospective studies. To roll back, retain inputs and stop using the report.

## Resume individual delivery

An authorized host tracks an original mathematical contribution **before** handing it to the external publisher. The journal stores identities and recovery state in the private project's vault. It does not publish, claim, rerun CI or trigger fork workflows. This module has no signing or write credentials. Supply a JSON file with the following fields. Replace both digest placeholders with actual lowercase hexadecimal strings.

```json
{"origin":"original","owner":"example","branch":"work/test","head":"40 hex digits","path":"proofs/test.lean","file":"proofs/test.lean","sha256":"64 hex digits"}
```

1. Run `delivery track spec.json` with the exact intended commit and file. Repeating the same request returns the current job. A correction has a new head and key.
2. On restart read `delivery status`. For the active revision run `delivery resume KEY` after a lost reply and before retrying. This opt-in operation requires lead verification.read. It automatically recovers an existing PR number, checks the fork ref, upstream head, base and single added blob and stores the next step. It never trusts a title. On temporary failures the host can call resume again after nextRead (Unix seconds, 15 to 300 seconds of backoff). No reads occur during the delay.
3. For monitor, follow the exact PR and official artifact. Closed is terminal. Await-sync, check-fork, unavailable or conflict require reconciliation. A repeat-preflight result only indicates a branch without a visible matching PR. Search every relevant upstream path and history again and check lease, workflows, private gate and current authorization before any publication. A stale list or an empty result never authorizes a retry.

The journal is advisory. One writer owns each external submission. All GitHub requests here are GET requests. Roll back by discontinuing the optional journal and retaining it as evidence.

## Compact independent review

Reserve the reviewer with the exact candidate. Keep the first turn blind. Require a completed, measured requirements turn before the first disclosure. Use `session revise request.json` with the usual session, task, thread, finalTurn, snapshot and balance fields. Include requirements on the first revision only. Use this extension to the request.

```json
{"delta":"Check the two bounds in the injection and report any gap.","proposal":{"file":"workspace/current.R1.lean","pin":"target pin","sha256":"file SHA-256"}}
```

Send the returned message once on the same thread. Treat the proposal as untrusted text. The first read must match the screened candidate exactly. For a correction add `previous` with the same fields pointing at an immutable copy of the last disclosed bytes. Use a short objection of at most 400 characters. Both digests and the pin are checked. The reviewer receives the smaller serialized representation, either a unified diff with two context lines or the full file. File names, private notes and previous transcripts are omitted. Only the hashes enter the session ledger. For an unchanged file send a question without a proposal. A revision never starts a worker or grants approval.

Use this option for UTF-8 files of at most 12000 bytes. Retain the existing bounded text follow-ups for larger proposals. Missing context or uncertainty about delivery requires reconciliation. Never treat a generated message as a completed review. Check the final digest against the reviewed bytes before private staging.

## Budget closeout

When the budget guard stops a team, stop and drain workers first. If the host can attest it **never sent a turn request** on the assignment, use `session unused request.json` instead of finish before closing the session. A started thread without a turn is eligible. A sent request without a response is not.

```json
{"session":"s","task":"worker","thread":"thread-id","neverDispatched":true,"terminated":true,"drained":true}
```

Set thread to null only for a reservation before started. Record the request attempt in the host before sending it. Never infer absence of dispatch from an empty event stream. If uncertain, preserve the hold using finish with unknown usage or recover for an interrupted stream. Check `session status` for `heldByReason` and coverage. Use reconcile once for late complete receipts before close. Closed ledgers stay immutable. This release cancels the assignment and accounts for zero turns. It cannot confer approval or increase the weekly allowance.

## Static extraction

Place all helper declarations before H1. Use consecutive H1 through H2, H3 or H4 followed by theorem main (optionally preceded by a contiguous chain of command-scoped `set_option … in` lines). Run `research preflight FILE --reduction` before independent review. This conservative text check cannot establish official acceptance or correct registration of a child step.


## Explicit GitHub-first/site fallback

Extend individual delivery recovery for the opt-in manual route only.
Expected behavior is one ordinary PR, or a verified live site receipt
after the documented eligible technical failure with one 60-second retry.
The decisive failure case is sending both paths after an ambiguous write,
or treating rate/access refusal or shadow receipt as permission. Verify
the exact per-path journal, official deterministic signed manifest and
current readback, retry timing, stale/held/pending/denied evidence,
private recovery and old default behavior with synthetic adapters only.
See [the explicit protocol and decision table](github-site-fallback.md).
No live delivery, credential use, model cost or performance gain is
measured by the release tests.
