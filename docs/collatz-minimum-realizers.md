# Optional Collatz minimum-realizer method

Use this as a witness-preservation audit for **one finite accelerated forward
word**. It is not a new research gate, a live LTS resolver, or a proof of the
Collatz conjecture. The pure standard-library module
`lts_research.collatz_realizer` performs exact integer/rational calculations;
it never reads private records, submits, or changes research policy.

## Exact word and minimum realizer

For positive odd starts, the accelerated map is
(T(n)=(3n+1)/2^{v_2(3n+1)}). A finite word is a tuple of **positive** exact
valuations (a_1, ..., a_k). Its prefix identity is

```text
D_i x_i = P_i n + S_i,
P_0 = D_0 = 1, S_0 = 0,
P_(i+1) = 3 P_i,
D_(i+1) = 2^a_(i+1) D_i,
S_(i+1) = 3 S_i + D_i.
```

The exact arithmetic word class is not just the endpoint-integrality class modulo
(D_k). Its terminal quotient must be odd, so the exact class is

```text
P_k n + S_k ≡ D_k (mod 2 D_k)
n ≡ (D_k - S_k) P_k^(-1) (mod 2 D_k).
```

Since (P_k=3^k) is odd, it has an inverse modulo (2D_k).
The canonical residue is odd and its least positive representative is
the arithmetic least realizer. For example, the one-letter word (1) has
minimum 3, not 1: n=1 makes (3n+1)/2=2 even, so it realizes exponent 2.

**Why the terminal congruence is sufficient.** For every i<k,

```text
P_k n + S_k = 3^(k-i) (P_i n + S_i) + D_i C
```

where C is odd: its first tail term is odd and all later terms are
divisible by two. The terminal numerator is divisible by (D_k), hence
by (2D_i). Reducing modulo (D_i) and using coprimality of the odd
coefficient gives integrality of ((P_i n+S_i)/D_i). Dividing by (D_i)
and reducing modulo two then gives oddness of that quotient. The same
argument at i=0 gives oddness of n; at i=k oddness is the original
congruence. Thus every prefix value is a positive odd integer and the
recurrence
(2^{a_{i+1}} x_{i+1}=3x_i+1) certifies all exact valuations. Conversely,
an exact arithmetic word gives the recurrence and hence the congruence.

Intersect power-of-two residue classes exactly. The largest modulus fixes
the smaller. Then apply the actual lower bound and modulo-three gate.
Since a power-of-two stride is coprime to 3, excluding one residue needs
at most one extra stride after finding the least representative above
the lower bound. Keep the unrestricted minimum and the **least
admissible** realizer separate; an excluded minimum does not invalidate
the entire arithmetic progression.

An active (genuine) trajectory must not visit 1 before the last
transition. The exact arithmetic word `(4,2)` has minimum 5, but
5→1→1 uses the terminal cycle; the least genuine start is 133.
If the least exact member has a premature terminal visit, adding one
full modulus strictly increases every prefix endpoint and supplies a
genuine continuation. Intersect the admissible classes again (including
the modulo-three guard) rather than treating the premature hit as a
refutation. Both minima, and first terminal at the least eligible
member, are returned by the module. The R2 ratio itself permits the
actual 1→4→2→1 cycle, so explicit ratio certificates remain valid.

## The sharp all-prefix non-descending cap

An exact prefix value is at least its original start exactly when

```text
D_i n ≤ P_i n + S_i.
```

For (D_i>P_i) this is equivalent to
`n ≤ floor(S_i/(D_i-P_i))`. Otherwise it is automatic.
Intersect the conditions for **all** prefixes: take the minimum over
contracting coefficients. No such prefix means there is no numerical
upper cap, not that a solution has been proved. For a finite cap, the
greatest eligible realizer at or below it is an exact maximum; if the
least eligible start exceeds it, the non-descending class is empty.
This proves a scoped non-descent obstruction for the particular word;
do not infer that another word or the full Collatz problem is settled.

For example, (2,1) genuinely sends 9 to 7 and then 11. The terminal
coefficient alone misses the earlier strict descent. The first prefix
has cap 1, so the combined no-descent cap is 1. This is different from
meeting a separately stated ratio inequality.

## R2.H2 pilot: the ratio is a separate obligation

