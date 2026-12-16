# Sprint 00 scorecard

[Scope](sprints.md#s00) · [Baseline ae90685](https://github.com/TheBeems/lts-research-engine/tree/ae90685cfd68b85c0ef3f80e91b8c2284e50cbfe) · [Delivery decision](decisions/0001-delivery.md)

**16 December 2026.** This sprint changes the development workflow. The research engine, policy and example configurations are unchanged. [PR #1](https://github.com/TheBeems/lts-research-engine/pull/1) records the final head, checks and squash commit. The measurements below cover [candidate 6d5b2b6](https://github.com/TheBeems/lts-research-engine/commit/6d5b2b69d52ac25c118ceae37ffefa4a0e9c1c13).

## Correctness

| Check | Evidence | Outcome |
|---|---|---|
| Offline tests | 20 synthetic policy checks and seven profile tests, including 108 run configurations | Pass |
| Hosted checks | [First PR run](https://github.com/TheBeems/lts-research-engine/actions/runs/49900378088) passed on Ubuntu with Node.js 24. Automated review of that candidate reported no findings. | Pass |
| PR metadata | Invalid title rejected. A valid title on the previous change without a changelog was rejected separately. | Pass |
| Local hook | Topic branch and same-named tag allowed. Deletion of main and a multi-ref push targeting main rejected on synthetic input. | Pass |
| GitHub merge preferences | Read back squash only, PR title, blank default body, automatic deletion and unchanged private visibility. | Pass |
| Hosted branch protection | Protection and ruleset endpoints both returned HTTP 403. The plan excludes private repository protection. No billing or visibility change. | Blocked |

## Development overhead

The same unmodified suites ran on Windows 11 ARM64 (build 26200, Snapdragon X X1E80100, 16 GiB, Node.js 26.14.0). Each pair alternated command order. A parent Node process timed 20 fresh processes per command with `performance.now()` and `execFileSync`, including startup and captured output. Both used the spec reporter and the normal OS disk cache. The median averages the two middle readings and p95 is the 19th sorted value.

| Command | Median | p95 |
|---|---:|---:|
| `node --test --test-reporter=spec policy.test.mjs examples/profiles.test.mjs` | 262.81 ms | 286.00 ms |
| `node --test --test-reporter=spec` | 276.37 ms | 305.34 ms |

Discovery added about 14 ms at the median in this sample. It automatically picks up new test files. Hosted setup time, peak memory and product performance were outside this comparison.

## Token efficiency

The root [agent instructions](../AGENTS.md) contain 870 tokens using tiktoken 0.14.0 with `o200k_base` on UTF-8 text normalized to LF. The ceiling is 1,500. The previous revision had no root instructions in this repository. The checks use no models. Session-level usage and downstream savings remain unmeasured.

## Decision

Adopt the PR workflow and keep hosted protection open. A local hook covers only checkouts where it is installed. Verify successful checks before every merge. The [delivery decision](decisions/0001-delivery.md) documents activation and rollback. Proceed to S01 with the existing offline suites as a regression baseline.
