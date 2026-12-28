# Multidisciplinary LTS Research Engine — implementation plan

## Outcome and architecture

One lead coordinates a shared engine. An unspecified research request should eventually cover
all eligible fields, including future ones. Explicit assignments, project policy, budget ceilings,
official verification and publication permissions always take precedence. Keep the existing
production project unchanged during development. Enable the new default only after evaluation.

Request → registry → budget planner → subject procedure → specialists → independent review
→ official verification → private Vault → reports, Shadow and Evolve → next planning decision.

The main failure to prevent is treating discovery as authorization or sending a non-math
problem through the math desk. Unknown capabilities must remain unavailable.

## 1. Registry (PR 1)

Replace duplicate lists with one registry of IDs, names, sources, instructions, methods,
dependencies, verification, status and last observation. Discover official sections, preserve
previous observations during outages, flag changed instructions, support exclusions and explicit
selection. Distinguish discovered, validating, ready, limited, blocked and disabled. Automatically
activate only procedures with tested compatibility. Test the six current fields, a seventh,
unknown protocols, outages and math compatibility.

## 2. Subject procedures (PRs 2A–2G)

A. Define the common interface and preserve math step, open and formalize.
B. Add physics with model assumptions, symmetries and independent verification.
C. Add biology with safe formal model analysis and exact prior-result screening.
D. Add computer science with correctness and combinatorial analysis.
E. Add chemistry with abstract structure and graph checks, respecting release dates.
F. Add neurology with formal dynamics and stability, separate from clinical advice.
G. Integrate on-demand specialist selection, certified computations and interdisciplinary review.

For every field identify the official assignment procedure, evidence, verifier, files and
submission constraints. Assign lead, domain expert, method expert, solver and independent
reviewer functions dynamically within capacity. Exercise one supported route per field with
synthetic evidence. Reject mismatched verification, unsupported work and duplicate results.
Preserve official-only Lean checks and separate research and publication rights.

## 3. Adaptive planning (PR 3)

Target 60% equal coverage across eligible subjects, 30% promising work and 10% exploration.
For eight agent-hours and six eligible subjects this gives 48 minutes each plus 144 and 48
minutes respectively. Track elapsed and aggregate agent time separately. Carry deficits across
short rounds, finish work within hard limits, redistribute unavailable shares and reconsider
new availability. Test 2, 6, 7 and 20 fields, scarcity, explicit overrides and resource ceilings.

Initial opportunity weights are feasibility 25%, significance 20%, originality 20%, expertise
15%, affordability 10% and reuse 10%. Respect desk allocation. Preserve math 30/30/40 and its
duplicate diversion. Use only supported routes elsewhere.

## 4. Private evidence and reporting (PR 4)

Use a reversible additive migration tested on synthetic copies. Preserve exact IDs, subfields,
methods, routes, files, verification, provenance, agent time, cost, outcomes and related work.
Before expensive work check Vault, official status, notes, open, closed and merged PRs and
batches. Compare exact contributions and allow demonstrated new steps. Search analogous
structures across subjects and revalidate transferred assumptions independently.

Report per field attempts, verified results, submissions, acceptance, merges, credits, costs,
time, duplicates, open checks, insights, reuse, unused opportunities and recommendations.
Test collisions, unknown historical fields, rollback, cross-field retrieval and independent statuses.

## 5. Evolve and Shadow (PR 5)

Compare subjects, routes and methods against a fixed baseline. Keep Shadow independent,
private and advisory. Compare team, method, alternatives, prospects and reuse. Disagreement
alone proves nothing. Measure verified and original contributions per agent-hour, acceptance,
merges, credits, duplicate rate, cost per verification, reuse, coverage and difficult progress.
Protect equal coverage and exploration. Start with 20 comparable observations and at most
five percentage points of change per evaluation. Never exclude solely for performance.
Version and explain changes, reverse regressions and never change permissions. Test sparse
samples, deterministic replay, rollback and protected shares.

## Implementation entry points

See the [native subject cycle](../.agents/skills/lts-research/references/subject-cycle.md)
for the reviewed inputs, CLI and rollback. The native lead supplies official evidence and
resource counters. The cycle is an advisory coordinator. It cannot replace the official
desk, verify the truth of supplied summaries, issue a lease or publish work. Unknown fields
stay in discovery until a compatible procedure is tested and registered. The existing managed
continuous command stays math-only. Do not enable a project override before pilot evaluation.

## Delivery and rollout

Use eleven stacked PRs in order 1, 2A–2G, 3, 4, 5. Sprints 3 and 4 share the interface from 2.
Run local regression tests, historical simulations using sanitized fixtures and a mixed dry run.
No claims, live research, publication, production migration or installation during development.
Later, separately authorized private subject pilots, a two-hour integration pilot and an eight-hour
stability pilot precede evaluation and installation. Compare against math-only behavior and cost.
Keep the previous environment and project configuration for rollback. Update project overrides
and the local math route wrapper only during that rollout. Preserve time, agent and delivery limits.
