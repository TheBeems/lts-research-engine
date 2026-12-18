# Sprint 10E.5g · Research operations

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

Place all helper declarations before H1. Use consecutive H1 through H2, H3 or H4 followed directly by theorem main. Run `research preflight FILE --reduction` before independent review. This conservative text check cannot establish official acceptance or correct registration of a child step.
