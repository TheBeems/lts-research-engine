# Source and scope

Public methodological inspiration: theblobinc/Witness-State-Theory,
[OMA.tex](https://github.com/theblobinc/Witness-State-Theory/blob/main/labs/wst-hodge-lab/lean/merged/OMA.tex)
at Git blob `ef7f1cf40595306da191aa75fe936fd87aa18c21`,
paragraph “Generic avoidance (classical and finite kernel criterion)”.
[Exact Git blob](https://api.github.com/repos/theblobinc/Witness-State-Theory/git/blobs/ef7f1cf40595306da191aa75fe936fd87aa18c21).
Check the pinned blob, not the moving main page, for exact wording.

The source describes a Macaulay coefficient matrix from a fixed
homogeneous ideal and suitable linear forms. A degree bound obtained from
individual variable-power membership identities makes every monomial at
that degree a linear combination of the columns. A selected nonzero
minor then certifies the claimed generic avoidance. The finite
square-minor criterion is described as Lean-verified, while the
construction from Nullstellensatz is classical and not yet fully kernel
checked. Geometric realization, boundary support and the general Hodge
conclusion remain separate premises. These skills transfer the elementary
method and explicit scope checks, not the source's unproved claims or
external Lean imports.
