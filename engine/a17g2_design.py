"""A17g2: pre-registered profile study -- design, mechanism model and exact analysis.

Analysis only. No new solver, no new ledger, no authorization. RELEASE HOLD.

Mechanism model (read from a9_search.generate, then tested, not assumed):
a split attempt classifies both axis splits of the largest UNKNOWN leaf, i.e. four
new boxes = four probes. A fresh epoch spends one probe on the root first; a resumed
epoch does not. The probe cache lives for one epoch only. Hence the number of
completed split attempts of a profile (epochs x work) on a fresh case is at most

    splits(k, w) = floor((w - 1) / 4) + (k - 1) * floor(w / 4)            (CG-F55)

and fewer only if the leaf budget, the depth limit or the supply of UNKNOWN leaves
ends the search earlier (saturation). The study tests whether the final partition
of a model depends on the profile through this number alone.
"""
from fractions import Fraction as F
import copy, random
import a17c_sweep as S
import families
from cg_contract import canonical, sha, need, integer, parse, area

SCHEMA = 'cg-a17g2-preregistration-v1'
SEED = 20261214
RESAMPLES = 10000
MAX_WORK = 129          # a17c_sweep.budget accepts work 1..129
PROBES_PER_SPLIT = 4

# (epochs, work). Groups of equal predicted split count are the equal-work controls
# that the A17g pilot lacked (Rev05 report, chapter 8). 2x11 against 1x22 is the one
# pair with EQUAL probes and UNEQUAL predicted splits.
PROFILES = ((1, 9), (1, 12), (1, 17), (1, 18), (2, 9), (2, 11), (1, 21), (1, 22), (1, 24),
            (2, 12), (1, 33), (1, 34), (2, 17), (1, 65), (1, 66), (2, 33))
TRAINING = ('jordan', 'diagonal', 'companion')
HELDOUT = 'hatano_nelson'


def splits(epochs, work):
    integer(epochs, 1, 3); integer(work, 1, MAX_WORK)
    return (work - 1) // PROBES_PER_SPLIT + (epochs - 1) * (work // PROBES_PER_SPLIT)


def used_probes(epochs, work):
    """Probes the generator can spend under the mechanism model (root + 4 per split)."""
    return 1 + PROBES_PER_SPLIT * splits(epochs, work)


def wasted_probes(epochs, work):
    return epochs * work - used_probes(epochs, work)


def efficient(epochs, work):
    """Single-epoch profile with the same predicted split count, or None above the work cap."""
    w = used_probes(epochs, work)
    return (1, w) if w <= MAX_WORK else None


def dominates_reservation(a, b):
    """True if profile a reserves no more than b in every field and less in at least one."""
    x = S.budget(*a); y = S.budget(*b)
    return all(x[k] <= y[k] for k in S.FIELDS) and any(x[k] < y[k] for k in S.FIELDS)


def groups(profiles=PROFILES):
    out = {}
    for p in profiles:
        out.setdefault(splits(*p), []).append(p)
    return dict(sorted(out.items()))


def _claim(matrix):
    o = dict(schema='cg-a3-claim-v1', matrix=matrix, domain=['-3', '3', '-3', '3'], epsilon='1/2',
             depth=6, budget=64, target_unknown='1/3')
    parse(o)
    return o


def _cell(x):
    x = x if isinstance(x, tuple) else (x, 0)
    return [str(F(x[0])), str(F(x[1]))]


def family(name):
    """Five explicit exact models per family; same domain, epsilon, depth and leaf budget."""
    if name == 'jordan':
        return [(f'jordan-b{b}', _claim([[_cell(-1), _cell(b)], [_cell(0), _cell(-1)]])) for b in (1, 2, 4, 8, 16)]
    if name == 'diagonal':
        pairs = ((-1, -1), (-2, 1), (0, 0), ((-1, 1), (-1, -1)), (F(-5, 2), F(3, 2)))
        return [(f'diagonal-{i + 1}', _claim([[_cell(p), _cell(0)], [_cell(0), _cell(q)]]))
                for i, (p, q) in enumerate(pairs)]
    if name in ('companion', 'hatano_nelson'):
        sizes = (3, 4, 5, 6, 7) if name == 'companion' else (3, 4, 5, 6, 8)
        return [(f'{name}-{n}', _claim(copy.deepcopy(families.make(name, n)['claim']['matrix']))) for n in sizes]
    need(False, 'FAMILY')


def run_order(model_label, profiles=PROFILES):
    """Seeded shuffle per model, so that timing is not confounded with a fixed order."""
    order = list(profiles)
    random.Random(f'{SEED}:{model_label}').shuffle(order)
    return order


