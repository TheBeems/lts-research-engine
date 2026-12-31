# Sprint 10A · Install, verify and recover

Use a trusted checkout of this repository, Python 3.11+ with SQLite FTS5 and a new virtual environment. The build downloads setuptools if uncached. The installed core has no third-party runtime dependencies. No global installation, account, model, Lean, Node or MCP server is needed for the demo.

## Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-deps .
.\.venv\Scripts\python.exe -m lts_research snapshot sample --output demo.json
.\.venv\Scripts\python.exe -m lts_research catalogue build demo.json --output demo.sqlite
.\.venv\Scripts\python.exe -m lts_research catalogue search demo.sqlite demo
```

## Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --no-deps .
.venv/bin/lts-research snapshot sample --output demo.json
.venv/bin/lts-research catalogue build demo.json --output demo.sqlite
.venv/bin/lts-research catalogue search demo.sqlite demo
```

Use unused demo paths. Default Quick research can read the sample. A profile without a permitted snapshot route fails closed. The demo has five synthetic records. Use `python -m pip wheel --no-deps . --wheel-dir dist` for transfer to another computer, then install the exact trusted wheel with that computer's virtual environment Python using `-m pip install --no-index --no-deps PATH_TO_WHEEL`.

## Optional stdio integration

Configure a compatible client to start the environment's `lts-research-mcp` with separate arguments `/absolute/path/to/demo.sqlite`, `--profile`, `quick-research`, `--role`, `researcher`, `--provider`, `sqlite`. Use a Windows absolute path on Windows. The equivalent module invocation is `python -m lts_research catalogue serve FILE`. Both accept --config-dir (before catalogue for the module). The MCP entry only serves read operations and rechecks the run digest. A changed grant requires restart. Installation does not register clients or start servers. Pip creates local launcher shims, including .exe files on Windows. Use the module form when local policy restricts generated shims.

## Recovery

Stop clients before backup. Keep private settings and Vault directories outside Git and the environment. Preserve a consistent closed copy including any SQLite companion files. Use the [Vault guide](sprint-06.md) for verified import into a new workspace, followed by index rebuild. Preserve a reader compatible with any observation fields. For damaged settings, point --config-dir to a fresh directory, validate the backup there first and retain the original. Remove the package with the same environment Python and `-m pip uninstall lts-research-engine`. This preserves personal data. Reinstall the previous trusted wheel in a separate environment for rollback.

## Evidence

Run `python tools/check_distribution.py` from the checkout. The test stages tracked source, inspects the wheel, installs offline from that wheel, tests all profiles, a blank copy, Codex staging, both entry points and removal. CI also runs --launchers on Windows and Ubuntu. The local Windows test used isolated Python entry point metadata, so it did not need to launch generated Windows shims.

On Windows 11 ARM64 with Python 3.14.3 the wheel had 60 entries and 101,763 bytes. A single isolated install took 1.35 s. The first search in each of 20 fresh processes took 295 ms p95 on five records with OS caches retained. The reference catalogue serve and new entry returned identical 1,500 bytes across initialization, listing and one query. Added payload cost is zero tokens. No models or external tools ran during the demo. This small smoke test cannot establish end-to-end performance. The separate hour-long simulator is reproducible with `python -m tools.studies.soak` and is evaluated in 10D.
