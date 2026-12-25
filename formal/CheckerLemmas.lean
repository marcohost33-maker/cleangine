import Mathlib

/-! What the exact checker relies on and `engine/formal/Cleangine.lean` leaves open: the Bernstein bound on a cell, the integer
    root, the test by pivots, the step from complex to real matrices, and the cover of the domain by halved cells.
    Statements about the mathematics in the form the code uses. No proof that the Python code computes these functions. -/
namespace Cleangine

open Finset

section Bernstein

/-- Bernstein polynomial `k` of degree `n`. -/
def bern (n k : ℕ) (t : ℝ) : ℝ := (n.choose k : ℝ) * t ^ k * (1 - t) ^ (n - k)

theorem bern_nonneg {t : ℝ} (n k : ℕ) (h0 : 0 ≤ t) (h1 : t ≤ 1) : 0 ≤ bern n k t := by
  have h := sub_nonneg.2 h1
  unfold bern
  positivity

theorem bern_sum (n : ℕ) (t : ℝ) : ∑ k ∈ range (n + 1), bern n k t = 1 := by
  have h := add_pow t (1 - t) n
  rw [add_sub_cancel, one_pow] at h
  rw [h]
  refine sum_congr rfl fun k _ => ?_
  unfold bern
  ring

/-- A lower bound of the coefficients is a lower bound of the polynomial on the whole cell. -/
theorem bernstein_cell_lower (m n : ℕ) (b : ℕ → ℕ → ℝ) (l s t : ℝ)
    (hs0 : 0 ≤ s) (hs1 : s ≤ 1) (ht0 : 0 ≤ t) (ht1 : t ≤ 1)
    (hb : ∀ i ∈ range (m + 1), ∀ j ∈ range (n + 1), l ≤ b i j) :
    l ≤ ∑ i ∈ range (m + 1), ∑ j ∈ range (n + 1), b i j * (bern m i s * bern n j t) := by
  have one : ∑ i ∈ range (m + 1), ∑ j ∈ range (n + 1), bern m i s * bern n j t = 1 := by
    rw [← sum_mul_sum, bern_sum, bern_sum, one_mul]
  calc
    l = l * ∑ i ∈ range (m + 1), ∑ j ∈ range (n + 1), bern m i s * bern n j t := by rw [one, mul_one]
    _ = ∑ i ∈ range (m + 1), ∑ j ∈ range (n + 1), l * (bern m i s * bern n j t) := by simp only [mul_sum]
    _ ≤ _ := sum_le_sum fun i hi => sum_le_sum fun j hj =>
        mul_le_mul_of_nonneg_right (hb i hi j hj) (mul_nonneg (bern_nonneg m i hs0 hs1) (bern_nonneg n j ht0 ht1))

end Bernstein

section Root

