"""Optional exact arithmetic for finite accelerated Collatz words.

The results are mathematical certificates for their stated residue classes,
not an official Lean verdict or a proof of Collatz. No network or dispatch.
"""
from collections import deque
from dataclasses import dataclass
from fractions import Fraction


def positive_int(n):
    return type(n) is int and n > 0


@dataclass(frozen=True)
class Progression:
    residue: int
    modulus: int

    def __post_init__(self):
        if not positive_int(self.modulus) or self.modulus & (self.modulus - 1):
            raise ValueError("Expected a positive power-of-two modulus.")
        if type(self.residue) is not int or not 0 <= self.residue < self.modulus:
            raise ValueError("Expected a canonical residue.")

    def contains(self, n):
        return positive_int(n) and n % self.modulus == self.residue

    def first(self, lower):
        if not positive_int(lower):
            raise ValueError("Expected a positive lower bound.")
        return lower + (self.residue - lower) % self.modulus

    def last(self, upper):
        return upper - (upper - self.residue) % self.modulus


@dataclass(frozen=True)
class Word:
    """Exact 2-adic valuations of consecutive odd-only forward steps."""

    exponents: tuple[int, ...]

    def __post_init__(self):
        if not isinstance(self.exponents, tuple) or not all(positive_int(e) for e in self.exponents):
            raise ValueError("Accelerated exponents must be positive integers.")

    def prefixes(self):
        # D*x_i = P*n + S. S changes by 3*S+D, using the OLD D.
        p, d, s = 1, 1, 0
        for e in self.exponents:
            p, d, s = 3*p, d << e, 3*s+d
            yield p, d, s

    @property
    def affine(self):
        p, d, s = 1, 1, 0
        for p, d, s in self.prefixes():
            pass
        return p, d, s

    @property
    def progression(self):
        """Exact arithmetic word: terminal ODD quotient, not just integral."""
        p, d, s = self.affine
        modulus = 2*d
        return Progression(((d-s)*pow(p, -1, modulus)) % modulus, modulus)

    @property
    def least_realizer(self):
        return self.progression.first(1)

    def first_terminal(self, n):
        """First visit to 1 among the prescribed prefix states, or None."""
        if not self.progression.contains(n):
            raise ValueError("Input does not realize this exact odd-only word.")
        if n == 1:
            return 0
        for i, (p, d, s) in enumerate(self.prefixes(), 1):
            if p*n+s == d:
                return i
        return None

    def genuinely_realizes(self, n):
        if not self.progression.contains(n):
            return False
        hit = self.first_terminal(n)
        return hit is None or hit == len(self.exponents)

    @property
    def least_genuine_realizer(self):
        """Least exact start with no visit to 1 before the final transition."""
        n = self.least_realizer
        # All prefix values strictly increase after adding the full modulus.
        return n if self.genuinely_realizes(n) else n+self.progression.modulus

    def endpoint(self, n):
        if not self.progression.contains(n):
            raise ValueError("Input does not realize this exact odd-only word.")
        p, d, s = self.affine
        return (p*n+s)//d

    def append(self, exponent):
        return Word(self.exponents+(exponent,))

    def tail_class(self, minimum_exponent):
        """Exact previous word, NEXT valuation >= q, not exact q."""
        if not positive_int(minimum_exponent):
            raise ValueError("Expected a positive next exponent.")
        p, d, s = self.affine
        p, modulus, s = 3*p, d << minimum_exponent, 3*s+d
        return Progression((-s*pow(p, -1, modulus)) % modulus, modulus)

    @property
    def non_descending_cap(self):
        """Sharp all-prefix numerical cap, or None if no prefix bounds n."""
        caps = [s//(d-p) for p,d,s in self.prefixes() if d>p]
        return min(caps) if caps else None


@dataclass(frozen=True)
class Domain:
    """Positive odd starts in specified power-of-two classes and modulo 3."""
    modulus: int
    residues: tuple[int, ...]
    lower: int = 1
    exclude_mod3: int | None = None

    def __post_init__(self):
        if not isinstance(self.residues,tuple) or not self.residues:
            raise ValueError("Give explicit admissible odd residue classes.")
        if (not positive_int(self.lower) or
                self.exclude_mod3 is not None and (type(self.exclude_mod3) is not int or self.exclude_mod3 not in (0,1,2))):
            raise ValueError("Invalid admissibility guard.")
        for r in self.residues:
            Progression(r,self.modulus)
            if r % 2 != 1:
                raise ValueError("Only odd starting classes are admissible.")
        if len(set(self.residues)) != len(self.residues):
            raise ValueError("Duplicate starting classes.")

    def intersect(self, progression):
        # Both moduli are powers of two. The larger fixes the smaller.
        if progression.modulus >= self.modulus:
            return (progression,) if progression.residue % self.modulus in self.residues else ()
        return tuple(Progression(r,self.modulus) for r in self.residues
                     if r % progression.modulus == progression.residue)

    def least(self, progression):
        values = []
        for part in self.intersect(progression):
            n = part.first(self.lower)
            if self.exclude_mod3 is not None and n % 3 == self.exclude_mod3:
                n += part.modulus
            values.append(n)
        return min(values,default=None)

    def least_genuine(self, word):
        values = []
        for part in self.intersect(word.progression):
            n = part.first(self.lower)
            if self.exclude_mod3 is not None and n % 3 == self.exclude_mod3:
                n += part.modulus
            if not word.genuinely_realizes(n):
                n += part.modulus
                if self.exclude_mod3 is not None and n % 3 == self.exclude_mod3:
                    n += part.modulus
            values.append(n)
        return min(values, default=None)

    def greatest(self, progression, upper):
        """Exact last admissible realizer <= finite upper, or no realizer."""
        if type(upper) is not int:
            raise ValueError("Expected an exact integer upper bound.")
        values = []
        for part in self.intersect(progression):
            n = part.last(upper)
            if self.exclude_mod3 is not None and n % 3 == self.exclude_mod3:
                n -= part.modulus
            if n >= self.lower:
                values.append(n)
        return max(values,default=None)

    def density(self, progression):
        """Natural density among ALL integers, unaffected by finite lower cut."""
        factor = Fraction(2,3) if self.exclude_mod3 is not None else Fraction(1)
        return factor*sum((Fraction(1,p.modulus) for p in self.intersect(progression)),Fraction(0))


def analyze(word, domain):
    progression = word.progression
    cap = word.non_descending_cap
    least = domain.least(progression)
    last = domain.greatest(progression,cap) if cap is not None else None
    state = ("empty-domain" if least is None else "unbounded" if cap is None
             else "empty-non-descending" if last is None else "bounded")
    p,d,s = word.affine
    return dict(exponents=list(word.exponents), p=p, d=d, s=s, residue=progression.residue, modulus=progression.modulus,
                leastRealizer=word.least_realizer, leastAdmissible=least,
                leastGenuineRealizer=word.least_genuine_realizer,
                leastGenuineAdmissible=domain.least_genuine(word),
                firstTerminalAtLeast=word.first_terminal(least) if least is not None else None,
                nonDescendingCap=cap, greatestNonDescending=last, nonDescendingState=state)


def ratio_good(odd_steps, even_steps):
    """Exact inequality in the specified n >= 1000 Collatz reduction."""
    if any(type(n) is not int or n < 0 for n in (odd_steps,even_steps)):
        raise ValueError("Expected nonnegative exact step counts.")
    return 3001**odd_steps < (1000**odd_steps << even_steps)


def cycle_ratio_witness(odd_steps, even_steps):
    """After an independently established hit of 1, extend by known cycles.

    Five cycles per prior odd step, plus five more, suffice: the exact
    constants 3001^6 < 2^10*1000^6 and 3001^5 < 2^10*1000^5 give the
    product bound directly. This never asserts that 1 was reached.
    """
    ratio_good(odd_steps,even_steps)  # validate exact counts
    k = 5*(odd_steps+1)
    o, e = odd_steps+k, even_steps+2*k
    if not ratio_good(o,e):
        raise ArithmeticError("Unexpected cycle ratio bound.")
    return dict(cycles=k,oddSteps=o,evenSteps=e,ordinarySteps=o+e)


def one_cycle_candidate(word, domain):
    """At most one eligible start can have endpoint 1 for a fixed word."""
    p,d,s = word.affine
    n,remainder = divmod(d-s,p)
    if (remainder or n<domain.lower or not word.progression.contains(n)
            or n%domain.modulus not in domain.residues
            or n%3==domain.exclude_mod3):
        return None
    if word.endpoint(n)!=1:
        return None
    return dict(start=n, **cycle_ratio_witness(len(word.exponents),sum(word.exponents)))


def next_ratio_exponent(word):
    """Least next valuation at which the ratio inequality becomes true."""
    o, e = len(word.exponents)+1, sum(word.exponents)
    q = 1
    while not ratio_good(o,e+q):
        q += 1
    return q


def pilot(domain, depth, max_nodes=100_000):
    """Partition all admissible starts into certified ratio tails and frontier.

    Each split uses exact next valuations 1,...,q-1 and the entire divisibility
    tail >=q. Finite depth/nodes limits exploration, not the input integers.
    The remaining classes are explicit and never silently counted as solved.
    """
    if not positive_int(depth) or not positive_int(max_nodes):
        raise ValueError("Expected positive search bounds.")
    if domain.lower < 1000:
        raise ValueError("This pilot's contraction constant assumes n >= 1000.")
    initial = Word(())
    whole = domain.density(initial.progression)
    queue, covered, residual = deque([initial]), [], []
    explored, covered_density, residual_density = 0,Fraction(0),Fraction(0)
    while queue:
        word = queue.popleft()
        weight = domain.density(word.progression)
        if not weight:
            continue
        if len(word.exponents) == depth or explored >= max_nodes:
            item = analyze(word,domain)
            cycle = one_cycle_candidate(word,domain)
            if cycle is not None:
                item["oneCycleWitness"] = cycle
            residual.append(item)
            residual_density += weight
            continue
        explored += 1
        q = next_ratio_exponent(word)
        tail = word.tail_class(q)
        tail_density = domain.density(tail)
        children = [word.append(e) for e in range(1,q)]
        # Check the exact periodic split, not a sample of initial values.
        if weight != tail_density+sum((domain.density(c.progression) for c in children),Fraction(0)):
            raise ArithmeticError("Incomplete exact valuation partition.")
        if tail_density:
            covered.append(dict(prefix=list(word.exponents), minimumExponent=q,
                                residue=tail.residue, modulus=tail.modulus,
                                leastAdmissible=domain.least(tail)))
            covered_density += tail_density
        queue.extend(children)
    if covered_density+residual_density != whole:
        raise ArithmeticError("Incomplete admissible class coverage.")
    def fraction(q):
        return dict(numerator=q.numerator,denominator=q.denominator)
    return dict(scope="Exact ratio-witness classes; bounded odd-step horizon, not a global Collatz proof.",
                lower=domain.lower, initialModulus=domain.modulus,
                initialResidues=list(domain.residues), excludedMod3=domain.exclude_mod3,
                maxOddSteps=depth, maxNodes=max_nodes, exploredNodes=explored,
                ratioClasses=len(covered), unresolvedClasses=len(residual),
                ratioDensity=fraction(covered_density/whole),
                unresolvedDensity=fraction(residual_density/whole),
                unresolvedWithOneCycleWitness=sum("oneCycleWitness" in r for r in residual),
                unresolvedWithNoNonDescendingRealizer=sum(
                    r["nonDescendingState"]=="empty-non-descending" for r in residual),
                covered=covered, unresolved=residual)

# Exact public source pin; the pilot does not contact the site.
R2_H2 = dict(target="CollatzConjecture.collatz_conjecture.R2.H2",
             upstream="737276fab20a3d688ca3eec774e1be314ebcef22",
             blob="dc23b1ef8fe25aaebfb4ea695b7bf4abb5f20967")


def main():
    import argparse
    import json
    from time import monotonic
    parser = argparse.ArgumentParser(description="Exact symbolic R2.H2 ratio-witness pilot")
    parser.add_argument("--depth",type=int,required=True,help="maximum accelerated odd steps")
    parser.add_argument("--max-nodes",type=int,default=100_000)
    parser.add_argument("--summary",action="store_true",help="omit individual certificate and residual classes")
    args = parser.parse_args()
    started = monotonic()
    result = pilot(Domain(32,(7,15,27,31),1000,2),args.depth,args.max_nodes)
    result.update(source=R2_H2, elapsedSeconds=round(monotonic()-started,6),
                  independentVerification="not performed by this pilot", officialVerdict=None)
    if args.summary:
        result.pop("covered")
        result.pop("unresolved")
        result["fullCertificateIncluded"] = False
    else:
        result["fullCertificateIncluded"] = True
    print(json.dumps(result,sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
