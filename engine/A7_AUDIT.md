# Cleangine Assurance A7 — Development and evidence report

**13.12.2026 | A6 → A7 | PASS_SCOPED / RELEASE HOLD**

## 1. Scope and decisions

Implement A7 roadmap: adaptive integration of the A6 polynomial witness policy; stronger norm/residual bounds. Preserve original A6 release and all payloads. Use an explicit certificate schema instead of a silent change to A5 or A6. Choose strictly positive coupled margin as sufficient condition; retain A6 separate norm bounds to handle equality and other cases. Keep the existing A4 tie-break (minimum UNKNOWN mass, maximum INSIDE mass for equal cost, smallest preorder code). Stop refinement at any classified cell. This is an engineering policy, not a guarantee of global optimality over all proof methods.

## 2. Mathematics and implementation

Given exact complex rational A, epsilon >= 0, a rectangle B and a polynomial vector v(z), optionally in an exactly verified real orthogonal basis, set r(z)=(zI-A)v(z). A6 proves H <= epsilon^2 L with L>0, where H bounds ||r||^2 above and L bounds ||v||^2 below. Separate bounds can lose cancellation. A7 instead defines

    m(x,y) = epsilon^2 ||v(x+iy)||^2 - ||r(x+iy)||^2.

If m>0 throughout B, v cannot vanish there, and sigma_min(zI-A)<epsilon throughout B. Since the target is the closed pseudospectrum, this suffices for INSIDE. Strict positivity is deliberately sufficient rather than necessary. The previous A6 path remains available for weak inequalities. Orthogonal similarity preserves norms.

Compute the exact mixed coefficients of z^i conjugate(z)^j, expand to a real polynomial in x,y and check cancellation of the imaginary part. Map the root rectangle to a tensor Bernstein basis of degree m in each variable (m is twice the largest polynomial degree; <=16 for n<=8). For a monomial x^i on [l,h], coefficient k of its degree-d Bernstein form is

    T[k,i] = sum_{j=0}^{min(i,k)} C(i,j) C(k,j)/C(d,j) l^(i-j) (h-l)^j.

Transform in x and y separately. The Bernstein basis has nonnegative weights summing to one; positive coefficients imply strict positivity. Scale every coefficient by one positive common denominator; integer sign testing is exact. Use dyadic de Casteljau subdivision with integer sums, scaling each new row by 2^d, so no rounding is introduced. Cache root and child controls; center test rules out impossible strict positivity early. Direct complex polynomial / matrix evaluation checks the expansion separately from Bernstein conversion and subdivision. No formal proof of the Python implementation.

Adaptive map: enumerate both allowed axes for each UNKNOWN cell within depth, deduplicate by (rectangle,remaining depth), and stop on classified cells. A4 optimizer with pruned DP computes non-dominated (leaf count, unknown area) rows plus tie-break. The verifier traverses the full declared map, checks baseline with independent realification/Bareiss policy, verifies the A6 and coupled bank fallback and reconstructs exact leaf-count costs without child dominance pruning. Every reachable state must be present and no extra states admitted. Verify front, tree codes, selection indices and whole-envelope digest. Bank completeness is explicitly NOT_ASSERTED. Shared polynomial kernels mean the checker is not entirely independent. Semantic ID is scoped to the front, not the geometry of every alternative proof.

## 3. Benchmarks

24 rational instances, same epsilon/domain and identical depth=4, maximum leaves=16, optional known construction Householder hints in all compared routes. One triple per case; fresh math caches per mode; pinned CPU. Generation plus in-process verification measured, excludes worker startup. Separate nine alternating triples for companion-4. The first multi-family shell batch hit its overall deadline; remaining six cases ran individually or by family, completing all 24. No incomplete case was counted. All 72 certificates were generated and verified before recording their measurements; certificate digests checked against the saved files. See A7_MEASUREMENTS.json and raw JSONL.

| Route | Mean classified area | Median leaves | Median total time (ms) |
|---|---:|---:|---:|
| A6 fixed grid | 223/384 = 58.0729% | 16 | 113.38 |
| Adaptive A6 | 227/384 = 59.1146% | 7 | 942.55 |
| A7 coupled | 85/128 = 66.40625% | 8.5 | 1006.89 |

