# Arithmetic tensor geometry: find a reference by situation

Use this index to select the *first falsifiable check* for the current
argument. Open the linked section and its source theorem when needed.
Do not treat a heading, example or template as evidence of a theorem.

| If the current argument needs… | Start with | Then, if applicable |
| --- | --- | --- |
| Transfer across fields or cost models | [Field and measure](boundary.md#field-and-measure-matter) | Verify the exact theorem scope |
| The definitions, hypotheses or format of a source theorem | [Identify the theorem](design.md#identify-the-theorem-being-used) | [Exact lower and upper bounds](costs.md#exact-lower-and-upper-bounds) |
| A spectral witness, or a rank bound that really uses the local maps | [Construct a witness](design.md#construct-a-witness-before-searching-for-prescribed-prices) | [Rank comparison on a cut](costs.md#check-a-rank-comparison-on-a-cut), [site count](design.md#check-the-site-count-before-using-a-spectral-point) |
| A tensor encoding with shared labels, selectors or overlapping reads | [Check readers](design.md#check-which-sites-read-the-output) | [Shared information](design.md#build-candidates-from-shared-information), [shared-label networks](costs.md#screen-shared-label-networks), [selector and output](design.md#price-a-shared-selector-and-its-output-together) |
| An optimized placement, geometric price or genuine strict gain | [Compare placements](design.md#compare-placements-on-the-same-finite-set) | [Joint price optimum](design.md#verify-a-joint-price-optimum), [attainable construction](costs.md#measure-the-gap-against-an-attainable-construction), [proposed spacing](costs.md#check-a-proposed-spacing) |
| Weighted cuts on an actual planar embedded graph | [Weighted planar cut decay](gaussian-model.md#independent-weighted-extension-of-the-cut-decay) | Check additive nonnegative weights, distinct crossing darts and exact return |
| Gaussian patch response, non-tree limitations or tight-set tradeoff | [Exact patch responses](gaussian-model.md#2-exact-patch-responses-and-shared-gluing) | Check topology, shared gluing, observer fidelity and joint cost |
| Exact gluing, residual correction or joint rank | [Gluing and charged residuals](gluing.md#four-checks-on-the-same-object) | Verify legal return, shared labels, correction cost and constraints |
| A proposed joint distribution or several requests sharing one resource | [Joint endpoint law](design.md#optimize-the-joint-endpoint-law) | [One center across requests](design.md#price-one-center-across-several-requests), [unequal summand prices](design.md#keep-unequal-summand-prices) |
| A signed expansion, approximation or simultaneous dyadic and norm error | [Simultaneous errors](costs.md#simultaneous-errors) | [Two error bounds on an actual contraction](costs.md#combine-two-error-bounds-on-an-actual-contraction), [separate errors](costs.md#retain-the-two-errors-separately), [shared maps before truncation](costs.md#choose-shared-maps-before-truncating-a-signed-expansion) |
| A claim involving several primes, valuations or adelic heights | [Simultaneous height comparison](places.md#simultaneous-height-comparison) | [Common minor across places](places.md#keep-a-common-minor-across-places), [approximation and transfer](places.md#approximation-and-transfer), [fix the lattice](costs.md#fix-the-lattice-before-comparing-primes) |
| A determinant, rational readout or denominator charge | [Charge a rational readout](costs.md#charge-a-rational-readout-on-the-selected-minor) | [Precision on the same determinant](places.md#count-precision-on-the-same-determinant), [shared denominators](costs.md#charge-denominators-shared-across-rows) |
| Measurements, dimensions, trace or overlapping tests | [Dimensions before entries](design.md#test-dimensions-before-searching-for-matrix-entries) | [Simultaneous measurements](design.md#charge-the-image-of-simultaneous-measurements), [overlap](design.md#count-overlaps-before-claiming-rank-loss), [sampled rank information](costs.md#check-the-information-in-a-sampled-rank-test) |
| A tensor power, repeated blocks or interpolation limit | [Packing repeated blocks](costs.md#packing-repeated-blocks) | [Polynomial closure](costs.md#interpolating-powers-in-polynomial-closure), [joint cost before a cap](costs.md#joint-cost-before-a-uniform-cap), [interpolation before its limit](costs.md#price-an-interpolation-before-relying-on-its-limit) |
| A changed witness, common approximation or loss of quantifier order | [Preserve quantifier order](costs.md#prioritize-the-source-theorem-and-preserve-the-order-of-quantifiers) | [One approximant for all exclusions](costs.md#keep-one-approximant-for-all-exclusions), [uniformity before precision](places.md#prove-uniformity-before-estimating-precision) |
| A quick worked transfer, shortcut test or written proof record | [Modular matching example](examples.md#a-modular-matching-table) | [Three shortcut tests](examples.md#three-tests-for-proposed-shortcuts), [calculation record](costs.md#entries-to-include-in-a-calculation) |

For an exact topic not listed, search the section headings in
[design](design.md), [costs](costs.md), [places](places.md) and
[examples](examples.md) locally. Read the matching section and the adjoining
hypotheses. Keep private research out of external searches.
