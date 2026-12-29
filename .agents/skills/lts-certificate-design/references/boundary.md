# An exact dual check

Maximize 3x+2y with x,y ≥ 0, x+y ≤ 4 and x ≤ 2.
Twice the first upper bound plus the second gives 3x+2y ≤ 10.
The feasible point (2,2) attains ten. The upper bound uses nonnegative
multipliers and exact coefficient comparison. Feasibility alone only
gives a lower bound on the maximum.

Replacing the multiplier 2 by 1.999 makes the second coefficient too
small. A floating tolerance can conceal the failure. With independent
bounds x,y ≤ 4, a deficit of δ in each coefficient costs at most 8δ
for δ ≥ 0. Account for it with outward rounding or return to exact
rationals. Without variable bounds this repair has no stated guarantee.
