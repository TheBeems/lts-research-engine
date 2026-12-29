# An exact enclosure

Suppose the assigned test requires √2 < 1.415. The rational bracket
[1414/1000, 1415/1000] suffices. Check positivity and square both ends.
The integer comparisons are 1,999,396 < 2,000,000 < 2,002,225.
Strictness follows from the strict upper comparison. A rounded display
of 1.414 alone supplies no enclosure. If the checker accepts only a
closed interval, tighten the upper endpoint to 14143/10000 and recheck.

For a transformed value, propagate outward through the entire expression.
For a reciprocal ensure the interval excludes zero. Keep truncation and
roundoff errors separate until combined by a justified bound.

Bind the unchanged input and result bytes, verifier version, convention,
direction of the inequality and exact comparison to the review. Test a
reversed endpoint and a false upper endpoint of 1.414 in a synthetic
fixture. Stop if the authorized checker cannot express the needed claim.
An independent arithmetic check is only supporting evidence.
