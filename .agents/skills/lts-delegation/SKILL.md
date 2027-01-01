---
name: lts-delegation
description: Delegate LTS work visibly through native Codex subagents in the current chat.
---

# Research Five

The current conversation is the lead. Use the host's native spawn, message, wait and follow-up tools.
Use the selected team and the installed role files. A task name alone never selects a worker model.
Do not use a background process, app-server, simulated agent, private engine reservation or second lead.
If the host lacks delegation, report the limitation before taking multi-agent work.

## Required model handoff

Use `lts-research chat models` for the roster. For an assigned problem with private
storage use `chat models --round ROUND --target ID --available FREE --select ROLE ...`
once per dispatch wave. Count only free specialist slots. Include `--team-size N`
on the first selection if the user limited the team including the lead. The diary
retains this ceiling and distinct roles per problem across follow-ups. Keep one
role for independent review if delivery is possible. Launch only returned agents.
Reconsider deferred roles after a slot opens. Check budget and live workers first.
Keep its numeric `since` for all roles in that wave. Report the lead settings and roster
on first use and changes only. A verified lead override is valid. Keep that model and effort.
Skip roles listed in unavailable and continue with eligible roles. Never guess a replacement.

For every new specialist or closeout observer, explicitly pass the entire corresponding
`agents[role].spawn` object to the native spawn tool. Add only the message. This skill requires
`task_name`, `fork_turns="none"`, `model` and `reasoning_effort` exactly as returned.
Read the indicated roleFile and include its instructions in the fresh message. For the observer
use the closeout instructions and the explicit project subagent defaults returned by this command.
Announce role, requested model and effort in chat. Check host availability when exposed.
If the host cannot honor the pair, name the affected role and limitation. Never silently inherit,
substitute or downgrade. Continue independent authorized work while resolving that role.

After the first turn starts and after each follow-up, use the exact child thread UUID returned by
the host with `lts-research chat models --check ROLE THREAD SINCE`. Repeat --check for parallel
workers. Report each observed model and effort in chat, alongside the requested pair on differences.
A worker mismatch affects only this worker. Disclose it, pause this role and continue independent
work. Preserve explicit user model requirements. For unverified results retry once after the turn and
report any missing evidence explicitly. A launch request or agent self-report is insufficient.
Never use unknown or mismatched results as evidence of the configured model's performance.
Keep UUIDs local and transient. Never send them to another agent, a report or a service.

For a frozen observed assignment append `--round ROUND --assignment NUMBER --attest`
to each worker check including repairs. Save the handoff timestamp after freezing.
Omit threads from the subsequent record. For post-close shadow work follow the
selection workflow and use strategy replay and advise for instance verification.
The closeout observer still uses the ordinary check.

## Roles and review

1. Announce the ID and each specialist's question in chat. Respect project eligibility and available
   concurrency. With four total slots use waves. Keep independent tasks parallel.
   For a difficult full-proof request, apply [root-first proof composition](../lts-mathematical-research/references/root-composition.md).
   Assign genuinely different mechanisms or complementary obligations, not
   duplicate searches; keep a common exact interface and the lead synthesis.
   Use sequential work if there is no independent capacity. Reserve the
   existing independent reviewer; do not spend the review budget on another route.
2. Before expensive formalization, compare the proposed result with the
   closest prior work. Check hypotheses, covered cases, endpoints and bounds.
   Reuse existing evidence. Ask lts_wiki_scout only about unresolved overlap
   or provenance. Keep uncertain novelty open and pursue the uncovered part.
   Give lts_reducer one blocking implication, its allowed premises, the
   decisive test and the proof or counterexample needed by the caller.
   Ask for the method actually used and its effect. Apply the result to the
   original goal before proposing another reduction. Preserve the assigned
   experimental brief. lts_lean_formalizer checks types and drafts Lean statically.
3. Start lts_proof_reviewer in a fresh context without prior chat or the author's reasoning. First obtain
   independent requirements from the original problem. Then send the pinned candidate for review.
   Require exact scope and digest. Changed bytes require a new review.
4. Provide each agent only authorized public evidence, deadline, stop rules, selected skills and desired output.
   Choose relevant methods from `chat skills` and explain their fit. Request a compact list of methods
   actually applied, primary first, with one observed outcome per skill across all follow-ups.
   Omit unused suggestions. Keep time and usage at role level.
   No specialist delegates, takes a lease, submits, changes policy, accesses credentials or writes the Vault.
   Collect findings in chat. Reuse existing workers when useful. Stop remaining work on STOP or cancellation.
   The lead records actual participation, progress, decision, uncertainty and outcome.
