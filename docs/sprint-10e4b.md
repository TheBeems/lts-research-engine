# 10E.4b · Prepare for a controlled pilot

## Signed-in capability check

From a trusted private workspace use `lts-research --project . setup codex --signed-in`. This explicit diagnostic may contact the account service through Codex. It opens no model thread, writes no role files and returns no account details. Normal preview and doctor do not access the signed-in catalogue. Use `setup codex --probe` separately to test the generated configuration with an isolated home. Neither grants authority to launch workers.

The signed-in path uses the Desktop runtime when supplied, otherwise the trusted Codex executable on PATH. It reads the local configuration to disable declared servers for this process, disables plugins, apps, shell and web search and checks for unexpected tools. Use a trusted host and home. This diagnostic cannot guarantee runtime isolation or override managed policy. Unavailable authentication, truncated inventories or unsupported settings require review. The output lists only selected models and names the roles missing a match. Never substitute another model automatically.

On 17 December 2026 a single Windows check took 1.55 s and returned twelve models, matching all Balanced assignments. The isolated check took 1.06 s and found eight models, matching only the CI reader. These are different runtime environments and the timings do not establish a general ranking. The [synthetic two-page Solo test](../tests/test_host.py) took 69.7 µs first call and 8.7 µs p95 across 100 in-process calls after five warmups. Separate peak Python allocation was 1,560 bytes. The compact fixture response measured 50 o200k_base tokens. Neither probe spends model tokens.

The preceding 10E.4a live synthetic tests confirmed High on Astra, Sol and Luna in separate ephemeral threads. Medium and Max were advertised only. A random marker remained with its own thread in that test. Four completed turns measured 8,898 uncached input plus output tokens. An interrupted turn had no counters. Keep its cost unknown. These observations do not establish isolation of a full native team.

Rollback by omitting the signed-in option. No user-wide Codex configuration is changed.
