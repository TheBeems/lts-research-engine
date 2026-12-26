# Choosing a necessary condition

Start from the cheapest prediction of existence. Fix the exact coefficient
domain, permitted moves and quantifier order. Stop when the proposed test
cannot distinguish success from failure.

| Structure | Prediction to derive | Check before excluding |
|---|---|---|
| Algebraic | An annihilating polynomial must have a particular root or factor | Minimality, field, multiplicity, specialization |
| Arithmetic | A solution survives reduction modulo m | All residue classes, denominators, primitive assumptions |
| Linear | Injectivity needs sufficient rank | Rank of the actual map, independent rows and base field |
| Analytic | A lower bound must fit below an upper bound | Common range, endpoints, constants, strictness |
| Geometric | Distances must satisfy triangle or Gram constraints | Degeneracies, dimension and metric |
| Topological | A proposed equivalence preserves an invariant | Continuity, inverse and applicable invariant |
| Combinatorial | Incidences counted in two ways must agree | Weights, overlaps and repeated objects |
| Dynamical | Reachable states obey a transition law | Every branch, permitted resets and exceptional states |

For repeated transitions try [invariant discovery](../../lts-symmetry-analysis/references/methods.md#discover-an-invariant).
For a proposed compression test [witness preservation](../../lts-witness-preservation/SKILL.md).
With tensor rank bounds compare the same tensor and field on both sides.
Avoid inferring failure of the target from failure of a chosen representation.
