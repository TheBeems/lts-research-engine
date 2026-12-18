# Sprint 10E.5g · Research operations

## Budget closeout

When the budget guard stops a team, stop and drain workers first. If the host can attest it **never sent a turn request** on the assignment, use `session unused request.json` instead of finish before closing the session. A started thread without a turn is eligible. A sent request without a response is not.

```json
{"session":"s","task":"worker","thread":"thread-id","neverDispatched":true,"terminated":true,"drained":true}
```

Set thread to null only for a reservation before started. Record the request attempt in the host before sending it. Never infer absence of dispatch from an empty event stream. If uncertain, preserve the hold using finish with unknown usage or recover for an interrupted stream. Check `session status` for `heldByReason` and coverage. Use reconcile once for late complete receipts before close. Closed ledgers stay immutable. This release cancels the assignment and accounts for zero turns. It cannot confer approval or increase the weekly allowance.

## Static extraction

Place all helper declarations before H1. Use consecutive H1 through H2, H3 or H4 followed directly by theorem main. Run `research preflight FILE --reduction` before independent review. This conservative text check cannot establish official acceptance or correct registration of a child step.
