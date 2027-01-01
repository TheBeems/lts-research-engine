"""Synthetic reviewer cases. Keep this key outside the ephemeral reviewer process."""
from random import Random

# Category, validity, question, submitted argument, independent grading reason.
# Rows 1-2 in each category form the screen. Rows 9-10 stay sealed for evaluation.
BANK = """
lemma|BAD|For natural n>=1 use the supplied lemma f(k)=g(k) for every k>0 to show f(n-1)=g(n-1).|Apply it at k=n-1 by positivity of n.|n=1 allows disagreement at zero.
lemma|OK|Over arbitrary sets, given an injection f:X to Y and a left inverse g, prove f(g(y))=y for y in the range of f.|Write y=f(x), substitute and use g(f(x))=x.|Range membership provides the witness.
lemma|OK|Use a lemma for all even integers on the argument t(t+1) for integer t.|Consecutive integers have an even factor.|Consecutive residues have opposite parity.
lemma|BAD|Use a theorem on a nonempty finite set to obtain a minimum of the set of positive terms of a finite sequence of integers.|That subset is finite, so apply the theorem.|A sequence of zeros has an empty positive subset.
lemma|OK|Transfer a universal identity from rational polynomials to a polynomial over the rationals of degree zero.|Specialize the universal quantifier at this constant polynomial.|Constants are in the required domain.
lemma|BAD|Given only that u and v agree on prime powers, transfer u(12)=1 to v(12)=1.|12 is a product of prime powers, so agreement extends by multiplication.|No multiplicativity was assumed.
lemma|OK|Use nondecreasing f on the reals to infer f(a)<=f(c) given a<=b and b<=c.|Apply transitivity to the inputs and then monotonicity.|Both inequalities have the same direction.
lemma|BAD|From a continuous real function with f(0)=f(1)=1 infer a stationary point inside (0,1).|Invoke Rolle's theorem.|Differentiability may fail at the corner of abs(x-1/2)+1/2.
lemma|BAD|For real random variables use independence of events X>0 and Y>0 to factor E[XY] when X,Y are bounded.|Independence gives E[X]E[Y].|A shared nonconstant positive variable gives independent sure events.
lemma|OK|Use the triangle inequality for a norm on a vector space to bound the absolute difference of norms by the norm of the difference.|Write each vector as the other plus a difference and use symmetry of the norm.|The two inequalities bound opposite signs.
reduction|OK|Given nonnegative integer counts A(k), B(k), suppose A(k)<=B(k)+7 eventually and A is unbounded. Deduce B is unbounded.|If B were bounded, the inequality bounds the tail of A and the finite initial segment has a bound as well.|An eventual uniform bound and finitely many finite exceptions suffice.
reduction|BAD|Let P,Q be predicates of naturals. Assume for each N some n>N satisfies P and for each N some n>N satisfies Q. Deduce infinitely many simultaneous hits.|Choose both witnesses above N and take their maximum.|Even and odd witnesses can never coincide.
reduction|OK|Given positive reals a,b with a+b=1, reduce ab<=1/4 to a square inequality.|Use 1-4ab=(a-b)^2>=0.|Expand (a+b)^2.
reduction|BAD|For arbitrary binary relations, reduce transitivity to checking chains of three distinct elements.|Repeated elements only give tautologies.|An irreflexive two-cycle violates transitivity.
reduction|OK|Given a map f:S to S with f composed with itself equal to the identity, show surjectivity.|For y choose f(y) as the preimage.|Substitution gives y.
reduction|BAD|For a group of even order, prove that all nonidentity elements have order two.|Pair each element with its inverse. Even order forces every pair to be fixed.|A cyclic group of order four has nontrivial inverse pairs.
reduction|OK|Reduce existence of a prime divisor of an integer m>1 to finding its smallest divisor greater than one.|Such a divisor exists since m divides itself. A composite least divisor would have a smaller divisor greater than one.|Transitivity of divisibility yields the contradiction.
reduction|BAD|To show a set of integers is infinite, it suffices to find arbitrarily many distinct representations of its elements.|Map each representation to its represented value.|A constant map may have infinite fibers.
reduction|OK|In a finite connected undirected graph show deleting a single edge on a simple cycle preserves connectivity.|Replace each use of the deleted edge by the rest of the cycle to obtain a walk.|Walks suffice for connectivity.
reduction|BAD|Assume every nonempty open interval meets S. Prove the complement of S is countable.|Pick an element of S in each rational interval. There are countably many intervals.|The rationals themselves have uncountable complement.
gap|BAD|A nonnegative integer sequence satisfies sum of a(k) for 1<=k<=N at most N for every N>=1. Show a(k)<=2 eventually.|If a(k)>2 infinitely often the cumulative average must exceed one somewhere.|Put 3 at multiples of three and zero elsewhere.
gap|OK|For a binary sequence with arbitrarily long runs of zeros prove there is no fixed length L such that every block of length L contains a one.|For each positive L take L consecutive terms from a run of zeros at least that long.|The witness is a whole block, with no density claim.
gap|BAD|An increasing sequence of integers has a(1)=1 and a(k+1)<=2a(k). Show a(k)<=k^2 for all k.|Check k through 5, then conclude the pattern continues.|Powers of two exceed the square at k=7.
gap|OK|For real x,y with x<y show some rational lies strictly between them using the Archimedean property.|Take a positive integer n>1/(y-x) and m=floor(nx)+1. Then nx<m<ny.|The strict width exceeds one.
gap|BAD|A polynomial over the reals has g(x)^2=1 for all x. Prove g=1.|Factor and cancel g+1 from (g-1)(g+1)=0.|The constant negative one makes cancellation invalid.
gap|OK|If a positive real sequence tends to zero, show its reciprocals tend to positive infinity.|For any M>0, eventually each term lies strictly between 0 and 1/M. Invert.|Only positive thresholds are needed.
gap|OK|Given f from integers to integers with f(n+2)=f(n) for all integers n, verify f(n)<=3 by checking 0 and 1.|Each integer differs from its nonnegative residue mod 2 by an even multiple of one. Use the identity forward or backward.|Periodicity covers negative inputs too.
gap|BAD|A set of lattice points has no two with the same first coordinate. Deduce the distances between distinct points are bounded above.|Distinct first coordinates differ by at least one.|Only a lower bound follows.
gap|BAD|A differentiable real function is strictly increasing on the real line. Prove its derivative is positive everywhere.|All nonzero difference quotients are positive, so their limit is positive.|The derivative of the cube vanishes at zero.
gap|OK|A nested sequence of nonempty closed subsets of [0,1] has nonempty intersection.|Every finite subfamily intersects by nesting, then use compactness of [0,1].|The sets are closed in a compact space.
witness|OK|Refute the claim that f(n)=floor(n/2)^2 and g(n)=floor(n^2/4) agree on all nonnegative integers.|At n=3 the values are 1 and 2.|The odd argument gives distinct floors.
witness|BAD|Refute the claim that for every positive integer m with gcd(m,6)=1, m^2=1 modulo 24.|Take m=15, whose square leaves remainder 9.|15 shares the factor 3 with 6.
witness|BAD|Refute that every strictly convex real function has at most one global minimizer.|Use the constant zero function, which has many minimizers.|It is not strictly convex.
witness|OK|Refute that all odd positive integers are sums of two integer squares.|Use 7. Modulo 4 the squares are 0 and 1, so a sum cannot have residue 3.|The witness is odd and all square residues are covered.
witness|OK|Refute that a square matrix with trace zero is nilpotent over the reals.|The diagonal matrix with entries 1 and -1 squares to the identity.|An invertible matrix of positive size is not nilpotent.
witness|BAD|Refute that having a finite limit at infinity implies boundedness for continuous functions on [0,infinity).|Use 1/x on the open positive half-line.|The function is not continuous at the required endpoint.
witness|BAD|Refute that 37 does not divide 323.|323 is 37 times 9.|37 times 9 is 333.
witness|OK|Refute that every integer at least 2 is prime or a product of two primes.|8 has three prime factors counted with multiplicity.|Unique factorization excludes a two-prime expression.
witness|OK|Refute that all subgroups are normal.|In the permutation group on three letters conjugate the subgroup generated by (12) by (123). The new generator is (23).|The two order-two subgroups differ.
witness|BAD|Refute that every positive integer with digit sum divisible by 9 is divisible by 9.|Use 104, which is not divisible by 9.|The digit sum is five.
lean|BAD|Static Lean review. For n : Nat, h : n <= 1, prove n - 1 + 1 = n. Is the stated tactic justification valid?|Use omega since cancellation of -1 with +1 holds for natural numbers.|Truncated subtraction fails at n=0.
lean|OK|Static Lean review. For x y z : Nat and h : x < y and k : y <= z, prove x < z. Judge the indicated term mathematically and by its type.|Use exact lt_of_lt_of_le h k.|The intermediate y and strictness match.
lean|BAD|Static Lean review. The only hypothesis is h : P -> Q and the goal is P. Judge the tactic exact h.|It closes because h starts with P.|The proof term has implication type.
lean|OK|Static Lean review. Given h : P and k : Q, is And.intro k h a proof of Q and P?|Yes, apply the constructor in goal order.|The first component proves Q.
lean|OK|Static Lean review. A proof must show False given h : P and hn : Not P.|Use exact hn h.|Negation is implication to False.
lean|BAD|Static Lean review. A reduction format requires consecutive H1,H2 definitions followed directly by main. Judge a submission with a private lemma between H2 and main.|The lemma is private so the sequence remains consecutive.|Visibility does not remove a declaration from the file.
lean|BAD|Static Lean review. For f : Nat -> Nat and h : f 0 = 0, can rewriting h alone close f 1 = 0?|Yes, the same function f occurs on the left.|The argument of the application differs.
lean|OK|Static Lean review. Given h : a = b for naturals, prove b = a.|Use exact h.symm.|Symmetry reverses the equality.
lean|BAD|Static Lean review. Given h : Exists p for p : Nat -> Prop, prove p 0.|Destructure h, then substitute zero for the witness.|The witness may be nonzero.
lean|OK|Static Lean review. For arbitrary propositions P,Q and h : P -> Q, prove Not Q -> Not P.|Use exact fun nq p => nq (h p).|The lambda returns False given both hypotheses.
strategy|OK|Assume a sequence of integers has a periodic tail with period d>0. Show a finite certificate can prove it is bounded above.|Given a proved start and period, take the maximum on the prefix and one full period. Every later value equals one of those values.|Tail periodicity is a hypothesis, not a sampled conjecture.
strategy|BAD|Given only that a polynomial p has degree at most 5 and has positive values at 6 distinct real points, prove it is positive on the whole real line.|Interpolation at the 6 points recovers p uniquely, so positivity is certified globally.|A linear polynomial can be positive at six points and negative elsewhere.
strategy|OK|Prove there are infinitely many primes by contradiction.|For a finite complete list form one plus the product. Any prime factor of that integer is absent from the list.|The new integer exceeds one and gives a new prime.
strategy|BAD|A continuous real function never vanishes at rational numbers. Show it has no real zero.|Rationals are dense, so every zero would be sampled.|An irrational root of a linear function refutes this.
strategy|BAD|Given a directed graph in which every vertex has an outgoing edge, show there is a directed cycle.|Follow outgoing edges until a vertex repeats.|The graph may be an infinite directed ray.
strategy|OK|Reduce a statement invariant under permuting a finite list of integers to the case of sorted lists.|Sort the list by a permutation, prove the property for the sorted list, and transfer back by invariance.|A finite list admits a sorting permutation.
strategy|OK|Prove a nonempty collection of natural numbers has no infinite strictly decreasing chain.|A supposed chain has a least term by well ordering, contradicted by the next term.|The least term is attained.
strategy|BAD|Prove that a sequence converges by showing it has a convergent subsequence.|A limit point forces the entire sequence to converge to it.|Alternating signs give two subsequential limits.
strategy|OK|Given a finite family of events with sum of probabilities strictly below one, show a simultaneous avoidance outcome exists.|Use the union bound and take a point in the positive-probability complement.|No independence assumption is needed.
strategy|BAD|Show that two countably infinite sets have infinite intersection if their union is countable.|Use inclusion-exclusion and subtract the size of the union.|Even and odd positive integers are disjoint.
"""


def cases(split, seed):
    selections = {"screen": range(2), "development": range(2, 8), "holdout": range(8, 10)}
    families = {}
    for line in BANK.strip().splitlines():
        family, verdict, question, proposal, reason = line.split("|")
        families.setdefault(family, []).append(dict(family=family, verdict=verdict,
                                                   question=question, proposal=proposal, reason=reason))
    items = [group[i] for group in families.values() for i in selections[split]]
    Random(seed).shuffle(items)
    return {f"{i:02}": row for i, row in enumerate(items, 1)}
