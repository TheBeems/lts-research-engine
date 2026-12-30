# Worked synthesis and failure tests

These are elementary stand-alone examples of the method. They do not
import a theorem about Collatz or replace the registered proof obligation.

## 1. Exact rational ranking synthesis, with an unbounded state domain

Consider states (i,j) in the nonnegative integers. The legal transitions are:

- if j>0: (i,j) -> (i,j-1);
- if i>0: (i,j) -> (i-1,j+2).

The terminal state is (0,0). Every other state enables at least one
transition. The target is termination of **every path**, not merely the
existence of a terminating choice.

Take the feature family V(i,j)=a i+b j. Normalize a positive decrement to
one and require nonnegative coefficients. Exact symbolic subtraction gives
the frozen rows

    b >= 1          (enabled first transition)
    a - 2b >= 1     (enabled second transition)
    a >= 0, b >= 0

No sample count is needed: subtraction cancels i and j on their entire
domains. An exact candidate is a=3, b=1. Both decrements equal one, V is a
nonnegative integer, and nonterminal states cannot dead-end. Thus every
path reaches (0,0) in at most 3i+j steps. This is the original consumer
proof, separate from obtaining the coefficients. One could derive the
same candidate by elementary substitution; an LP package is unnecessary.

### Failure by omitted unbounded guards

Change the second transition to (i,j)->(i-1,2j). Now its decrement is
a-bj. The exact rows are b>=1 and a-bj>=1 for **all** j>=0.

Testing only 0<=j<=J suggests a=J+1, b=1 (all tested rows pass).
At the legal outside input (i,j)=(1,J+1) the second edge has decrement zero.
The same template cannot solve the infinite domain: for finite a and
b>=1 a sufficiently large j violates a-bj>=1. This is a failure of this
linear ranking family, not a proof that termination is false. In fact
the lexicographic rank (i,j) is well-founded on pairs of nonnegative
integers, strictly decreasing on either transition. A valid replacement
checks both cases separately and proves the actual terminal condition.

### Failure by a missing descent-to-termination bridge

On states n>=0 with transition n->n+1, the rational-valued V(n)=2^(-n)
is strictly positive, strictly decreasing and bounded below by zero.
Nevertheless the actual infinite sequence 0,1,2,... exists; the
decrements tend to zero. A search for a strict sign alone does not prove
well-foundedness. An invariant, monotone inequality and terminating rank
have different consumers.

## 2. Genuine compressed Collatz rows, not residue approximations

For a positive odd integer x set T(x)=(3x+1)/2^v where
v is the exact 2-adic valuation of 3x+1. A proposed inverse word of
one compressed odd step with exponent a>=1 and odd target y has its
candidate x=(2^a y-1)/3. Verify it is a positive odd integer and
3x+1=2^a y with y odd, so the valuation is exactly a. If the model is
restricted to units modulo 3, also verify 3 does not divide x. Iterating
requires these actual guards and the declared stopping condition.

For instance y=5 and y=23 are both odd units congruent to 5 mod9.
With a=3 the actual sources are x=13 and x=61, both odd units;
3*13+1=40=8*5 and 3*61+1=184=8*23.
For candidate reciprocal mass U(t)=1/t, the exact inverse ratios are

    U(x)/U(y) = 3y/(2^a y-1)
              = 5/13 for (x,y)=(13,5)
              = 23/61 for (x,y)=(61,23).

Both are larger than 3/8 and are unequal despite the same exponent
and same target residue mod9. Freezing a row with ratio 3/2^a by
discarding the -1 would certify a different comparison. A uniform
upper envelope could be proved on a specified target range Y<=y via
3y/(2^a y-1) <= 3Y/(2^a Y-1) for Y>0 with 2^a Y>1;
this follows by multiplying positive denominators, reducing to
y>=Y. Such an envelope retains a proved row direction and its
domain, not an exact ratio identity. Even with correct ratios a
branch-sum bound still needs its own global proof and original return.

There is a separate legality issue: y=5 and y=11 are congruent mod3.
For a=1, their actual odd sources are 3 and 7. Only the latter is a
unit; a model retaining just the mod3 target class cannot decide this
predecessor guard. A reliable finite quotient needs enough information
to distinguish allowed transitions, or a proved over-approximation
used in the correct inequality direction. If one freezes a bounded
alphabet of exponents, every omitted larger exponent is a boundary
obligation for a full inverse-row sum.

### Repeated residue does not certify an invariant for termination

For the shortcut map f(n)=n/2 on even n, (3n+1)/2 on odd n,
the odd residue mod2 alone can lead to either parity:
f(1)=2 (even), f(3)=5 (odd). An abstract union of possible successor
classes contains odd->odd. A constant-per-class strict-ranking
potential cannot decrease on that abstract self-loop. This refutes
that template for universally certified descent, not the Collatz
conjecture. Conversely, an abstract self-loop is not a certified
positive integer cycle.

A truncated exploration which drops transitions before proving their
coverage may find a false descent. For example it can retain only
the observed step 1->2 and omit 3->5 despite the shared odd source
class. The transition row must be frozen on its actual domain before
the coefficient search, and any omitted row needs a genuine exclusion
or boundary proof.

## 3. Exact row orientation, conservation, and implication audit

Suppose a finite counted tree has actual child rows with nonnegative
weights a(x,y). An independently verified inequality
Σ_y a(x,y)V(y) <= V(x) gives a nonincreasing weighted frontier mass
when expanding leaves, provided all retained children and weights
really belong to that tree and expansion boundaries are included.
It need not bound its number of levels or rule out a single infinite
branch. For example a chain of distinct states n->n+1 with a=1/2
and V=1 satisfies the inequality and even has summable weighted
level masses 2^(-n), while the infinite branch plainly exists.

To use a branch potential to establish descent or existence of a
witness, name the additional conclusion that bridges this gap;
a mass comparison, conservation law and statewise terminating rank
are not interchangeable. This distinguishes synthesis from the
later transfer-operator analysis.

If an invariant search reduces the desired comparison to finite
rational linear rows, use the existing
[exact dual certificate guide](../../lts-certificate-design/SKILL.md#optional-exact-linear-inequality-certificates).
Freeze the ordered premises first. An exact nonnegative combination
of correct inequalities proves only the stated weighted conclusion;
it is not evidence that the original state configuration is feasible
or that omitted cases are covered. For a quotient or selected path
return use [witness preservation](../../lts-witness-preservation/SKILL.md).
