import Mathlib

/-! A14 proof candidate. Not a qualified proof until checked in pinned Lean/Mathlib.
    These are mathematical abstractions, not a refinement proof of Python or C++. -/
namespace Cleangine

theorem horner_step (c w q a D E s : ℚ)
    (hD : D ≠ 0) (hE : E ≠ 0) (hs : s ≠ 0) :
    (c * q + E * w * q + a * (s * E)) / (D * (s * E)) =
      (c / E + w) * (q / (D * s)) + a / D := by
  field_simp
  <;> ring

theorem sqrt_enclosure (x l u : ℝ) (hx : 0 ≤ x)
    (hl : 0 ≤ l) (hu : 0 ≤ u) (h₁ : l*l ≤ x) (h₂ : x ≤ u*u) :
    l ≤ Real.sqrt x ∧ Real.sqrt x ≤ u := by
  have hsq := Real.sq_sqrt hx
  have hn := Real.sqrt_nonneg x
  constructor <;> nlinarith

theorem positive_margin (e v r : ℝ) (hr : 0 ≤ r)
    (hm : 0 < e^2*v-r) : 0 < v ∧ r ≤ e^2*v := by
  have hp : 0 < e^2*v := by linarith
  have he : 0 ≤ e^2 := sq_nonneg e
  constructor
  · by_contra hn
    have hv : v ≤ 0 := le_of_not_gt hn
    have hz : e^2*v ≤ 0 := mul_nonpos_of_nonneg_of_nonpos he hv
    linarith
  · linarith

theorem weighted_lower {ι : Type*} (s : Finset ι) (b w : ι → ℝ) (l : ℝ)
    (hb : ∀ i ∈ s, l ≤ b i) (hw : ∀ i ∈ s, 0 ≤ w i)
    (hs : ∑ i ∈ s, w i = 1) : l ≤ ∑ i ∈ s, w i * b i := by
  calc
    l = (∑ i ∈ s, w i) * l := by rw [hs, one_mul]
    _ = ∑ i ∈ s, w i * l := Finset.sum_mul _ _ _
    _ ≤ ∑ i ∈ s, w i * b i := Finset.sum_le_sum (fun i hi => mul_le_mul_of_nonneg_left (hb i hi) (hw i hi))

theorem partition_refinement (inside unknown newInside newOutside : ℚ)
    (hi : 0 ≤ newInside) (ho : 0 ≤ newOutside)
    (h : newInside + newOutside ≤ unknown) :
    inside ≤ inside + newInside ∧
    inside + newInside ≤ inside + unknown - newOutside ∧
    inside + unknown - newOutside ≤ inside + unknown := by
  constructor
  · linarith
  · constructor <;> linarith

#print axioms horner_step
#print axioms sqrt_enclosure
#print axioms positive_margin
#print axioms weighted_lower
#print axioms partition_refinement
end Cleangine
