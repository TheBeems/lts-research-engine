# Record the private attempt

## Private record

Use one round ID YYYYMMDD-suffix (unique lowercase alphanumerics) and consecutive assignment numbers from 1.
Pipe one UTF-8 JSON object to `chat record ROUND NUMBER`. Use a short stable reason for comparable failures.
Record the actual returned kind separately from the route. Use null for unknown applicable lemma or token cost.
Example selection without substantive work:

```json
{"route":"level-warmup","kind":"known","target":"example","source":"book","topic":"parity","lemma":null,"seconds":8,"tokens":null,"stage":"skip","reason":"source unavailable"}
```

For substantive work use incomplete, interrupted, unverified, reviewed, pending or submitted.
Add revision (40-character upstream SHA), receipt (only for submitted) and report, e.g.

```json
{"summary":{"approach":"parity","finding":"first case proved","gap":"odd case","next":"test n=3","lemmas":"unknown"},"work":{"lead":"Case split and evidence","reducer":"Remaining implication"}}
```

Use only lead, wiki_scout, reducer, lean_formalizer, search_engineer, strategist, ci_reader,
candidate, assessment and review in work.
Include actual findings, sanitized specialist reports and drafts. No secrets, transcripts, machine paths
or identities. Local journal and records live under vault/chat. No recording if storage is disabled.

When a complex reduction relies on check-equivalence, state transitions or
lossy projection, consider the optional `report.witnessContract` described
in [witness preservation](../../lts-witness-preservation/references/contract.md).
It is private research evidence, not a new proof, review, or publication gate.
Use full recall when the exact contract is needed; never send it to external
searches or include it in a public submission.

Preserve a reproduced counterexample as a standalone reviewed attempt even without a PR. Include
the construction in work.lead, independent reproduction in work.review and the surviving parent
question in summary.gap. Add report.counterexample, e.g.
`{"steps":["sample.R1.H2","sample.R2.H2"],"confirmation":"independent","evidence":"Issue 12, independent check"}`.
Include the assigned step and only hypotheses individually checked against the same witness.
Use an empty steps list for a counterexample to the root statement itself.
Use lts only for explicit LTS confirmation with a dated reference. A candidate alone is unverified.
Check the current declaration on recall. Neither reproduction nor a maintainer confirmation
establishes a Lean verdict, a solved parent or points.
