# Selecting a transformation

## Reduce or split

For a relabeling, rotation, reflection, rescaling or permutation, test
admissibility in both directions. For a universal property give a map
to a representative and a proof from that representative back to each
input. For labeled counts weight by orbit sizes, accounting for stabilizers.
For multiple normalizations prove independence where the target needs it.
Separate zeros before dividing. Check order reversal under negative scaling.

For projections, verify their images, the relations among them, and how
every object is reconstructed. For a direct sum prove independence as well
as spanning. Equal dimensions alone allow repeated copies of the same image.
For nonlinear costs retain cross terms. For a symmetry of equations over
an extension field, justify descent to the required field.

## Break an ambiguity

Exhibit admissible inputs with the same summary and different required
outputs. Prefer a single extra bit, orientation, boundary value or phase.
If available derivatives or shifts can distinguish them, try
[differential reconstruction](../../lts-differential-reconstruction/SKILL.md).
Prove separation on every relevant fiber. Auxiliary labels must be available
at the point of use or eliminated before returning. Perturbing a problem
requires a transport or limit argument, including all degenerate cases.

## Discover an invariant

Write each allowed transition T and its domain. Try parity, a residue,
a weighted sum, a ratio, rank or a potential V. Use small examples to
reject candidates. Calculate V(Tx) − V(x) symbolically on every branch.

- For conservation, show the difference vanishes or give the exact
  congruence. Compare endpoints. A mismatch can support a
  [structural obstruction](../../lts-structural-obstruction/SKILL.md).
- For bounded drift, sum the bounds over the actual allowed transitions.
  A one-step bound may grow without limit.
- For termination, prove strict descent in a well-founded order outside
  the terminal set. For blocks, prove each block ends after finitely many
  steps from every relevant start. Rule out infinite plateaus. A sampled
  downward trend or strict decrease among positive reals is insufficient.
