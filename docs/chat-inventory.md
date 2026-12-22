# What runs in a Codex research chat

Inventory for the native-chat change against a2ed851. Counts include blank lines and docstrings.
They describe the distribution. Run-specific calls and tokens must be measured separately.

| Component | Size | Purpose |
|---|---:|---|
| Codex | 1 lead and 4 named specialists | Chat, source checks, reduction, Lean drafting and independent review |
| Installed project skills | 18 | On-demand instructions for research, methods, setup, delegation, review and delivery |
| Hawktalk lts-mcp 0.1.9 | 27 tools, previously 1 exposed | Assigned problem evidence, reuse and local coordination |
| Hosted Wiki registration | 6 tools | Index, brief, dead ends, lemma search, declaration and unlocks |
| Official LTS client | 6 permitted selection commands | One assignment per real lease |
| Engine Python package | 126 files, 19,673 lines | Project settings, evidence, archive, analysis, compatibility, trials, simulations and benchmarks |
| Python under tools | 6 files, 759 lines | Developer checks, packaging, installation and onboarding |
| Python under tests | 65 files, 10,215 lines | Local regressions, fake hosts, desk and GitHub fixtures |

The package previously had 19,565 lines in 126 files. The native path removes the score module.
The new chat module has 218 lines, plus changes to existing helpers. Total package size increased
by 108 lines. This is a workflow simplification. Retiring the historical runtimes is separate work.

## Project MCP

The [project template](../lts_research/templates/codex/mcp.toml) exposes the full pinned server.
The earlier solver role listed 14 tools, of which the Codex allowlist exposed only lts_find_problems.
The old isolated catalogue adapter remains search-only. It never ran the native desk workflow.

| Function | Hawktalk tool names with lts_ prefix omitted |
|---|---|
| Status and maintenance | status, sync, refresh_live, prior_art_refresh |
| Lookups and screening | find_problems, problem_state, check_competing_prs, triage_batch, science_problems, prior_art_check |
| Wiki | wiki_search, wiki_decl, wiki_frontier, wiki_unlocks, wiki_dossier |
| Coordination | team_create_plan, team_status, team_claim_lemma, team_post_result, team_ratchet, team_export_plan |
| Failure analysis | stall_record, stall_status, negative_space |
| Preflight and follow-up | submit_preflight, review_next, ci_snapshot |

The lead uses the assigned ID. Index updates, science lookups, candidate ranking and review queues are
outside routine selection. No MCP tool here replaces official next, beat or release. The hosted Wiki
registration is unchanged. Global services and Codex's built-in tools are outside these counts.

## Python surface

These are argparse leaf commands (one parser with no more subparsers). Options and positional actions
are not counted separately. The CLI went from 39 groups and 123 leaves to 40 groups and 128 leaves.

| Purpose | Groups | Leaves |
|---|---|---:|
| Native bookkeeping | chat (status, recall, record, close, outcome) | 5 |
| Setup, consent, recovery and older launchers | init, doctor, observer, settings, confirm, trial, campaign-status, campaign-recover, next, local-only, install, upgrade, configure, ready, start | 15 |
| Team and configuration | profile, team, run, ui, setup, codex | 33 |
| Local research and evidence | queue, source-cache, prepare, screen, catalogue, wiki, snapshot, target | 20 |
| Historical sessions and evaluation | dot, session, telemetry, research, verification, learning, bench | 28 |
| History and delivery | vault, archive, delivery | 27 |

For a normal chat round, see the [lead instructions](../.agents/skills/lts-research/SKILL.md).
The lead can request observer status/advice and archive operations directly. The chat helper validates
private input, computes aggregates, supports exact lookup and hands off a single private proposal.
It contains no ranking, agent invocation, public publishing or timer loop.
