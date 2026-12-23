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

Before each launch or follow-up, run `lts-research chat models` in the trusted private project.
Keep its numeric `since` for this dispatch. Report the lead's expected and observed settings. The
current lead cannot change its own model. If role files differ from the selected team, report the
conflict and reconcile the configuration before using that role. Never guess a replacement.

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
A mismatch must be disclosed immediately. Stop sending that worker new work and request approval
before accepting a different pair. For unverified results retry once after the turn finishes and
report any missing evidence explicitly. A launch request or agent self-report is insufficient.
Never use unknown or mismatched results as evidence of the configured model's performance.
Keep UUIDs local and transient. Never send them to another agent, a report or a service.

## Roles and review

1. Announce the ID and each specialist's question in chat. Respect project eligibility and available
   concurrency. With four total slots use waves. Keep independent tasks parallel.
2. lts_wiki_scout checks prior attempts, declarations and source provenance. lts_reducer tests the key
   implication or finds a counterexample. lts_lean_formalizer checks exact types and drafts Lean statically.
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
