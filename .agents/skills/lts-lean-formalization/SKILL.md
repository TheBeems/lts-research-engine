---
name: lts-lean-formalization
description: Match imported names, implicit parameters and the exact declaration before drafting.
---

# Assess formal feasibility

Read the exact declaration, imports and referenced definitions at the pinned revision. Expand implicit arguments, coercions and typeclass requirements. Verify candidate lemma signatures against source and keep required attribution.

Trace the hardest mathematical step to a typed obligation. Identify gaps and give a static feasibility verdict before expensive work. Use $lts-lean-draft only for an assigned file. Leave all Lean execution to official upstream LTS checkers.
