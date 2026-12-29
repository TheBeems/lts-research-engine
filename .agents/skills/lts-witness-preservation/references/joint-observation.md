# Joint and temporal observations: a minimal sufficient witness

The goal is to preserve a **named consumer**, not reconstruct every state.

Let O_i:X→Y_i be observations on the same admissible state set X, and
O=(O_1,…,O_k). The fiber of O at O(x) is the intersection of the individual
fibers at O_i(x). This can distinguish a conflicting pair even if neither
observation alone suffices for the whole consumer. A property P is
determined by O precisely if any x,y in X with equal O have equal P
(or equivalently if P factors through the image of O). For a witness
consumer the required return or simulation implication may be weaker or
different: specify it before claiming sufficiency.

- Start with a failing admissible collision x,y. Add one observation only
  if it is well-defined on the actual domain and separates a needed
  distinction. Test every retained fiber for sufficiency, not only that
  one collision. To justify inclusion-minimality of a sufficient list,
  find a conflicting pair after dropping each member. This is not
  necessarily minimum size among all possible observations.
- For temporal observations O_i(F_w(x)), use actual words w of legal
  transformations. Equality must also preserve whether w is enabled
  where relevant; distinguish undefined from an ordinary value.
  A finite horizon only certifies that horizon unless induction or a
  simulation establishes transition closure for the required consumer.
- If X is a finite-dimensional vector space of dimension n over one
  field and O is genuinely linear, assemble all rows into the same
  matrix M. Every nonempty fiber is a translate of ker M, with dimension
  n−rank(M); the full linear map is injective iff rank(M)=n.
  For an affine map with fixed offset, this applies to its linear part,
  on the whole affine space (or a stated affine subspace using its
  direction space), not to arbitrary restricted admissible sets.
  Over nonlinear, discrete, group, mixed-field or variable-guard domains,
  use actual fibers and prove the required implication. A Jacobian rank
  does not establish global injectivity: x↦x² on nonzero real numbers
  has nonzero derivative but identifies x and −x.

## Faber: observations of actual permutations

For permutations of {0,1,2}, the identity and swap of 1,2 both have
value 0 at input 0. If the consumer checks a pin 1→1, that summary
loses the distinction. Add the image of 1. The two images together
determine the third by bijectivity, and separately determine the two
pins. Removing either coordinate allows a collision with different
corresponding pins on the full permutation space. If only the pin
0→0 matters, the first coordinate alone suffices, even though multiple
permutations share its fiber. On a genuine Faber generated subgroup the
admissible row space and actual pins must be used; two images do not
determine a permutation of an arbitrary larger set. Matching orbit
sizes, signs or sampled automorphism invariants alone do not certify
the full generated group or simultaneous sharp row separation.

## Collatz: temporal refinement can be strictly stronger

On positive odd n≡3 (mod 4), v2(3n+1)=1, so T(n)=(3n+1)/2.
Both 3 and 7 are 3 modulo 4, yet T(3)=5≡1 (mod 4) and
T(7)=11≡3 (mod 4). Equal current observations do not imply equal
next residue or next valuation. For this domain, write n=3+4k:
T(n)=5+6k, hence T(n) mod 4 is 1 for even k, 3 for odd k.
The joint observation (n mod 4,T(n) mod 4) separates precisely the
two n mod 8 classes on this domain; the next-residue observation alone
suffices here since the first coordinate is constant. The coordinate
may matter on a larger domain where guards differ. This is an exact
finite-horizon result, not a proof of all future residues,
termination, ratio margins or full state reconstruction.

## Pinned source and transfer scope

The public DUO-projection lab
[README](https://github.com/theblobinc/Witness-State-Theory/blob/639438f00aec93011e5311eb02a4694d68aa2d17/labs/wst-duo-projection-lab/README.md)
(blob `9b44e86e2e23099a2c2af2edd18459e6d6df76b4`) and
[STATE](https://github.com/theblobinc/Witness-State-Theory/blob/639438f00aec93011e5311eb02a4694d68aa2d17/labs/wst-duo-projection-lab/STATE.md)
(blob `8504e3e15dc165cdc0c68cc9d79cf790e50e685b`) are reference-only
external observations and experiments. Their linear-stack rank and
refined fibers motivate the checks above. Matching sampled automorphism
invariants is not equality of algebras. Re-establish hypotheses on the
actual target, use the
[return and boundary procedure](return.md) for witness transport, and
never infer a universal theorem from a finite lab check.
