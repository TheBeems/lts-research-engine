# Exact transfer comparisons, failure fixtures and a Collatz proposal

These examples use row-source orientation: a matrix acts on a column
function at the destination. All arithmetic is exact. The general
upper/lower comparison is elementary positivity and induction; a
numerical eigensolver is not required.

## 1. Exact rational comparison and a genuine termination bridge

For three nonterminal states a,b,c, take the actual directed graph
a→b, a→c, b→c, with c→exit and no nonterminal continuation from c.
Count parallel edges separately if a model has them; this one does not.
Use unit weights for all legal edges between nonterminal states and
stop at exit.

    A = [0 1 1
         0 0 1
         0 0 0],       h = (6,2,1)^T,       q = 1/2.

Direct row computation gives Ah=(3,1,0)^T ≤ (3,1,1/2)^T=qh.
The smallest h-entry is 1, and A^k 1 therefore counts the actual
length-k words that stay in the nonterminal graph and is bounded,
entrywise, by (6,2,1)^T/2^k.

At k=3 the largest bound is 6/8<1. Since these are unweighted integer
counts, no such length-three word exists. Every legal continuing
trajectory in this specified finite graph exits within three transitions.
The exit edge was omitted from the nonterminal kernel because that
is exactly the stopping predicate; there are no other dead ends.
The return to termination uses that exact graph and the integer-count
bridge, not the eigenvalues alone. A direct acyclicity proof is also
available here and can be cheaper.

For weighted paths only, the same certificate proves just weighted
decay unless a separate lower bound on surviving weights is supplied.
More generally Ah≤qh and every surviving length-k path from i of
weight at least c ε^k (c>0, ε>q) give
c ε^k≤(h_i/min h)q^k, which fails beyond a finite exact cutoff.
Prove the cutoff and uniformity separately; do not assume weights
are integers. The finite spectral radius bound follows also from the
weighted sup norm max_i |f_i|/h_i, and is not needed for this argument.

## 2. Required negative fixture: two cheap self-loop labels

There is one actual state s and two distinct allowed self-loop labels
L and R, each with weight 1/4. The row matrix is A=[1/2].
The strictly positive rational h=(1), q=1/2 is an exact certificate:
A^k 1=(1/2)^k. There are 2^k actual labelled length-k words, each of
weight 4^(-k). Infinite continuations such as L,L,L,... are legal.

Thus summable weighted mass, and spectral radius strictly below one,
do not exclude infinite paths. The missing bridge is a lower bound on
the weight of any surviving word that beats the upper decay bound;
here it fails. If the weights instead describe exact probabilistic
survival with the missing probability going to absorption, almost-sure
absorption is a different valid conclusion, still not deterministic
termination. Do not conflate the two interpretations.

## 3. Required negative fixture: a quotient creates a loop

The concrete graph is a→b→exit, with no other transitions. Merge the
two active states a,b into one class q. The quotient with an edge for
each witnessed class transition has q→q and q→exit. Its loop q→q is
witnessed by a→b, but once at b no concrete second loop exists.
The infinite quotient word q,q,q,... cannot lift.

Both source states have the same summary yet different internal
transition rows. The exact quotient is invalid. An explicit
overapproximation can be used for an upper bound if it dominates
the concrete rows; do not infer an actual infinite path from it.
For a lower or existence claim, keep the distinguishing stage or
prove successive compatible lifts, not isolated edge witnesses.
The original a→b→exit graph is acyclic despite its quotient loop.

## 4. Candidate research route: genuine Collatz inverse operators

This is a method proposal, not a Collatz theorem or a solution of
any registered leaf. Fix the exact original map, stopping convention
and target before choosing a comparison. For the positive shortcut map

    T(u) = u/2 if u is even, (3u+1)/2 otherwise,

the real positive predecessors of v are 2v and, only if v≡2 mod 3,
(2v−1)/3. Both positivity and actual odd parity hold for the latter
when the guard holds; imposing other constraints (unit states, first
hit, fixed valuation, etc.) can remove edges and needs separate checks.

If studying a genuine component and a proved nonnegative real rank r
with forward drop 0 or 1, define (for chosen z∈(0,1], positive physical
weight w and real allowed inverse edges)

    (Kf)(v) =
       sum_{u:T(u)=v allowed} z^(r(u)−r(v)) w(u)/w(v) f(u).

The sums and rank differences refer to the actual guarded integers.
For the full unrestricted inverse map, induction gives

    (K^k 1)(v) =
       sum_{u:T^k(u)=v} z^(r(u)−r(v)) w(u)/w(v).

For a restricted tree use only the exact permitted words and prove
their endpoint multiplicities; different true paths can share a
coarser first-entry label. With a fixed exact shortcut clock and
fixed target, the forward trajectory from u is unique. For distinct
clocks the fibers are disjoint only when the target cannot be visited
twice; a nonperiodicity hypothesis suffices and must be retained.

A proved global corrected-weight resource
sum_u z^r(u) w(u)<∞ in that same actual component would then imply
sum_{k≥0} (K^k1)(v)<∞ at a fixed nonperiodic target v, because each
integer source occurs at most once across the true clocks. This is
conditional on the actual resource theorem and all its assumptions.
If a strictly positive upper-bounded function h on the actual states
satisfied Kh≥λh with λ≥1, the lower comparison would force all-clock
mass divergence and contradict that resource. Constructing such a
genuine lower inequality (or a different actual divergent
subsequence) is a research obligation, not presumed achieved.

Alternatively, an upper comparison may give a bound on those same
fibers without settling whether an infinite forward or inverse path
exists. With no zero-time contribution counted twice, compare only the
same actual rank weight, physical exponent, target and clock on both
sides. A lower bound on unweighted ancestors, an absorbing stochastic
model, or a finite-residue matrix with a larger eigenvalue does not
automatically yield the required conflicting physical mass.

For residue-based compression, freeze which actual integer transitions
each row represents; an odd inverse changes residues through division
by three, so a coarse modulus may be insufficient to determine
successors or rank-preserving direction. For upper rows an explicit
robust domination can cover all true possibilities; a lower row
must be proved on the actual required states and not assumed from
independent residue choices. Check inconsistent repeated quotient
paths using the [witness audit](../../lts-witness-preservation/SKILL.md).
For an active forward valuation word, apply the actual stopping
and ratio guards in the [minimum-realizer guide](../../lts-witness-preservation/references/collatz.md).
Treat a failed comparison as an obstruction to that method, not a
counterexample to the original conjecture.
