import Mathlib

/-! Reusable arithmetic checks for an exact accelerated Collatz word.
    No theorem here asserts the existence of a suitable word for every input. -/

namespace MinimumRealizer

/-- An integral endpoint is not sufficient: the endpoint must be odd. -/
theorem oddQuotient_iff_residue (P D S n : ℕ) :
    (∃ y : ℕ, y % 2 = 1 ∧ D * y = P * n + S) ↔
    (P * n + S) % (2 * D) = D := by
  constructor
  · rintro ⟨y, hy, h⟩
    rw [← h, show 2 * D = D * 2 by ring, Nat.mul_mod_mul_left, hy, mul_one]
  · intro h
    refine ⟨2 * ((P * n + S) / (2 * D)) + 1, by omega, ?_⟩
    have he := Nat.mod_add_div (P * n + S) (2 * D)
    rw [h] at he
    calc
      D * (2 * ((P * n + S) / (2 * D)) + 1) =
          D + (2 * D) * ((P * n + S) / (2 * D)) := by ring
      _ = P * n + S := he

/-- Exact necessary and sufficient numerical cap for one contracting prefix. -/
theorem nonDescend_iff_cap (P D S n y : ℕ) (hP : P < D)
    (h : D * y = P * n + S) :
    n ≤ y ↔ n ≤ S / (D - P) := by
  have hD : 0 < D := by omega
  have hdiff : 0 < D - P := by omega
  have hsum : D = P + (D-P) := by omega
  have hn : D*n = P*n+(D-P)*n := by
    calc
      D*n = (P+(D-P))*n := by nth_rw 1 [hsum]
      _ = _ := by ring
  constructor
  · intro hy
    have hh : D*n ≤ D*y := Nat.mul_le_mul_left D hy
    rw [h, hn] at hh
    have hc : (D-P)*n ≤ S := by omega
    exact (Nat.le_div_iff_mul_le hdiff).2 (by simpa [mul_comm] using hc)
  · intro hncap
    have hc := (Nat.le_div_iff_mul_le hdiff).1 hncap
    have hh : D*n ≤ D*y := by rw [h, hn]; simpa [mul_comm] using Nat.add_le_add_left hc (P*n)
    by_contra! he
    have hstrict := Nat.mul_lt_mul_of_pos_left he hD
    omega

/-- If a prefix has no contracting linear coefficient it cannot descend. -/
theorem nonDescend_of_le (P D S n y : ℕ) (hD : 0 < D)
    (hP : D ≤ P) (h : D * y = P*n+S) : n ≤ y := by
  by_contra! he
  have hstrict := Nat.mul_lt_mul_of_pos_left he hD
  have hp := Nat.mul_le_mul_right n hP
  omega

/-- Repeating the known 1→4→2→1 cycle strictly improves the ratio;
    a single cycle adds one odd and two even ordinary steps. -/
theorem cycle_improves (o e : ℕ)
    (h : 3001^o < 2^e * 1000^o) :
    3001^(o+1) < 2^(e+2) * 1000^(o+1) := by
  have h1 := Nat.mul_lt_mul_of_pos_right h (by decide : 0 < 3001)
  have h2 := Nat.mul_le_mul_left (2^e * 1000^o) (by decide : 3001 ≤ 4000)
  calc
    3001^(o+1) = 3001^o * 3001 := by rw [pow_succ]
    _ < (2^e * 1000^o) * 3001 := h1
    _ ≤ (2^e * 1000^o) * 4000 := h2
    _ = 2^(e+2) * 1000^(o+1) := by rw [pow_add, pow_succ]; norm_num; ring

/-- After an independently proved hit of 1, five cycles per earlier odd
    step plus five more suffice to obtain the strict ratio inequality. -/
theorem ratio_after_cycles (o e : ℕ) :
    3001^(o+5*(o+1)) < 2^(e+2*(5*(o+1))) * 1000^(o+5*(o+1)) := by
  have h6 : (3001:ℕ)^6 ≤ 2^10*1000^6 := by norm_num
  have h5 : (3001:ℕ)^5 < 2^10*1000^5 := by norm_num
  have hpow := Nat.pow_le_pow_left h6 o
  have hp : 0 < ((2:ℕ)^10*1000^6)^o := by positivity
  calc
    3001^(o+5*(o+1)) = (3001^6)^o * 3001^5 := by
      rw [← pow_mul, ← pow_add]; congr 1 <;> omega
    _ ≤ (2^10*1000^6)^o * 3001^5 := Nat.mul_le_mul_right _ hpow
    _ < (2^10*1000^6)^o * (2^10*1000^5) := Nat.mul_lt_mul_of_pos_left h5 hp
    _ = 2^(2*(5*(o+1))) * 1000^(o+5*(o+1)) := by
      rw [mul_pow, ← pow_mul, ← pow_mul]
      calc
        (2^(10*o)*1000^(6*o))*(2^10*1000^5) =
            (2^(10*o)*2^10)*(1000^(6*o)*1000^5) := by ring
        _ = _ := by
          have ha : 10*o+10 = 2*(5*(o+1)) := by omega
          have hb : 6*o+5 = o+5*(o+1) := by omega
          rw [← pow_add, ← pow_add, ha, hb]
    _ ≤ 2^(e+2*(5*(o+1))) * 1000^(o+5*(o+1)) := by
      have hm : 2*(5*(o+1)) ≤ e+2*(5*(o+1)) := Nat.le_add_left _ _
      exact Nat.mul_le_mul_right _ (Nat.pow_le_pow_right (by decide) hm)

#print axioms oddQuotient_iff_residue
#print axioms nonDescend_iff_cap
#print axioms nonDescend_of_le
#print axioms cycle_improves
#print axioms ratio_after_cycles

end MinimumRealizer
