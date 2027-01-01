"""Independent small exact arithmetic checks; no global conjecture claim."""
from fractions import Fraction
from itertools import product
from unittest import TestCase

from lts_research.lts.collatz_realizer import Domain, Word, analyze, cycle_ratio_witness, next_ratio_exponent, one_cycle_candidate, pilot, ratio_good


def oracle(n, length):
    """Independent ordinary 3n+1 and divide-by-two loop."""
    trace, exponents = [n], []
    for _ in range(length):
        n = 3*n+1
        e = 0
        while n % 2 == 0:
            n //= 2
            e += 1
        exponents.append(e)
        trace.append(n)
    return tuple(exponents), trace


class CollatzRealizer(TestCase):
    def test_exact_residue_and_all_prefix_caps_match_independent_oracle(self):
        # Integral endpoint alone is insufficient: n=1 with exponent 1
        # produces even 2; genuine word (1,) has least odd realizer 3.
        self.assertEqual(Word((1,)).least_realizer,3)
        with self.assertRaises(ValueError):
            Word((1,)).endpoint(1)
        # Terminal recursion is legitimate arithmetic but not active continuation.
        frozen = Word((4,2))
        self.assertEqual(frozen.least_realizer, 5)
        self.assertEqual(frozen.first_terminal(5), 1)
        self.assertFalse(frozen.genuinely_realizes(5))
        self.assertEqual(frozen.least_genuine_realizer, 133)
        self.assertTrue(frozen.genuinely_realizes(133))
        self.assertEqual(Domain(2,(1,)).least_genuine(frozen),133)
        self.assertEqual(Domain(2,(1,),1,1).least_genuine(frozen),261)
        # (2,1) can end ABOVE the start despite an earlier strict descent.
        # A terminal-only cap misses this important distinction.
        w = Word((2,1))
        self.assertEqual(w.endpoint(9),11)
        self.assertEqual(w.non_descending_cap,1)
        for length in (1,2,3):
            for exponents in product(range(1,5),repeat=length):
                word=Word(exponents)
                realizer=word.least_realizer
                p,d,s=word.affine
                self.assertEqual(word.progression.modulus,2*d)
                for n in (*range(1,100,2),realizer,realizer+2*d,realizer+4*d):
                    actual, trace=oracle(n,length)
                    self.assertEqual(word.progression.contains(n),actual==exponents)
                    if actual==exponents:
                        self.assertEqual(d*trace[-1],p*n+s)
                        cap=word.non_descending_cap
                        self.assertEqual(all(x>=n for x in trace),cap is None or n<=cap)

    def test_admissible_minimum_and_sharp_upper_bound(self):
        domain=Domain(32,(7,15,27,31),1000,2)
        for exponents in ((1,1,2),(1,2,1),(2,1),(1,1,1,4),(1,4)):
            word=Word(exponents)
            result=analyze(word,domain)
            # Independent brute comparison over at least a full period of
            # the domain + exact word, including the mod-3 exclusion.
            bound=domain.lower+3*max(word.progression.modulus,domain.modulus)
            candidates=[n for n in range(domain.lower,bound) if n%32 in domain.residues and n%3!=2
                        and oracle(n,len(exponents))[0]==exponents]
            self.assertEqual(result["leastAdmissible"],min(candidates,default=None))
            cap=word.non_descending_cap
            if cap is not None:
                bounded=[n for n in candidates if n<=cap]
                # Every finite cap in this fixture is below the tested period.
                self.assertLess(cap,bound)
                self.assertEqual(result["greatestNonDescending"],max(bounded,default=None))
        with self.assertRaises(ValueError):
            Word((0,))
        with self.assertRaises(ValueError):
            Domain(32,(2,),1000,2)

    def test_ratio_tail_partition_and_bounded_pilot(self):
        domain=Domain(32,(7,15,27,31),1000,2)
        for exponents in ((),(1,),(1,1),(1,2),(1,1,2)):
            word=Word(exponents)
            q=next_ratio_exponent(word)
            tail=word.tail_class(q)
            for n in range(1,500,2):
                actual,_=oracle(n,len(exponents)+1)
                self.assertEqual(tail.contains(n),actual[:-1]==exponents and actual[-1]>=q)
            self.assertTrue(ratio_good(len(exponents)+1,sum(exponents)+q))
            if q>1:
                self.assertFalse(ratio_good(len(exponents)+1,sum(exponents)+q-1))
        result=pilot(domain,depth=7)
        self.assertGreater(result["ratioClasses"],0)
        self.assertGreater(result["unresolvedClasses"],0)
        self.assertEqual(Fraction(**result["ratioDensity"])+Fraction(**result["unresolvedDensity"]),1)
        for n in range(1000,1500):
            if n%32 not in domain.residues or n%3==2:
                continue
            actual,_=oracle(n,7)
            expected=any(ratio_good(i,sum(actual[:i])) for i in range(1,8))
            observed=sum(n%r["modulus"]==r["residue"] for r in result["covered"])
            remaining=sum(n%r["modulus"]==r["residue"] for r in result["unresolved"])
            self.assertEqual(observed+remaining,1)
            self.assertEqual(observed,int(expected))
        # An actual endpoint 1 permits a finite ordinary-cycle extension;
        # the count helper alone is not evidence of such an endpoint.
        hit=one_cycle_candidate(Word((2,)),Domain(2,(1,)))
        self.assertEqual(hit["start"],1)
        self.assertIsNone(one_cycle_candidate(Word((2,)),domain))
        for o,e in ((0,0),(1,2),(8,1),(50,0)):
            counts=cycle_ratio_witness(o,e)
            self.assertEqual(counts["oddSteps"],o+counts["cycles"])
            self.assertEqual(counts["evenSteps"],e+2*counts["cycles"])
            self.assertTrue(ratio_good(counts["oddSteps"],counts["evenSteps"]))
        curtailed=pilot(domain,depth=7,max_nodes=1)
        self.assertEqual(Fraction(**curtailed["ratioDensity"])+Fraction(**curtailed["unresolvedDensity"]),1)
        self.assertGreater(curtailed["unresolvedClasses"],0)
