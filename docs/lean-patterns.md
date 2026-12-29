# Reading the Lean examples

`lts-research lean-patterns` lists four standalone source texts. Append one
name for its source, external obligations and SHA-256 of the exact bytes.
The wheel carries the same files as this checkout. Line endings can change
the digest. These references have no attached verifier run or approved
toolchain. The command only reads text.

| Example | Useful step | Check before transferring |
| --- | --- | --- |
| [WitnessPreservation](certificates/WitnessPreservation.lean) | Equal codes force equal decoded observations | A section only on realized codes suffices here. Check side information and the observer. |
| [FiniteCoverage](certificates/FiniteCoverage.lean) | Combine local proofs over a finite index | The cells can overlap. One uncovered endpoint breaks the argument. |
| [FarkasSoundness](certificates/FarkasSoundness.lean) | Check weighted inequalities or infeasibility | Reconstruct typed rows from the actual problem. The decoder is a separate obligation. |
| [MinimumRealizer](certificates/MinimumRealizer.lean) | Turn non-descent into a cap under the denominator condition | Check the exact recurrence and positivity before using a cap. |

For reuse, map source hypotheses to the assigned declaration, check definitions,
universe levels and import policy, and adapt only the needed argument inside
the authorized file. A future verification record would need the file hash,
exact toolchain and dependency revisions, checked declarations, trust and
axiom review and independent result. A different digest needs a fresh review.
Only the assigned official verifier can establish an LTS verdict.
