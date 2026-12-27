import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.BigOperators.Group.Finset.Sigma
import Mathlib.Algebra.BigOperators.Fin
import Mathlib.Tactic.FinCases
import Mathlib.Algebra.Order.BigOperators.Ring.Finset
import Mathlib.Algebra.Order.Ring.Rat
import Mathlib.Tactic.NormNum

/-!
A reusable soundness theorem for exact nonnegative linear certificates.
No data parser or numerical search is trusted by these theorems. Matrix,
bounds, variables, and multipliers have their dimensions in their types.
-/
namespace LTS.Farkas

open scoped BigOperators

variable {K : Type*} [CommRing K] [LinearOrder K] [IsStrictOrderedRing K]
variable {m n : ℕ}

/-- All rows are interpreted as dot(Aᵢ,x) ≤ bᵢ. Variables are unrestricted. -/
def dot (u x : Fin n → K) : K := ∑ j, u j * x j

def feasible (A : Fin m → Fin n → K) (b : Fin m → K) (x : Fin n → K) : Prop :=
  ∀ i, dot (A i) x ≤ b i

def combinedRow (A : Fin m → Fin n → K) (w : Fin m → K) : Fin n → K :=
  fun j => ∑ i, w i * A i j

def combinedBound (b w : Fin m → K) : K := ∑ i, w i * b i

def weightsValid (w : Fin m → K) : Prop :=
  0 < m ∧ 0 < n ∧ (∀ i, 0 ≤ w i) ∧ ∃ i, 0 < w i

/-- Mathematical content of a nontrivial weighted conclusion certificate. -/
def weightedValid (A : Fin m → Fin n → K) (b w : Fin m → K)
    (c : Fin n → K) (d : K) : Prop :=
  weightsValid (n := n) w ∧ (∃ j, c j ≠ 0) ∧
    (∀ j, combinedRow A w j = c j) ∧ combinedBound b w ≤ d

/-- Mathematical content of a contradiction certificate. -/
def infeasibleValid (A : Fin m → Fin n → K) (b w : Fin m → K) : Prop :=
  weightsValid (n := n) w ∧
    (∀ j, combinedRow A w j = 0) ∧ combinedBound b w < 0

omit [LinearOrder K] [IsStrictOrderedRing K] in
theorem weighted_rows_eq (A : Fin m → Fin n → K) (w : Fin m → K)
    (x : Fin n → K) :
    dot (combinedRow A w) x = ∑ i, w i * dot (A i) x := by
  unfold dot combinedRow
  simp_rw [Finset.sum_mul, mul_assoc]
  rw [Finset.sum_comm]
  simp_rw [Finset.mul_sum]

/-- Summing row inequalities with nonnegative multipliers preserves order. -/
theorem combination_sound (A : Fin m → Fin n → K) (b w : Fin m → K)
    (x : Fin n → K) (hw : ∀ i, 0 ≤ w i) (hx : feasible A b x) :
    dot (combinedRow A w) x ≤ combinedBound b w := by
  rw [weighted_rows_eq]
  exact Finset.sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (hx i) (hw i)

/-- An exact weighted certificate proves the specified inequality for every
feasible point. It does not assert the existence of any feasible point. -/
theorem weighted_sound (A : Fin m → Fin n → K) (b w : Fin m → K)
    (c : Fin n → K) (d : K) (hv : weightedValid A b w c d) :
    ∀ x, feasible A b x → dot c x ≤ d := by
  rcases hv with ⟨⟨_,_,hw,_⟩,_,hc,hd⟩
  intro x hx
  have he : combinedRow A w = c := funext hc
  exact (he ▸ combination_sound A b w x hw hx).trans hd

/-- A zero combined coefficient row and a negative combined bound refute
feasibility for every candidate point, not merely sampled input points. -/
theorem infeasible_sound (A : Fin m → Fin n → K) (b w : Fin m → K)
    (hv : infeasibleValid A b w) : ¬ ∃ x, feasible A b x := by
  rcases hv with ⟨⟨_,_,hw,_⟩,hc,hd⟩
  rintro ⟨x,hx⟩
  have h := combination_sound A b w x hw hx
  have he : combinedRow A w = fun _ => 0 := funext hc
  rw [he] at h
  simp [dot] at h
  exact (not_lt_of_ge h) hd

/-- Computable finite validity on typed data, with its soundness proved below.
The decision procedure is useful for concrete rational data; arbitrary ordered
rings need not have computationally useful instances. -/
instance weightedValidDecidable (A : Fin m → Fin n → K) (b w : Fin m → K)
    (c : Fin n → K) (d : K) : Decidable (weightedValid A b w c d) := by
  unfold weightedValid weightsValid
  infer_instance

instance infeasibleValidDecidable (A : Fin m → Fin n → K) (b w : Fin m → K) :
    Decidable (infeasibleValid A b w) := by
  unfold infeasibleValid weightsValid
  infer_instance

def weightedCheck (A : Fin m → Fin n → K) (b w : Fin m → K)
    (c : Fin n → K) (d : K) : Bool :=
  decide (weightedValid A b w c d)

def infeasibleCheck (A : Fin m → Fin n → K) (b w : Fin m → K) : Bool :=
  decide (infeasibleValid A b w)

theorem weighted_check_sound (A : Fin m → Fin n → K) (b w : Fin m → K)
    (c : Fin n → K) (d : K) (h : weightedCheck A b w c d = true) :
    ∀ x, feasible A b x → dot c x ≤ d := by
  exact weighted_sound A b w c d (of_decide_eq_true h)

theorem infeasible_check_sound (A : Fin m → Fin n → K) (b w : Fin m → K)
    (h : infeasibleCheck A b w = true) : ¬ ∃ x, feasible A b x := by
  exact infeasible_sound A b w (of_decide_eq_true h)

-- Exact independent replay of the synthetic rational and contradiction examples.
example : weightedCheck
    (fun (i : Fin 2) (j : Fin 2) => if i=0 then (if j=0 then (2 : ℚ) else -1)
      else (if j=0 then 0 else 3))
    (fun i => if i=0 then 3/2 else 2) (fun i => if i=0 then 1/2 else 2/3)
    (fun j => if j=0 then 1 else 3/2) (9/4) = true := by
  unfold weightedCheck
  apply decide_eq_true
  refine ⟨⟨by decide, by decide, ?_, ⟨0, by norm_num⟩⟩, ⟨0, by norm_num⟩, ?_, ?_⟩
  · intro i; fin_cases i <;> norm_num
  · intro j; fin_cases j <;> norm_num [combinedRow, Fin.sum_univ_two]
  · norm_num [combinedBound, Fin.sum_univ_two]

example : infeasibleCheck (fun (i : Fin 2) (_ : Fin 1) => if i=0 then (1 : ℚ) else -1)
    (fun i => if i=0 then 0 else -1) (fun _ => 1) = true := by
  unfold infeasibleCheck
  apply decide_eq_true
  refine ⟨⟨by decide, by decide, ?_, ⟨0, by norm_num⟩⟩, ?_, ?_⟩
  · intro i; norm_num
  · intro j; norm_num [combinedRow, Fin.sum_univ_two]
  · norm_num [combinedBound, Fin.sum_univ_two]

#print axioms weighted_check_sound
#print axioms infeasible_check_sound
#print axioms weighted_sound
#print axioms infeasible_sound

end LTS.Farkas
