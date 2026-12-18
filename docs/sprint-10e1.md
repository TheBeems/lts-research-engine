# 10E.1 · Private research workspace

Use an [installed engine](sprint-10a.md). Choose a private parent outside existing projects and version control. The new directory must not exist. Keep it on a protected local disk. The contents are plaintext. On Windows permissions inherit from the parent.

```sh
lts-research init my-research --pilot
cd my-research
lts-research --project . doctor
lts-research --project . run preview
lts-research --project . ui
```

Open this directory as its own project. Use the project flag on every command to avoid using global settings. A separate [Research AGENTS.md](../lts_research/templates/research/AGENTS.md) covers the protocol, Vault checks, scientific method, delegation, budget decisions and verification. The [engineering guide](../AGENTS.md) stays in the source checkout. Check for inherited instructions before any assignment. See [OpenAI's project instruction lookup](https://developers.openai.com/codex/guides/agents-md/).

The default selection uses Quick research, Balanced, Focused and One Proof Away. The optional pilot selects Deep research with observation enabled and creates an empty vault/history archive. It grants no live authorization. Both keep local Lean, paid extra credits and publication off. The .lts directory holds the project marker and settings. The workspace directory is for local inputs. Store experiments, proofs and reports separately. No existing records, user configuration or credentials are copied. The project ignores every file in Git. That safeguard does not provide encryption.

Doctor checks the exact guide, required directories, settings, SQLite search support and permitted history. A pass establishes local readiness only. A changed guide, redirected root or child path or missing database stops project access. If creation fails keep the partial directory for inspection and choose another new path. For upgrades back up the entire closed project, retain the previous installation and use the matching guide. No automatic migration or deletion occurs.

## Evidence

On Windows ARM64, 20 new pilot projects took 313.4 ms p95. Doctor took 8.44 ms p95 across 100 warm checks. The research guide costs 784 o200k_base tokens. Initialization performs no model calls or provider probes. Five warmups precede the warm sample. The engineering guide alone measured 870 tokens. These guides serve different purposes. Their lengths do not establish session savings. The tests exercise damage, isolation, default choices and restart. The distribution smoke test repeats initialization outside the checkout. The HTTP rejection test declares the excessive length before sending a body to avoid a Windows socket reset obscuring the expected 413.
