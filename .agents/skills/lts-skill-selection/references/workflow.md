# Method workflow for the visible lead

Use the project CLI from the research guide. The commands read local state and
never launch workers. Respect the host limit, hold space for independent review,
and keep the assigned target, delivery gates and required checks unchanged.

## Before work

Read `strategy status` once. Off keeps ordinary selection. In lead or adaptive
mode read [the selection procedure](../SKILL.md) unless assigned control A.
In shadow use ordinary selection and defer the independent comparison until
after close. When private observation is disabled, use the lead procedure
without a journal, experiment or independent consultation.

1. Record the lead's first idea before requesting advice. First check
   `chat plan ROUTE KIND TARGET --skill PRIMARY` in Evolve. Give an instruction
   or skill test priority and skip the selection experiment in that case.
   To run a policy trial, omit --fit and wait to see the arm before applying
   any new procedure. Do not change intake to obtain a better comparison.
2. Use `strategy start ROUND NUMBER` for the next local chat record. Pass
   one JSON document on stdin. Use the actual lowercase pinned revision,
   approved seconds, short categorical domain and gap, fixed or adaptive
   intake, and opening or blocker phase. Example with synthetic values

       {"context":{"route":"step","kind":"known","target":"demo","revision":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","domain":"algebra","gap":"quotient","phase":"opening","budget":900,"mix":"fixed"},"initial":{"methods":{"lead":["lts-witness-preservation"]},"prediction":"lemma"}}

   The selection format is the inner initial object. Use configured roles and
   skill names, primary first, up to two useful extras, or an empty list.
   Predictions are lemma, proof, reduction, counterexample, bound, statement,
   obstruction or unknown. No private text, proof drafts or source excerpts.
3. A uses the ordinary procedure. B applies selection. C adds independent
   advice. In B and C report lts-skill-selection in actual lead skills after
   the primary when used. Never nominate the selection procedure for --fit.
   Use `strategy preview TARGET --domain algebra --gap quotient lost-information`
   after initial analysis. Supply --failed with exhausted methods. Confirm every
   assumption and check the current target even on a historical match.
4. In adaptive mode a blocker or an explicit --trigger ambiguous, costly,
   unfamiliar, repeated-gap or conflict can open an advice window. Only with
   a positive allowance, an available slot and authorized budget, follow the
   delegation guide and the [strategist brief](strategist.md). Use a fresh
   handoff after start. Verify the actual role before trusting any advice.
   Preserve the independent answer before providing the lead's plan.
   Use `strategy advise ROUND NUMBER` with actual measurements and the
   chat models reference from that dispatch. Example shape

       {"selection":{"methods":{"reducer":["lts-witness-preservation"]},"prediction":"lemma"},"seconds":12,"tokens":null,"thread":{"id":"HOST_THREAD","since":123}}

   Optional revised uses the selection format. Missing token data stays null.
   When unavailable, over budget or unverified, keep the lead decision and
   report the limitation. Never omit expenditure from the actual attempt.
5. Freeze the final decision with `strategy choose ROUND NUMBER` and a selection
   on stdin before recording. Include the reason, discriminating test and
   stop rule in the visible handoff. Use ordinary chat record with the actual
   role skills, values, contribution, independent review and available threads.
   Report measured totals once including live advice. If any component is
   unknown keep the gross cost unknown. Never infer use from a recommendation.

## During work and after close

At a changed milestone before record, use `strategy monitor ROUND NUMBER`
with event, evidence (new local SHA-256 digest only), remaining seconds,
active team size including the lead, and optionally the observed MCP stall
signal. Events include progress, partial, complement, refuted, exhausted,
missing and the trigger values above. ESCALATE permits one fresh consultation
under the same checks. STOP_ROUTE concerns that approach only. Desk STOP,
cancellation and hard caps always take precedence.

After closing a shadow round, use `strategy replay ROUND NUMBER` for a fresh
worker with the frozen context and original public statement at that revision.
Keep later outcomes, methods, history and the lead's decision out of its input.
Skip if the original evidence or a separate approved review budget is missing.
Use advise as above without revised. Never charge shadow work to the original
attempt. Inspect differences privately with `strategy compare ROUND`.

Use `strategy signal ROUND NUMBER` after close for a supported gap, for example
{"kind":"missing-method","skills":[]}. Inspect `observer skill-gaps` before
proposing any change. Never edit a skill or start new work from a finding.
