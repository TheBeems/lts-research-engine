# Optional Collatz minimum-realizer method

Use this as a witness-preservation audit for **one finite accelerated forward
word**. It is not a new research gate, a live LTS resolver, or a proof of the
Collatz conjecture. The pure standard-library module
`lts_research.lts.collatz_realizer` performs exact integer/rational calculations;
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
5→1→1 reaches 1 too soon. Here D=64, P=9 and S=19, so n ≡ 5 mod 128.
The next positive representative is 133 and 133→25→19 is active.
This establishes minimality. A first visit to 1 at the final endpoint is fine.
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

## Source scope

See [ClosedForm.lean](https://github.com/theblobinc/Witness-State-Theory/blob/13a091b69ba54aaa2946d7d44f739b412a96578d/labs/wst-collatz-lab/lean-modular/CollatzModular/ClosedForm.lean) at the pinned
WST lab revision (Hugh Armstrong / theblobinc). The three declarations
`arith42_5_027`, `arith42_5_not_genuine027` and `genuine42_133_027`
concern these individual chains. The residue argument above excludes
intermediate starts. Treat these external references as research leads.
For a ratio target, use the actual ordinary step counts. An exact next
valuation needs an odd quotient, whereas an at-least tail needs only the
corresponding divisibility. Record uncovered classes and the depth limit.