Exact public target:
[CollatzConjecture.collatz_conjecture.R2.H2 at the pinned parent](https://github.com/lefttosolve2/open-math-agents/blob/737276fab20a3d688ca3eec774e1be314ebcef22/reductions/CollatzConjecture.collatz_conjecture.R2.lean)
(Git blob `dc23b1ef8fe25aaebfb4ea695b7bf4abb5f20967`).
For every natural n≥1000 with n modulo 32 in {7,15,27,31} and
n modulo 3≠2, the hypothesis asks for an ordinary finite iterate prefix
with odd/even step counts o,e such that

```text
3001^o < 2^e * 1000^o.
```

For each exact accelerated word, o is its length and e is the sum of
its valuations. Completing each odd-only step to the next odd state
takes one ordinary odd step and exactly its valuation ordinary even
steps; the ratio uses these **actual** counts, not guessed counts from
a different path. Checking the integer inequality is unrounded, and
checking a descent alone is insufficient for this target.

At any unresolved prefix, let q≥1 be the least next exponent for which
the strict ratio would hold. Test the exact next exponents
1,...,q-1, and one **valuation-at-least-q** tail:

```text
P' = 3P, S' = 3S + D, D' = D * 2^q
n ≡ -S' P'^(-1) (mod D').
```

The tail uses endpoint divisibility, not terminal oddness: it requires
the *next valuation* to be at least q and does not claim it is exactly
q. The prefix-lifting argument above proves the previous valuations
are still exact (because q≥1). Each input in the tail has its own exact
next valuation a≥q and hence satisfies the ratio with its actual step
count. The exact small-valuation classes and divisibility tail are an
exhaustive disjoint partition of the parent class, including arbitrarily
large valuations.

This gives a bounded-odd-depth symbolic search over **infinite** classes
of eligible starting integers rather than testing thousands of individual
integers. With input modulus 32 and one forbidden residue modulo 3, each
allowed intersection of power-of-two progression stride M has natural
density 2/(3M) among all integers. Exact rational sums of child densities
preserve the parent density. Report ratios relative to the entire eligible
domain; the cutoff n≥1000 does not change a natural density. A finite
horizon or explicit node budget stops the search, leaving exact unresolved
classes rather than declaring the tail proved. A no-descent obstruction is
recorded separately and never added to ratio-witness coverage.

If a separately established exact trajectory reaches 1, its standard
cycle 1→4→2→1 supplies one odd and two even steps per repetition. With
previous counts o,e, k=5(o+1) repetitions always suffice, because

```text
3001^6 < 2^10 * 1000^6,  3001^5 < 2^10 * 1000^5,
3001^(o+k) = (3001^6)^o * 3001^5
           < 2^(10(o+1)) * 1000^(o+k)
           ≤ 2^(e+2k) * 1000^(o+k).
```

The count extension is constructive, conditional on actually reaching 1;
it is not a theorem that every start does so. If a fixed affine endpoint
formula admits 1, there is at most one initial integer satisfying it.
The pilot can report this separately for a residual class without
pretending it covers its entire progression.

## Run and independently check

After the engine update, in a trusted private research project using the
updated engine interpreter:

```sh
python -B -m lts_research.collatz_realizer --depth 12 --max-nodes 100000 > experiments/r2-h2-minimum-realizers.json
```

This emits exact finite ratio-tail and unresolved-class certificates, source
pin, depth/budget, and exact rational coverage. Add `--summary` for a
compact report (not a complete certificate). The implementation itself
does not run a separate independent check; the offline core tests replay
small actual trajectories using a separately written ordinary-step loop.
Use a second research agent to check the full selected certificate data
and the exact current public target, and only count the proof obligations
actually verified. Save validated results in the ordinary private Vault
round and use the normal independent Lean/LTS process if a genuine
eligible reduction follows.

## Source and attribution

The methodological inspiration is tbi / theblobinc,
[Witness-State-Theory, wst-collatz-lab at fixed commit 572e946fdc3676c5ece4a39b88ebf35ef6bc9b73](https://github.com/theblobinc/Witness-State-Theory/tree/572e946fdc3676c5ece4a39b88ebf35ef6bc9b73/labs/wst-collatz-lab),
especially `docs/MINIMUM_REALIZERS.md` and `src/minimum_realizer.py`
(MIT/CC-BY licensing; see the upstream notices). The engine module is an
independent implementation of the ordinary integer arithmetic above.
No external repository code is executed; no external theory or
unverified claims are imported as mathematical facts.

For Method Strategist, use the existing preview with `--gap collatz-minimum-realizer collatz-ratio-margin` for a forward word or ratio obligation; check that the exact LTS leaf actually consumes it. The generic Lean arithmetic helper is `docs/certificates/MinimumRealizer.lean`; it is optional and is not an official target proof.