/-- `k = isqrt(p * S * S // q)` encloses the root of `p / q` between `k / S` and `(k + 1) / S`. -/
theorem isqrt_encloses (p q S : ℕ) (hq : 0 < q) (hS : 0 < S) :
    (Nat.sqrt (p * S * S / q) : ℝ) / S ≤ Real.sqrt ((p : ℝ) / q) ∧
    Real.sqrt ((p : ℝ) / q) < ((Nat.sqrt (p * S * S / q) : ℝ) + 1) / S := by
  set k := Nat.sqrt (p * S * S / q) with hk
  have low : k * k * q ≤ p * S * S :=
    (Nat.le_div_iff_mul_le hq).1 (Nat.sqrt_le _)
  have high : p * S * S < (k + 1) * (k + 1) * q :=
    (Nat.div_lt_iff_lt_mul hq).1 (Nat.lt_succ_sqrt _)
  have low' : (k : ℝ) * k * q ≤ p * S * S := by exact_mod_cast low
  have high' : (p : ℝ) * S * S < (k + 1) * (k + 1) * q := by exact_mod_cast high
  have q0 : (0 : ℝ) < q := by exact_mod_cast hq
  have S0 : (0 : ℝ) < S := by exact_mod_cast hS
  constructor
  · apply Real.le_sqrt_of_sq_le
    rw [div_pow, div_le_div_iff₀ (by positivity) q0]
    nlinarith
  · rw [Real.sqrt_lt' (by positivity), div_pow, div_lt_div_iff₀ q0 (by positivity)]
    nlinarith

end Root

section Pivots

variable {K : Type*} [Field K] [LinearOrder K] [IsStrictOrderedRing K]

/-- The quadratic form of a matrix. -/
def form {n : ℕ} (H : Fin n → Fin n → K) (x : Fin n → K) : K := ∑ i, ∑ j, x i * H i j * x j

/-- What is left after the first row and column have been eliminated. -/
def rest {n : ℕ} (H : Fin (n + 1) → Fin (n + 1) → K) : Fin n → Fin n → K :=
  fun i j => H i.succ j.succ - H i.succ 0 * H 0 j.succ / H 0 0

/-- The test of the code: eliminate, and stop at the first pivot that is not positive. -/
def pivots : (n : ℕ) → (Fin n → Fin n → K) → Prop
  | 0, _ => True
  | n + 1, H => 0 < H 0 0 ∧ pivots n (rest H)

theorem rest_symm {n : ℕ} {H : Fin (n + 1) → Fin (n + 1) → K} (h : ∀ i j, H i j = H j i) (i j : Fin n) :
    rest H i j = rest H j i := by
  unfold rest
  rw [h i.succ j.succ, h i.succ 0, h 0 j.succ]
  ring

/-- One step of the elimination completes the square. -/
theorem form_step {n : ℕ} {H : Fin (n + 1) → Fin (n + 1) → K} (h : ∀ i j, H i j = H j i) (h0 : H 0 0 ≠ 0)
    (x : Fin (n + 1) → K) :
    form H x = H 0 0 * (x 0 + (∑ j, H 0 (Fin.succ j) * x (Fin.succ j)) / H 0 0) ^ 2 + form (rest H) (fun i => x i.succ) := by
  have cross : ∑ i : Fin n, ∑ j : Fin n, x i.succ * (H i.succ 0 * H 0 j.succ / H 0 0) * x j.succ
      = (∑ j : Fin n, H 0 j.succ * x j.succ) * (∑ j : Fin n, H 0 j.succ * x j.succ) / H 0 0 := by
    rw [sum_mul_sum, sum_div]
    refine sum_congr rfl fun i _ => ?_
    rw [sum_div]
    refine sum_congr rfl fun j _ => ?_
    rw [h i.succ 0]
    ring
  have left : ∑ i : Fin n, x i.succ * H i.succ 0 * x 0 = (∑ j : Fin n, H 0 j.succ * x j.succ) * x 0 := by
    rw [sum_mul]
    refine sum_congr rfl fun i _ => ?_
    rw [h i.succ 0]
    ring
  have top : ∑ j : Fin n, x 0 * H 0 j.succ * x j.succ = x 0 * ∑ j : Fin n, H 0 j.succ * x j.succ := by
    rw [mul_sum]
    exact sum_congr rfl fun j _ => by ring
  have tail : form (rest H) (fun i => x i.succ) = (∑ i : Fin n, ∑ j : Fin n, x i.succ * H i.succ j.succ * x j.succ)
      - (∑ j : Fin n, H 0 j.succ * x j.succ) * (∑ j : Fin n, H 0 j.succ * x j.succ) / H 0 0 := by
    rw [← cross, ← sum_sub_distrib]
    refine sum_congr rfl fun i _ => ?_
    rw [← sum_sub_distrib]
    refine sum_congr rfl fun j _ => ?_
    unfold rest
    ring
  rw [tail]
  unfold form
  simp only [Fin.sum_univ_succ, sum_add_distrib]
  rw [left, top]
  field_simp
  ring

/-- The test answers yes exactly for the positive definite matrices. -/
theorem pivots_iff : ∀ (n : ℕ) (H : Fin n → Fin n → K), (∀ i j, H i j = H j i) →
    (pivots n H ↔ ∀ x : Fin n → K, x ≠ 0 → 0 < form H x)
  | 0, H, _ => by
    constructor
    · intro _ x hx
      exact absurd (Subsingleton.elim x 0) hx
    · intro _
      trivial
  | n + 1, H, h => by
    have ih := pivots_iff n (rest H) (rest_symm h)
    constructor
    · rintro ⟨h0, hr⟩ x hx
      rw [form_step h h0.ne' x]
      by_cases ht : (fun i : Fin n => x i.succ) = 0
      · have hx0 : x 0 ≠ 0 := by
          intro e
          apply hx
          funext i
          refine Fin.cases e (fun j => ?_) i
          exact congrFun ht j
        have hz : ∀ j : Fin n, x j.succ = 0 := fun j => congrFun ht j
        have : form (rest H) (fun i => x i.succ) = 0 := by
          rw [ht]; simp [form]
        rw [this]
        simp only [hz, mul_zero, sum_const_zero, zero_div, add_zero]
        positivity
      · have := ih.1 hr _ ht
        have : 0 ≤ H 0 0 * (x 0 + (∑ j, H 0 (Fin.succ j) * x (Fin.succ j)) / H 0 0) ^ 2 := by positivity
        linarith
    · intro hp
      have h0 : 0 < H 0 0 := by
        have := hp (Fin.cons 1 0) (fun e => one_ne_zero (congrFun e 0))
        simpa [form, Fin.sum_univ_succ] using this
      refine ⟨h0, ih.2 fun y hy => ?_⟩
      have := hp (Fin.cons (-(∑ j, H 0 (Fin.succ j) * y j) / H 0 0) y) (fun e => hy (funext fun i => by simpa using congrFun e i.succ))
      rw [form_step h h0.ne'] at this
      simpa [neg_div] using this

end Pivots

section Gram

variable {K : Type*} [Field K] [LinearOrder K] [IsStrictOrderedRing K]

/-- `|M v|^2` for a complex matrix `M = P + iQ` and a complex vector `v = x + iy`, written with real parts. -/
def image {n : ℕ} (P Q : Fin n → Fin n → K) (x y : Fin n → K) : K :=
  ∑ k, ((∑ i, (P k i * x i - Q k i * y i)) ^ 2 + (∑ i, (P k i * y i + Q k i * x i)) ^ 2)

/-- `|v|^2`. -/
def size {n : ℕ} (x y : Fin n → K) : K := ∑ i, (x i ^ 2 + y i ^ 2)

/-- Real and imaginary part of `M*M - c I`. -/
def gramRe {n : ℕ} (P Q : Fin n → Fin n → K) (c : K) (i j : Fin n) : K :=
  (∑ k, (P k i * P k j + Q k i * Q k j)) - if i = j then c else 0

def gramIm {n : ℕ} (P Q : Fin n → Fin n → K) (i j : Fin n) : K := ∑ k, (P k i * Q k j - Q k i * P k j)

/-- The real matrix of twice the size that the code tests: `[[Re, -Im], [Im, Re]]`. -/
def realMatrix {n : ℕ} (P Q : Fin n → Fin n → K) (c : K) : Fin (n + n) → Fin (n + n) → K :=
  fun a b => Fin.addCases
    (fun i => Fin.addCases (fun j => gramRe P Q c i j) (fun j => -gramIm P Q i j) b)
    (fun i => Fin.addCases (fun j => gramIm P Q i j) (fun j => gramRe P Q c i j) b) a

omit [LinearOrder K] [IsStrictOrderedRing K] in
theorem gramRe_symm {n : ℕ} (P Q : Fin n → Fin n → K) (c : K) (i j : Fin n) : gramRe P Q c i j = gramRe P Q c j i := by
  unfold gramRe
  congr 1
  · exact sum_congr rfl fun k _ => by ring
  · simp only [eq_comm]

omit [LinearOrder K] [IsStrictOrderedRing K] in
theorem gramIm_anti {n : ℕ} (P Q : Fin n → Fin n → K) (i j : Fin n) : gramIm P Q i j = -gramIm P Q j i := by
  unfold gramIm
  rw [← sum_neg_distrib]
  exact sum_congr rfl fun k _ => by ring

omit [LinearOrder K] [IsStrictOrderedRing K] in
theorem realMatrix_symm {n : ℕ} (P Q : Fin n → Fin n → K) (c : K) (a b : Fin (n + n)) : realMatrix P Q c a b = realMatrix P Q c b a := by
  unfold realMatrix
  refine Fin.addCases (fun i => ?_) (fun i => ?_) a <;> refine Fin.addCases (fun j => ?_) (fun j => ?_) b <;>
    simp only [Fin.addCases_left, Fin.addCases_right]
  · exact gramRe_symm P Q c i j
  · rw [gramIm_anti P Q i j, neg_neg]
  · exact gramIm_anti P Q i j
  · exact gramRe_symm P Q c i j

omit [LinearOrder K] [IsStrictOrderedRing K] in
/-- The form of the real matrix is `|M v|^2 - c |v|^2`. -/
theorem form_realMatrix {n : ℕ} (P Q : Fin n → Fin n → K) (c : K) (x y : Fin n → K) :
    form (realMatrix P Q c) (Fin.append x y) = image P Q x y - c * size x y := by
  have diag : ∀ u : Fin n → K, ∑ i, ∑ j, u i * (if i = j then c else 0) * u j = c * ∑ i, u i ^ 2 := by
    intro u
    rw [mul_sum]
    refine sum_congr rfl fun i _ => ?_
    simp only [mul_ite, mul_zero, ite_mul, zero_mul, sum_ite_eq, mem_univ, ite_true]
    ring
  have squares : image P Q x y = ∑ i, ∑ j, ∑ k,
      (x i * (P k i * P k j + Q k i * Q k j) * x j - x i * (P k i * Q k j - Q k i * P k j) * y j
        + (y i * (P k i * Q k j - Q k i * P k j) * x j + y i * (P k i * P k j + Q k i * Q k j) * y j)) := by
    have swap : ∀ f : Fin n → Fin n → Fin n → K, ∑ i, ∑ j, ∑ k, f i j k = ∑ k, ∑ i, ∑ j, f i j k := by
      intro f
      rw [show (∑ i, ∑ j, ∑ k, f i j k) = ∑ i, ∑ k, ∑ j, f i j k from sum_congr rfl fun i _ => sum_comm, sum_comm]
    rw [swap]
    unfold image
    refine sum_congr rfl fun k _ => ?_
    rw [sq, sq, sum_mul_sum, sum_mul_sum, ← sum_add_distrib]
    refine sum_congr rfl fun i _ => ?_
    rw [← sum_add_distrib]
    exact sum_congr rfl fun j _ => by ring
  have blocks : form (realMatrix P Q c) (Fin.append x y) = ∑ i, ∑ j,
      (x i * gramRe P Q c i j * x j - x i * gramIm P Q i j * y j + (y i * gramIm P Q i j * x j + y i * gramRe P Q c i j * y j)) := by
    unfold form realMatrix
    simp only [Fin.sum_univ_add, Fin.append_left, Fin.append_right, Fin.addCases_left, Fin.addCases_right]
    rw [← sum_add_distrib]
    refine sum_congr rfl fun i _ => ?_
    simp only [← sum_add_distrib]
    exact sum_congr rfl fun j _ => by ring
  have expand : ∀ i j, x i * gramRe P Q c i j * x j - x i * gramIm P Q i j * y j
        + (y i * gramIm P Q i j * x j + y i * gramRe P Q c i j * y j)
      = (∑ k, (x i * (P k i * P k j + Q k i * Q k j) * x j - x i * (P k i * Q k j - Q k i * P k j) * y j
        + (y i * (P k i * Q k j - Q k i * P k j) * x j + y i * (P k i * P k j + Q k i * Q k j) * y j)))
        - (x i * (if i = j then c else 0) * x j + y i * (if i = j then c else 0) * y j) := by
    intro i j
    unfold gramRe gramIm
    simp only [sum_add_distrib, sum_sub_distrib, ← mul_sum, ← sum_mul]
    ring
  rw [blocks, squares]
  simp only [expand, sum_sub_distrib, sum_add_distrib, diag]
  unfold size
  rw [sum_add_distrib]
  ring

/-- OUTSIDE at a point: the test says yes exactly if `|M v| > eps |v|` for every vector that is not zero. -/
theorem outside_iff {n : ℕ} (P Q : Fin n → Fin n → K) (eps : K) :
    pivots (n + n) (realMatrix P Q (eps ^ 2)) ↔ ∀ x y : Fin n → K, (x ≠ 0 ∨ y ≠ 0) → eps ^ 2 * size x y < image P Q x y := by
  rw [pivots_iff _ _ (realMatrix_symm P Q _)]
  constructor
  · intro h x y hv
    have := h (Fin.append x y) (fun e => by
      rcases hv with hx | hy
      · exact hx (funext fun i => (Fin.append_left x y i).symm.trans (congrFun e (Fin.castAdd n i)))
      · exact hy (funext fun i => (Fin.append_right x y i).symm.trans (congrFun e (Fin.natAdd n i))))
    rw [form_realMatrix] at this
    linarith
  · intro h v hv
    have split : v = Fin.append (fun i => v (Fin.castAdd n i)) (fun i => v (Fin.natAdd n i)) := (Fin.append_castAdd_natAdd).symm
    rw [split, form_realMatrix]
    have : (fun i => v (Fin.castAdd n i)) ≠ 0 ∨ (fun i => v (Fin.natAdd n i)) ≠ 0 := by
      by_contra e
      rw [not_or, not_not, not_not] at e
      apply hv
      rw [split, e.1, e.2]
      funext i
      refine Fin.addCases (fun j => ?_) (fun j => ?_) i
      · exact Fin.append_left _ _ j
      · exact Fin.append_right _ _ j
    have := h _ _ this
    linarith

/-- INSIDE at a point: a positive margin shows a vector that is not zero with `|M v| < eps |v|`. -/
theorem inside_of_margin {n : ℕ} (P Q : Fin n → Fin n → K) (eps : K) (x y : Fin n → K)
    (h : 0 < eps ^ 2 * size x y - image P Q x y) : (x ≠ 0 ∨ y ≠ 0) ∧ image P Q x y < eps ^ 2 * size x y := by
  refine ⟨?_, by linarith⟩
  by_contra e
  rw [not_or, not_not, not_not] at e
  rw [e.1, e.2] at h
  simp [size, image] at h

end Gram

section Cast

/-- The test with rational numbers says the same as the test with the same numbers read as real ones. -/
theorem pivots_cast : ∀ (n : ℕ) (H : Fin n → Fin n → ℚ), pivots n (fun i j => (H i j : ℝ)) ↔ pivots n H
  | 0, _ => Iff.rfl
  | n + 1, H => by
    have step : rest (fun i j => (H i j : ℝ)) = fun i j => ((rest H i j : ℚ) : ℝ) := by
      funext i j
      unfold rest
      push_cast
      rfl
    unfold pivots
    rw [step, pivots_cast n (rest H)]
    exact and_congr_left fun _ => Rat.cast_pos

theorem realMatrix_cast {n : ℕ} (P Q : Fin n → Fin n → ℚ) (c : ℚ) :
    (fun a b => ((realMatrix P Q c a b : ℚ) : ℝ)) = realMatrix (fun i j => (P i j : ℝ)) (fun i j => (Q i j : ℝ)) (c : ℝ) := by
  have sum_cast : ∀ f : Fin n → ℚ, ((∑ k, f k : ℚ) : ℝ) = ∑ k, (f k : ℝ) := fun f => map_sum (Rat.castHom ℝ) f univ
  have re : ∀ i j, ((gramRe P Q c i j : ℚ) : ℝ) = gramRe (fun i j => (P i j : ℝ)) (fun i j => (Q i j : ℝ)) (c : ℝ) i j := by
    intro i j
    unfold gramRe
    split_ifs <;> rw [Rat.cast_sub, sum_cast] <;> push_cast <;> rfl
  have im : ∀ i j, ((gramIm P Q i j : ℚ) : ℝ) = gramIm (fun i j => (P i j : ℝ)) (fun i j => (Q i j : ℝ)) i j := by
    intro i j
    unfold gramIm
    rw [sum_cast]
    push_cast
    rfl
  funext a b
  unfold realMatrix
  refine Fin.addCases (fun i => ?_) (fun i => ?_) a <;> refine Fin.addCases (fun j => ?_) (fun j => ?_) b <;>
    simp only [Fin.addCases_left, Fin.addCases_right, Rat.cast_neg, re, im]

/-- What an OUTSIDE by the exact test means: `M = P + iQ` and `eps` are rational, and `|M v| > eps |v|` holds for every complex
    vector `v = x + iy` with real `x` and `y` that is not zero. With `M = zI - A` this is `sigma_min(zI - A) > eps`. -/
theorem outside_sound {n : ℕ} (P Q : Fin n → Fin n → ℚ) (eps : ℚ) :
    pivots (n + n) (realMatrix P Q (eps ^ 2)) ↔ ∀ x y : Fin n → ℝ, (x ≠ 0 ∨ y ≠ 0) →
      (eps : ℝ) ^ 2 * size x y < image (fun i j => (P i j : ℝ)) (fun i j => (Q i j : ℝ)) x y := by
  rw [← pivots_cast, realMatrix_cast, Rat.cast_pow, outside_iff]

end Cast

section Cover

/-- A closed box with rational corners. -/
structure Box where
  (x0 x1 y0 y1 : ℚ)

namespace Box

def area (b : Box) : ℚ := (b.x1 - b.x0) * (b.y1 - b.y0)

def has (b : Box) (x y : ℝ) : Prop := (b.x0 : ℝ) ≤ x ∧ x ≤ b.x1 ∧ (b.y0 : ℝ) ≤ y ∧ y ≤ b.y1

def hasInside (b : Box) (x y : ℝ) : Prop := (b.x0 : ℝ) < x ∧ x < b.x1 ∧ (b.y0 : ℝ) < y ∧ y < b.y1

/-- The digits of a path: 0 and 1 halve in x, 2 and 3 in y; the odd one is the upper half. -/
def half (b : Box) : Bool → Bool → Box
  | false, false => ⟨b.x0, (b.x0 + b.x1) / 2, b.y0, b.y1⟩
  | false, true => ⟨(b.x0 + b.x1) / 2, b.x1, b.y0, b.y1⟩
  | true, false => ⟨b.x0, b.x1, b.y0, (b.y0 + b.y1) / 2⟩
  | true, true => ⟨b.x0, b.x1, (b.y0 + b.y1) / 2, b.y1⟩

end Box

/-- A partition: a cell is a leaf, or it is halved once and both halves are partitioned. -/
inductive Tree
  | leaf : Tree
  | cut : Bool → Tree → Tree → Tree

def cells : Tree → Box → List Box
  | .leaf, b => [b]
  | .cut a l r, b => cells l (b.half a false) ++ cells r (b.half a true)

theorem cells_area : ∀ (t : Tree) (b : Box), ((cells t b).map Box.area).sum = b.area
  | .leaf, b => by simp [cells]
  | .cut a l r, b => by
    rw [cells, List.map_append, List.sum_append, cells_area l, cells_area r]
    cases a <;> simp only [Box.half, Box.area] <;> ring

/-- No point of the domain is missed. -/
theorem cells_cover : ∀ (t : Tree) (b : Box) (x y : ℝ), b.has x y → ∃ c ∈ cells t b, c.has x y
  | .leaf, b, x, y, h => ⟨b, by simp [cells], h⟩
  | .cut a l r, b, x, y, h => by
    have : (b.half a false).has x y ∨ (b.half a true).has x y := by
      obtain ⟨h1, h2, h3, h4⟩ := h
      cases a <;> simp only [Box.half, Box.has] <;> push_cast
      · rcases le_total x (((b.x0 : ℝ) + b.x1) / 2) with e | e
        · exact Or.inl ⟨h1, e, h3, h4⟩
        · exact Or.inr ⟨e, h2, h3, h4⟩
      · rcases le_total y (((b.y0 : ℝ) + b.y1) / 2) with e | e
        · exact Or.inl ⟨h1, h2, h3, e⟩
        · exact Or.inr ⟨h1, h2, e, h4⟩
    rcases this with e | e
    · obtain ⟨c, hc, hp⟩ := cells_cover l _ x y e
      exact ⟨c, by rw [cells]; exact List.mem_append_left _ hc, hp⟩
    · obtain ⟨c, hc, hp⟩ := cells_cover r _ x y e
      exact ⟨c, by rw [cells]; exact List.mem_append_right _ hc, hp⟩

theorem half_inside {b : Box} {a u : Bool} {x y : ℝ} (h : (b.half a u).hasInside x y) : b.hasInside x y := by
  obtain ⟨h1, h2, h3, h4⟩ := h
  cases a <;> cases u <;> simp only [Box.half] at h1 h2 h3 h4 <;> push_cast at h1 h2 h3 h4 <;>
    refine ⟨?_, ?_, ?_, ?_⟩ <;> linarith

theorem cells_inside : ∀ (t : Tree) (b c : Box) (x y : ℝ), c ∈ cells t b → c.hasInside x y → b.hasInside x y
  | .leaf, b, c, x, y, hc, h => by
    rw [cells, List.mem_singleton] at hc
    exact hc ▸ h
  | .cut a l r, b, c, x, y, hc, h => by
    rw [cells, List.mem_append] at hc
    rcases hc with e | e
    · exact half_inside (cells_inside l _ c x y e h)
    · exact half_inside (cells_inside r _ c x y e h)

/-- Two cells share no inner point, so the areas of cells may be added. -/
theorem cells_disjoint : ∀ (t : Tree) (b : Box),
    (cells t b).Pairwise fun c d => ∀ x y : ℝ, ¬(c.hasInside x y ∧ d.hasInside x y)
  | .leaf, b => by rw [cells]; exact List.pairwise_singleton _ _
  | .cut a l r, b => by
    rw [cells, List.pairwise_append]
    refine ⟨cells_disjoint l _, cells_disjoint r _, ?_⟩
    rintro c hc d hd x y ⟨h, k⟩
    have h' := cells_inside l _ c x y hc h
    have k' := cells_inside r _ d x y hd k
    obtain ⟨h1, h2, h3, h4⟩ := h'
    obtain ⟨k1, k2, k3, k4⟩ := k'
    cases a <;> simp only [Box.half] at h1 h2 h3 h4 k1 k2 k3 k4 <;> linarith

end Cover

#print axioms bern_nonneg
#print axioms bern_sum
#print axioms bernstein_cell_lower
#print axioms isqrt_encloses
#print axioms rest_symm
#print axioms form_step
#print axioms pivots_iff
#print axioms gramRe_symm
#print axioms gramIm_anti
#print axioms realMatrix_symm
#print axioms form_realMatrix
#print axioms outside_iff
#print axioms inside_of_margin
#print axioms pivots_cast
#print axioms realMatrix_cast
#print axioms outside_sound
#print axioms cells_area
#print axioms cells_cover
#print axioms half_inside
#print axioms cells_inside
#print axioms cells_disjoint
end Cleangine