8/24 improve versus fixed grid, 6/24 versus adaptive A6; no loss of classified area in these 24 comparisons. 90 states with coupled proof method, 450 additional point visits checked by direct margin and real Gram PD. These point visits supplement, do not replace, exact region proofs. 3/24 fully classified versus 2/24 grid. Higher budget runner example companion-6: 20 leaves, 3/32 UNKNOWN, [261/8,36].

Nine repeated triples, companion-4, median (Q1–Q3) ms: grid 44.13 (43.53–45.65), adaptive A6 650.83 (646.21–661.44), coupled 818.65 (776.33–823.57). No general speedup claim. Adaptive full-map optimization is substantially more expensive than fixed grid; no Peak-RSS or process-tree resource measurement. Keep fixed-grid route for inexpensive coverage, adaptive route when fewer leaves or improved quality justify cost.

## 4. Verification and engineering boundaries

New tests: 20 methods; direct exact conversion checks (84 point evaluations), dyadic constant subdivision, 450 point visits on all coupled proof states, zero epsilon, claim/digest/selection mutations, rehashed missing/extra/duplicate map and wrong method/proof index/front/tree, bad candidate coefficient, runner. Combined A3–A7: 97 methods per mode. A6 manifest 72/72 unchanged. No double-counting repeated methods or point visits as separate tests. Full logs delivered. Existing proof kernel (poly_cert, coupled_bernstein) is trusted, not formally verified. Bank can be incomplete; policy replay only verifies declared bank. SHA-256 binds bytes but not origin. Fixed-grid and adaptive costs not directly equivalent in compute, only in maximum leaves and depth. No external signatures, R30 original source, Lean, native FLINT, Windows, hardware or production qualification.

## 5. Transfer and roadmap

Transfer candidates: Q-Forge/LiouScope/Forschungsengine: coupled polynomial margin certificates; IGAL: independent exact-cost Pareto replay; Validator Engine/SciForge: scoped receipt and red/green controls; GlobalArchiv/Mendoza: claim and bank binding; ARK: preserve original baseline and manifests. Adaptation only, no target repositories modified.

A8: prioritize cost-aware routing and hierarchical candidate reuse, automatic basis proposals with exact orthogonality replay, evaluate native FLINT under pinned dependency and exact differential tests; compare fixed-grid, adaptive and anytime modes with controlled compute budget and Peak-RSS. A9: formalize coupled-margin and Bernstein convex-hull lemma, qualify Lean toolchain and independent axiom-policy receipts. A10: consumer adapter and studio with explicit UNKNOWN, policy/budget and provenance. Original R30 integration remains blocked until exact original bytes become available. All gates stay HOLD.

## 6. External sources (consulted 13.12.2026)

- McConnell, Mehlhorn, Näher, Schweitzer (2011), Certifying algorithms, Computer Science Review 5(2), publisher landing page: https://www.sciencedirect.com/science/article/pii/S1574013710000560 (publisher DOI 10.1016/j.cosrev.2010.09.009). Separate candidate and checker, instance correctness rather than program correctness.
- Matrix methods for the tensorial Bernstein form: https://www.sciencedirect.com/science/article/abs/pii/S009630031830763X — tensorial Bernstein range bounds on subboxes.
- On the accurate basis conversion of univariate polynomials: https://link.springer.com/article/10.1007/s40324-025-00392-w — power-to-Bernstein conversion.
- On Stability of Parametrized Families of Polynomials and Matrices: https://onlinelibrary.wiley.com/doi/10.1155/2010/687951 — positivity enclosures and subdivision.

## 7. Final regression disposition

Normal Python: 58/58 (A3–A5) and 39/39 (A6–A7), separate runs. Optimized Python: 97/97 in one combined run. A fresh copied-directory combined normal run hit its outer deadline and is NOT counted as a pass. The delivered archive is checked against its manifest after fresh extraction; a full test rerun from the final ZIP is not claimed.
