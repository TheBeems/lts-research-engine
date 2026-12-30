# Compact, exact certificates for a named proof obligation

Use this optional route when a finite exact check or small symbolic witness
actually supplies the next missing implication. It is not a way to make
sampling prove an unbounded theorem. The lead can nominate
`compact-certificate`, `packed-recurrence`, `exact-obstruction-certificate`
or `checked-assembler` in the existing local method preview, for example
`lts-research strategy preview TARGET --gap compact-certificate`. A fit is
advice, not permission or a proof verdict.

## Freeze the mathematical bridge

1. Start from the exact target, source revision, definitions, quantifiers,
   field and named consumer. Derive the finite residual domain with endpoints
   and exceptional cases, or prove that every admissible original witness
   maps to the stated finite-dimensional system. Record the implication in
   the correct direction. If the desired theorem is unbounded, prove a
   uniform cutoff, coverage, induction, tail bound or transport theorem;
   otherwise leave that bridge open and report only the bounded result.
2. Have an independent checker reconstruct the domain, recurrence or system
   from the target, not from generated rows. Freeze its order, dimensions,
   source/plan digest and intended conclusion. Choose the smallest exact
   representation: integers, reduced rationals, compact row/checkpoint data
   or symbolic cancellation. Avoid unnecessary GPU, solver or model work.
3. Generate candidates separately from replay. Search, floating-point
   optimization and heuristics may suggest data, not supply premises.
   Keep the generator private and deterministic where possible. The checker
   reads only the data and independently frozen specification; no execution of
   a proposed generator, opaque assertion, or imported trust in its output.
4. Make the **Lean assembler** a generic theorem using a proved exact row
   validity predicate and its connection to the original objects. For packed
   encodings prove bounds excluding overflow/carry between lanes, decoding
   injectivity where needed and equality to the scalar semantics. Prove
   continuity of neighboring chunks, initial state, complete coverage and
   the final implication. Check each concrete row with kernel replay
   (for example `decide +kernel` when the pinned toolchain supports it);
   never replace this with unchecked external computation or `native_decide`.
   A bounded independent replay is useful evidence, not the assembled theorem.
5. Review a representative row and deliberate negative controls first:
   corrupted data, wrong endpoint, missing/duplicated row, broken stitch,
   wrong dimension or sign. Compare naive versus compact source bytes and
   actual permitted replay costs; stop if the compact form is not useful.
   Preserve exact reviewed artifacts and separate diagnostic/local/official
   results. Reuse [certificate design](../../lts-certificate-design/SKILL.md)
   and the existing [Lean procedure](../SKILL.md); no additional mandatory
   delivery check, network fetch, proof file or CI invocation is required.

## Example: stitched recurrence

For the synthetic recurrence x(0)=1 and x(n+1)=(2*x(n)+1) mod 7, a generator
may propose rows (start index, steps, start state, end state):
`(0,2,1,0), (2,2,0,3), (4,2,3,1)`. A reviewer independently freezes
the range of transitions [0,6), initial state and recurrence. Starting at
index 0 and state 1, for each row verify its exact next index, positive
length, input state and scalar recurrence; then advance to its independently
replayed endpoint and require final index 6. All rows replay in integer
arithmetic. Replace the second endpoint with 4, omit the middle row or swap
rows: each must fail. A checker comparing only a final endpoint could miss
these defects. Here is a small independent literal replay for the frozen
toy specification (not a new engine service or live proof):

```python
def replay(rows):
    if not isinstance(rows, (tuple, list)) or len(rows) > 6:
        return False
    k, x = 0, 1
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 4:
            return False
        if any(type(v) is not int for v in row):
            return False
        j, steps, start, end = row
        if (j, start) != (k, x) or not 0 < steps <= 6 - k:
            return False
        for _ in range(steps):
            x = (2 * x + 1) % 7
        if x != end:
            return False
        k += steps
    return (k, x) == (6, 1)
```

The Lean assembler must prove that this ordered contiguous trace agrees with the
original recurrence for every required index through 6 (induction on rows
and transitions); it can recover any interior state on demand. The final
state is 1. The certificate alone says nothing about another recurrence,
other starting states or a universal statement. For an infinite extension
even this toy needs a separate periodicity implication from equality of
states and time-independent deterministic transitions.

### Public reference, not an imported lemma

See [OEIS A208884 packed orbit certificate, pinned source](https://github.com/lefttosolve2/open-math-agents/blob/9e02a02799d5de834929631a05bf7c7f55e70c33/proofs/oeis-a208884.R1.H2.R2.H3.R1.H2.R1.H1.lean)
(credit in the file: @yxchen-leo). Its `trim_enc` and `stride_spec` justify
32-bit packing against scalar operations; `checked_link` and `checked_row`
connect seeds to the actual recurrence. `Matches` verifies neighboring
chunks; `sample_eq` reconstructs intermediate values. The concrete
`near_*`/`far_*` validations use `decide +kernel`, with `value_eq` linking
the checked ranges back to the recurrence. The exact scope is odd values up
to 1445 witnessed at odd indices at most 150788015, not minimality or an
infinite coverage theorem. Study the proof architecture, do not import,
copy the packed payload or inherit its constants. The reference is
revision-pinned guidance, not a verdict for new work.

For Collatz, apply the same approach to an actual finite residue/transition
obligation only after proving that the compressed state retains the relevant
valuation, admissibility and transition semantics (including exceptions).
For arbitrary orbit length, finite checked chunks need an independently
proved uniform return/descent or coverage argument. A longer finite trace
cannot replace that bridge.

## Example: rational obstruction and finite structural witnesses

Suppose a genuine witness necessarily yields a rational scalar x with
x ≤ 1 and -x ≤ -3/2. The reviewer fixes the two ordered inequalities;
a proposed multiplier vector (1/2,1/2) cancels the left-hand side and
gives a strictly negative bound -1/4. The local
`verification freeze/check` family `farkas` accepts exact integers and
reduced [numerator, positive denominator] pairs. Here the matrix is
`[[1],[-1]]`, bounds `[1,[-3,2]]`, kind `infeasible`, and proposed
multipliers `[[1,2],[1,2]]`. Replacing the second bound by -1 makes cancellation
yield zero; this no longer proves infeasibility. Negative or missing
weights must not pass. Use the existing `lean-patterns FarkasSoundness`
and `FiniteCoverage` for soundness/coverage sketches, not ready-made
verified declarations. Prove the actual implication from the target to the
frozen rows and the algebraic soundness in the required Lean file.

For Faber, for example, a finite coset or incidence chart may admit a compact
list of row corrections, an exact modular inconsistency or a rational
linear obstruction. Freeze the actual chart equations with domain,
multiplicities and pinned endpoints. A contradictory exact row combination
rules out that system; to exclude a graph family prove every member induces
such a system, and for a constructive lift prove the proposed rows provide
the original legal witness (including the original pins). A failed
parameterization or uncovered chart is not a family exclusion.

Keep checker result, quantifier coverage, first unproved bridge, permitted
Lean receipt and official verdict distinct. Use the existing private
round notes and artifact/hash fields; never turn an optional example into
a public submission or disclose private evidence to public tools.
