# Sprint 05 · Public Wiki discovery and staged Codex previews

[Baseline f95aa5d](https://github.com/TheBeems/lts-research-engine/commit/f95aa5dfdcc7f2fdfa2cb45b2e4ef865b22c3196) · [Candidate 8007baf](https://github.com/TheBeems/lts-research-engine/commit/8007baf55a4e402c65dc53ec201a3feec1f5bc79) · [Measurement report](sprint-05-results.json)

**Decision, 17 December 2026.** Enable explicit read-only discovery and offline previews. Keep host dispatch disabled. The baseline had neither live discovery nor a host probe. No research rounds, paid calls, private prompts, credentials, submissions or Lean runs were involved.

## Try it

Use only public inputs. The first three commands contact the public Wiki. Select a role with the requested operation. The chosen profile determines route order. A permitted fallback can be selected explicitly with `--provider`. Failures never switch sources automatically.

```sh
python -m lts_research wiki problem.brief ABC.abc --profile deep-research --role scout
python -m lts_research wiki atlas.list --profile deep-research --role scout --limit 5 --pages 2
python -m lts_research wiki lemma.search Nat.Prime --role researcher --profile deep-research --provider wiki-http
python -m lts_research codex preview --team balanced
python -m lts_research codex probe --team solo
```

Other public operations include `problem.failures`, `atlas.target` and `lemma.read`. Use the exact problem or numeric declaration ID. Reuse `--revision COMMIT@BUILD` when following a result. The engine retains the raw response before rendering. Add `--evidence NEW_DIRECTORY` to save those bytes privately or `--full` for full HTTP rows. MCP text stays intact. The global atlas uses bounded HTTP pagination. Absence of row state remains unknown. Truncated identifiers invalidate the page. A changed build, failed permission or timeout stops the read. The first version does not automatically retry.

For optional CLI previews, explicitly enable `lts-cli` and network, route `preview.search` or `preview.frontier` to that provider and grant the operation to the selected role. Point `--cli-python` to a trusted Python environment containing lefttosolve-cli 0.1.0. Only these two commands are available. Preview text cannot authorize or verify a path.

The [Codex examples](../examples/codex/README.md) supply reviewed role instructions. `--compare DIRECTORY` shows file digest differences without echoing private settings. `--stage NEW_DIRECTORY` writes a new project only. `probe` uses temporary settings with no user credentials, asks the installed app server for effective configuration and model availability, then exits. Preview is offline by default. Launch always remains false. Staged named overrides are validated locally. Actual inherited prompts and runtime isolation remain unverified without a model session.

## Evidence

Replayed the four [prior integration cases](evidence.md) on stored public bytes from build 2026-12-16T18:59:16.187Z. Frontier, unlocks, declaration and search had 20,279, 4,816, 5,269 and 3,197 input bytes. Rendered views used 1,287, 915, 5,477 and 576 bytes. The declaration retained its full fields and gained provenance. [Regression tests](../tests/test_discovery.py) cover missing row state, ellipses, private markers, changed revisions, duplicate pages, denied access, timeouts, rate limits, wrong scope and unsafe host settings. Pin the same representation when comparing changes.

The default Python client initially received 403. The identified project client succeeded. On Wiki build `2026-12-17T08:10:19.268Z`, revision `0301659c27b46e713a284ce9550d07b429019970`, the adapter negotiated six permitted MCP tools. Read-only elapsed seconds including revision checks were 1.707 for the ABC.abc brief including discovery, 0.836 for failures, 1.159 for the scoped unlock, 1.775 for Nat.Prime search and 0.806 for declaration 1013285. Two global HTTP atlas pages took 1.280 s. No automatic retries. These are individual observations. The optional CLI took 2.78 s for live search and 1.69 s for frontier. Offline CLI import startup over 20 new processes measured 1.015 / 1.042 s median / p95.

Codex CLI 0.163.0 read Solo, Balanced and Advanced correctly with delegation off, two and four additional threads respectively. The isolated host reported eight models, zero configured MCP servers and no matching Astra 6.3 or Sol 6.2. All three default teams therefore remained blocked. A separately tested Solo with gpt-6-luna high passed settings validation. Host discovery including teardown took 0.49–0.51 s per team. Initial Windows directory locks required a bounded cleanup retry. No global setting changed.

## Cost and reproducibility

Windows 11 ARM64, Python 3.14.3, Snapdragon X X1E80100, 16 GiB. [Synthetic runner](../tools/studies/discovery_bench.py), seed 173, Deep research, Advanced, Focused, One Proof Away. 46 Python tests passed. Twenty delayed requests across two permitted roles with equal grants yielded one source request in one scope and two across two scopes. Metadata probes are distinct from source reads. No model calls. Five warmups and 100 samples per case. Ten rows took 0.32 / 0.43 ms median / p95 against 25 ms. Seven workers took 1.75 / 2.90 ms against 100 ms. Peak runner RSS was 53,121,024 bytes.

The ten-hit shortlist and complete selected declaration used 404 versus 1,254 raw JSON tokens, down 67.78% against 40%. A second delivery of the shortlist costs 205 more tokens. The [report](sprint-05-results.json) breaks down registered guides and schemas. Staged project and role instructions used 393–409 tokens per specialist. Synthetic eligible descriptors ranged from zero to 190. Selected guides are references only. These are response and configuration measurements. Live per-agent usage and effective tool schemas remain unknown.

Run `python -B -m tools.studies.offline_bench bench verify --suite S05` or `bench compare --suite S05`. Recount offline with cached tiktoken 0.14.0 using `python -B -m tools.studies.trials S05`. Roll back through a revert PR. Retain user-controlled staged copies for separate inspection.
