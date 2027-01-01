# 10E.3 · Start with earlier research

Use a [private pilot workspace](sprint-10e1.md). A new workspace includes the [research skill](../.agents/skills/lts-research/SKILL.md) in .agents/skills/lts-research. It explains how to prepare a decision, inspect a checkpoint and select a method. Existing projects retain their files. They can still use the commands directly. See [Codex skills](https://developers.openai.com/codex/skills/).

## Rehearse offline

From a disposable Deep research project, create synthetic data at unused paths.

```sh
lts-research --project . snapshot sample --output workspace/pinned.json
lts-research --project . catalogue build workspace/pinned.json --output workspace/catalogue.sqlite --role scout
lts-research --project . research prepare workspace/pinned.json catalogue/alpha --source-role scout --assumptions "positive n" --catalogue workspace/catalogue.sqlite --local-query demo --skill auto
```

For a restart test copy the [synthetic entry](../examples/attempt.json) to experiments/attempt.json and the [experiment](../examples/experiment.json) to experiments/case.json. The snapshot doubles as a harmless example attachment.

```sh
lts-research --project . vault record vault/history workspace/pinned.json catalogue/alpha experiments/attempt.json workspace/pinned.json --assumptions "positive n"
lts-research --project . vault rebuild vault/history
lts-research --project . research prepare workspace/pinned.json catalogue/alpha --source-role scout --assumptions "positive n" --case experiments/case.json --skill auto
```

Repeat with changed assumptions. Expect revalidate and no checkpoint facts. For a real assignment replace the demo with a complete authorized import and the actual conditions and artifact. Use the same literal assumptions at recording and retrieval. To see the project in the browser use `lts-research --project . ui --snapshot workspace/pinned.json --vault vault/history`.

## Read the result

- The lead opens the exact source under an explicit reader's grant. Deep research uses scout for snapshot access and researcher for the method. Quick research can omit the source role. For Formalization use --source-role lead --role formalizer. The selected profile stays fixed. Reviewers use [independent review](sprint-07.md) with the original question.
- The latest attempt on the target is checked first. History reports up to five recent references including the selected recent attempt, plus a continuation flag. A matching ID alone is insufficient. Revision, statement, definitions, snapshot and assumptions must match and the artifact must pass its digest check. Matching evidence can still be mathematically wrong. Disabled or absent history gives no evidence about prior work.
- Supply --attempt with a known digest to inspect a different record. Use --full for expanded facts and public evidence. [Vault commands](sprint-06.md) retrieve the actual attachment. Use --similar with a private phrase for related attempts only after rebuilding the private search projection. A stale index stops the query. Cross-target analogies cannot resume work.
- Use --case to propose an experiment. A mechanism repeated anywhere on the same exact pin requires explicit --new-evidence or a different route. The guard compares normalized wording. The lead must assess semantic similarity, older attempts and the quality of new evidence. Auto selects at most one role-approved local card, prioritizing finite certificates for an unbounded range. It can return no guide. Omit --skill for no card. No third-party code runs through a card.
- SQLite compares the requested record and revision against the pinned source. Related hits are discovery leads. For Hawktalktech replace the catalogue option with --hawktalk and a [prepared local database](sprint-04.md) plus a trusted --hawk-python. Supply --local-query explicitly. This provider offers metadata only.
- Public search requires --public-lemma with public text and --provider wiki-mcp or wiki-http. Never send private notes. Only that query goes to the selected [Wiki search route](sprint-05.md) with fixed pagination and revision checks. Use --revision to pin the Wiki build. The Wiki revision and target revision remain separate. Verify full sources before use. There is no automatic failover.

To roll back, retain private records and use the earlier standalone Vault, catalogue and research commands. Remove only the new skill from a closed project if required. There is no archive schema migration.

## Evidence

Windows ARM64, Python 3.14. Start with the [preparation fixture](../tests/test_prepare.py) and append [synthetic records](../tools/studies/vault_bench.py) 0 through 999, then rebuild the private index. Measure a first call, five warmups and 100 timed calls with the same selection. Each call opens its own archive. Measure peak Python allocation separately via tracemalloc. These timings exclude process startup and overlapped other tests.

| In-process operation | First ms | Warm p95 ms | Peak bytes | o200k_base tokens |
|---|---:|---:|---:|---:|
| Existing resume with known reference and snapshot | 2.31 | 1.83 | 23,909 | 195 |
| Find checkpoint and prepare target | 6.71 | 7.10 | 25,791 | 340 |
| Also select one approved card | 4.79 | 7.97 | 25,694 | 449 |
| Also search interior in history and demo in SQLite | 13.43 | 26.08 | 47,840 | 877 |
| Also load the example experiment and check for repeats | 18.54 | 25.09 | 49,522 | 1,045 |

Counts cover canonical response bodies. The new project skill adds 346 tokens when read. Expanding the card-bearing checkpoint costs 551 tokens for the complete response, or 1,000 if both forms are requested. Direct resume remains cheapest with a known reference. Exact discovery scans target IDs without requiring a second database. Experiment checks can inspect all same-target records. Reassess indexing for larger archives.

On 17 December 2026 the read-only public query Nat.Prime returned three results via each adapter on Wiki build 2026-12-17T12:40:46.227Z at commit 9b75ed6af8c3e706d2224caff2a4d20ea7b0b25a. One replay per route including retrieval and local preparation took 1.36 s via MCP and 0.47 s via HTTP. These observations cannot establish a speed ranking. The complete response with a synthetic checkpoint measured 515 compact vs 1,162 expanded tokens via MCP and 518 vs 1,328 via HTTP. Requesting both costs 1,677 or 1,846 respectively, before host overhead. MCP text headings retain private markers and are explicitly partial. Unrecognized formats retain the full response.

A real local Hawktalktech 0.1.4 backup and prime query on the 4,000-row synthetic corpus returned three results in 380 ms and 809 tokens. The adapter refused 0.1.3. No user history or model usage was collected. The offline suite blocks real Wiki clients and tests stale evidence, a missing artifact, denied providers, an older repeated mechanism, role grants and separate review. A fresh-process rehearsal reproduced empty, matched and revalidate states. No scientific result, usage saving or live team performance is inferred.


## Selective structural method extension

Expected behavior: a concrete boundary/gluing/repair/rank gap nominates
ATG, while a concrete joint/temporal observation gap nominates Witness
Preservation. Both lead and Strategist can select them. Normalized
failure and rank-minor use existing dedicated routes. The highest-risk
failure is giving a generic target a trusted theorem or reconstructing
fresh shadow/control evidence; neither is allowed.

The local GLN/DUO atlas returns bounded pinned advisory cards only, with
an optional manual Riemann-8K source pointer. See
[Method Strategist](method-strategist.md#selective-glnduo-structural-reference-discovery).
Evidence is tested through actual installed-project CLI preview and
lead/adaptive start dispatch, unrelated/explicit queries, public-only
bounded packet reconstruction and frozen shadow/trial paths. The existing
historical evaluation inputs remain unchanged. No new scientific result,
performance gain or model cost saving is inferred; no live run is started.

An in-process synthetic catalogue check on 29 Dec 2026 (one first
call, five warmups, 100 repetitions with other local work active; peak
Python allocation measured separately) returned the following canonical response sizes. The baseline
without this adapter has no atlas result; no end-to-end speed comparison
or token saving is inferred.

| Adapter operation | First ms | Warm p95 ms | Peak bytes | Response bytes |
|---|---:|---:|---:|---:|
| Unrelated gap, no atlas output | 0.558 | 0.333 | 10,672 | 2 |
| Three exact gluing/repair/complexity gaps | 0.184 | 2.276 | 10,918 | 2,702 |
| Same query, bounded theorem packet | 2.796 | 3.425 | 13,042 | 2,495 |

No model, transport, private research data or external source query was
used. Complete agent token costs and observed scientific impact are unknown.