def width(interval):
    lo, hi = map(F, interval)
    need(0 <= lo <= hi, 'INTERVAL')
    return hi - lo


def mean(xs):
    xs = list(xs); need(xs, 'EMPTY_SAMPLE')
    return sum(xs, F(0)) / len(xs)


def median(xs):
    xs = sorted(xs); need(xs, 'EMPTY_SAMPLE'); n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def bootstrap(xs, stat=mean, seed=SEED, resamples=RESAMPLES):
    """Percentile 95 % interval of `stat` over resampled units. Exact rationals, seeded."""
    xs = list(xs); need(xs, 'EMPTY_SAMPLE'); rng = random.Random(seed); n = len(xs)
    values = sorted(stat([xs[rng.randrange(n)] for _ in range(n)]) for _ in range(resamples))
    return dict(estimate=str(stat(xs)), low=str(values[(resamples * 25) // 1000]),
                high=str(values[(resamples * 975 + 999) // 1000 - 1]), units=n, resamples=resamples, seed=seed)


def preregistration():
    """The frozen plan. Its canonical digest is recorded before any confirmatory run."""
    doc = dict(
        schema=SCHEMA, stage='A17g2', date='2026-12-14', release='HOLD',
        question='Does the result of a fresh case depend on the profile (epochs x work) only through the '
                 'predicted number of completed split attempts, and what does a profile reserve and consume?',
        disclosure=[
            'Before this registration an exploratory probe ran 4 preset models (diagonal -I, jordan b=8, '
            'companion-4, companion-6) under 8 profiles (1x9, 1x17, 1x18, 2x9, 1x33, 1x34, 2x17, 1x65). '
            'It reproduced the 12 intervals of the A17g pilot and showed equal intervals for 1x18/2x9 and '
            '1x34/2x17. The hypotheses below were formed after that probe and after reading a9_search.py.',
            'Four training models coincide with probed presets (jordan-b8, diagonal-1, companion-4, '
            'companion-6). Their results are replication, not independent confirmation.',
            'While preparing the runner, jordan-b8 was run once more with profile 2x9 to read the record '
            'layout (interval [0;27], as in the probe).',
            'No model of the held-out family was run or inspected before the training analysis is frozen.',
        ],
        fixed=dict(domain=['-3', '3', '-3', '3'], epsilon='1/2', depth=6, leaf_budget=64, runs_per_cell=1,
                   path='new A17d workspace per run; reserve, A17f start/step/finalize; read back with '
                        'A17g strict_records'),
        mechanism_model='splits(k,w)=floor((w-1)/4)+(k-1)*floor(w/4); used_probes=1+4*splits',
        profiles=[dict(epochs=e, work=w, predicted_splits=splits(e, w), wasted_probes=wasted_probes(e, w),
                       reservation=S.budget(e, w)) for e, w in PROFILES],
        equal_split_groups={str(k): [f'{e}x{w}' for e, w in v] for k, v in groups().items()},
        families=dict(training=list(TRAINING), heldout=HELDOUT,
                      models={n: [dict(label=l, claim_sha256=sha(canonical(c))) for l, c in family(n)]
                              for n in TRAINING + (HELDOUT,)}),
        hypotheses=dict(
            H1='Split-count sufficiency: for every model, all completed profiles with equal predicted splits '
               'return the same partition (same cells and tags), hence the same interval. Falsified by one '
               'model with two different partitions inside one group.',
            H2='Epochs matter only through rounding: 2x11 (predicted 4 splits) equals 1x17, and 1x22 '
               '(predicted 5 splits) equals 1x21, for every model. Falsified by one deviating model.',
            H3='Monotonicity: for every model the width U-L is non-increasing in predicted splits. '
               'Falsified by one increase.',
            H4='Reservation against consumption: at equal predicted splits a two-epoch profile reserves more '
               'CPU, wall time and arithmetic than its single-epoch counterpart (exact), and consumes more '
               'measured wall time. Pairs per model: 2x9/1x17, 2x11/1x17, 2x12/1x21, 2x17/1x33, 2x33/1x65. '
               'Statistic: median of the paired ratios two-epoch/one-epoch; cluster bootstrap over models. '
               'Falsified if the 95 % interval contains 1 or lies below it.',
            H5='Leaf count: completed runs have 1+splits leaves unless saturated (no UNKNOWN leaf above the '
               'depth limit is left). Deviations are reported per run; this is a descriptive check.',
        ),
        decision_rule=dict(
            R='Replace a profile k x w with k>1 by the single-epoch profile 1 x (1+4*splits(k,w)) whenever '
              'that work value is <= 129; among single-epoch profiles keep only work = 1 (mod 4).',
            accept='On the held-out family: for all five models and all three two-epoch profiles in the '
                   'design that have a single-epoch counterpart of equal predicted splits (2x9, 2x17, 2x33; '
                   '2x12 and 2x11 are checked against 1x21 and 1x17), the replacement completes, returns '
                   'the identical partition and reserves no more in any of the four fields.',
            reject='Any held-out model where the replacement fails while the original completes, or where '
                   'the partitions differ. The counterexample is reported and the rule is restricted.',
        ),
        effect_sizes=[
            'D1: width difference at equal predicted splits (expected exactly 0), per model.',
            'D2: normalized width u=(U-L)/|D| per predicted split count; per family mean with percentile '
            'bootstrap 95 % interval over models.',
            'D3: measured wall-time ratio two-epoch/one-epoch at equal predicted splits; median of paired '
            'ratios with percentile cluster bootstrap 95 % interval over models.',
            'D4: wasted probes = epochs*work - (1+4*splits), exact per profile.',
        ],
        statistics=dict(bootstrap='percentile, models resampled with replacement', resamples=RESAMPLES,
                        seed=SEED, arithmetic='exact rationals for intervals; timings are measurements',
                        order='per model a seeded shuffle of the profiles; training families first, analysis '
                              'frozen with digest, then the held-out family, then midpoint and coverage runs',
                        failures='a run that does not complete is recorded with its status and kept in the '
                                 'tables; it is never repeated or replaced'),
        midpoint_repeat=dict(
            source='diagonal -I, epsilon 1/4 and 3/4, profile 1x9 (the documented A17g adaptive case)',
            candidate='midpoint epsilon 1/2 proposed by a17g_adaptive.decide; one new workspace per profile, '
                      'created by a17g_adaptive.initialize, compared by a17g_adaptive.compare_rounds',
            profiles=['1x9', '1x17', '1x33', '1x65'],
            prediction={'1x9': '0', '1x17': '9', '1x33': '27/2', '1x65': '117/8'},
            note='Observed width reduction of the midpoint candidate. The values follow from the exploratory '
                 'probe of the same model at epsilon 1/2 (widths 18, 9, 9/2, 27/8) if the OUTSIDE regions nest. '
                 'Falsified per profile by any other value.',
        ),
        coverage_comparison=dict(
            objective='f_rho(S): expected resolved area summed over all candidates. Per cell the unknown '
                      'candidates carry a uniform prior over labelings that are monotone in the proven '
                      'inclusion order; a sampled candidate resolves a cell with probability rho and then '
                      'transfers INSIDE to proven supersets and OUTSIDE to proven subsets. rho=1 is primary.',
            known_before_run='f_rho is monotone submodular, so greedy has the (1-1/e) guarantee against the '
                             'model optimum; it is not optimal: on a chain of five fully unknown candidates '
                             'greedy reaches 11/3 for two samples, the optimum is 4 (second and fourth).',
            candidates=['5/16', '3/8', '1/2', '5/8', '11/16'], sources=['1/4', '3/4'], batch_sizes=[1, 2, 3],
            level_a='exact geometry: jordan family (five models), closed disk radius^2 = eps^2 + eps*|b|, '
                    'ideal classifier on the dyadic 16x16 grid (a cell is INSIDE if it lies in the disk, '
                    'OUTSIDE if it is disjoint from it, else UNKNOWN). No engine run.',
            level_b='engine: all 20 models (training and held-out, run after the held-out profile runs), '
                    'sources and all five candidates computed once with profile 1x33; realized reductions of '
                    'every subset follow from the stored records by the A17g transfer rule.',
            reference='The A17g rule ranks by width; all five candidates are bracketed by the same sources '
                      'and tie, so its choice is decided by the digest tie-break. Reference value: the mean '
                      'realized reduction over all subsets of size k (tie-class average). The digest-ordered '
                      'prefix and the best subset (oracle) are reported as well.',
            H6='For every series and k in {1,2,3}: realized reduction of the greedy batch (rho=1, ties by '
               'claim digest) >= tie-class average of the width rule; strictly greater in at least one '
               '(series, k) per level. Evaluated separately for level a (H6a) and level b (H6b). '
               'Falsified by one (series, k) below the average.',
            D5='Calibration, descriptive: width sum, f_1(S) and f_rho(S) with the plug-in rate rho = mean '
               'resolved domain fraction of the two sources, each against the realized reduction.',
        ),
        limits=['one run per cell; timings are single measurements on one shared host',
                'synthetic benchmark matrices; no statement about other models, domains or epsilon values',
                'the mechanism model describes a9_search.py as shipped in A17g, not an optimal search',
                'no authorization, no change to the A17g decision path'],
    )
    doc['digest'] = sha(b'CG-A17G2-PREREGISTRATION-V1\0' + canonical(doc))
    return doc
