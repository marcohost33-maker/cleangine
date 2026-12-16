"""A17g2 tests: mechanism model, frozen plan, coverage objective, study analysis.
Structural and exact checks; one real run through the delivered path."""
import copy, itertools, json, random, tempfile, unittest
from pathlib import Path
from fractions import Fraction as F
from unittest.mock import patch
import a9_search
import a17g_adaptive as G
import a17g2_design as Dn
import a17g2_coverage as C
import a17g2_study as St
from a9_partition import box_for
from cg_contract import Invalid, canonical, sha, parse
from test_a17c import synthetic, c

ROOT = Path(__file__).resolve().parent
DIGEST = '34594c6211a0293b247b6366a580c7f8ccaf1a093088e6f9c396dc6f72e9bc57'
ONE = F(1)


def kernel(claim, epochs, work):
    """The search kernel alone: chained epochs, no ledger. Returns (leaves, reported probes)."""
    cert = None; probes = []
    for _ in range(epochs):
        cert, rep = a9_search.generate(claim, work, cert); probes.append(rep['epoch_probes_reported'])
    return [(x['path'], x['proof']['tag']) for x in cert['leaves']], probes


def random_instance(rng, m, cells=8):
    """Random preorder, random monotone truth per cell, random partial knowledge."""
    rel = [[i == j or (i < j and rng.random() < 0.4) for j in range(m)] for i in range(m)]
    for k in range(m):
        for i in range(m):
            for j in range(m):
                if rel[i][k] and rel[k][j]: rel[i][j] = True
    inside = [0] * m; outside = [0] * m; truth = []
    for cell in range(cells):
        ins = {i for i in range(m) if rng.random() < 0.5}
        ins |= {j for i in ins for j in range(m) if rel[i][j]}
        truth.append(ins)
        for i in range(m):
            if rng.random() < 0.35:
                if i in ins: inside[i] |= 1 << cell
                else: outside[i] |= 1 << cell
    inst = C.instance([f'c{i}' for i in range(m)], rel, inside, outside, (1 << cells) - 1, F(1, 4))
    outcomes = [(sum(1 << n for n, t in enumerate(truth) if i in t), sum(1 << n for n, t in enumerate(truth) if i not in t))
                for i in range(m)]
    return inst, outcomes


def row(model, e, w, sig=None, width=None, status='COMPLETE', family='x', leaves=None):
    s = Dn.splits(e, w)
    return dict(family=family, model=model, epsilon='1/2', epochs=e, work=w, predicted_splits=s, status=status,
                reserved=G.S.budget(e, w), wall_ms=100.0 * e, cpu_ms=80.0 * e, claim_sha256='0' * 64,
                signature=sig or f'sig-{s}', width=str(width if width is not None else F(36, 1 + s)),
                interval=['0', str(width if width is not None else F(36, 1 + s))], leaves=leaves or 1 + s, saturated=False,
                certificate_digest='0' * 64)


def clean_rows(model='m'):
    return [row(model, e, w) for e, w in Dn.PROFILES]


class Design(unittest.TestCase):
    def test_preregistration_is_frozen(self):
        pre = Dn.preregistration()
        self.assertEqual(pre['digest'], DIGEST)
        self.assertEqual((ROOT / 'A17g2_PREREGISTRATION.json').read_bytes(), canonical(pre) + b'\n')
        body = {k: v for k, v in pre.items() if k != 'digest'}
        self.assertEqual(sha(b'CG-A17G2-PREREGISTRATION-V1\0' + canonical(body)), DIGEST)

    def test_splits_model(self):
        want = {(1, 9): 2, (1, 12): 2, (1, 17): 4, (1, 18): 4, (2, 9): 4, (2, 11): 4, (1, 21): 5, (1, 22): 5,
                (1, 24): 5, (2, 12): 5, (1, 33): 8, (1, 34): 8, (2, 17): 8, (1, 65): 16, (1, 66): 16, (2, 33): 16}
        self.assertEqual({p: Dn.splits(*p) for p in Dn.PROFILES}, want)
        self.assertEqual(Dn.splits(3, 9), 6); self.assertEqual(Dn.splits(1, 1), 0); self.assertEqual(Dn.splits(2, 3), 0)
        self.assertEqual(Dn.wasted_probes(2, 11), 5); self.assertEqual(Dn.wasted_probes(1, 17), 0)
        self.assertEqual(Dn.efficient(2, 9), (1, 17)); self.assertEqual(Dn.efficient(2, 33), (1, 65))
        self.assertIsNone(Dn.efficient(3, 129))
        for bad in ((0, 9), (4, 9), (1, 0), (1, 130), (True, 9), (1, 9.0)):
            self.assertRaises(Invalid, Dn.splits, *bad)
        self.assertEqual(list(Dn.groups()), [2, 4, 5, 8, 16])

    def test_equal_probes_unequal_splits(self):
        # The one registered pair with the same probe total and a different predicted depth.
        self.assertEqual(2 * 11, 1 * 22); self.assertNotEqual(Dn.splits(2, 11), Dn.splits(1, 22))
        # A single epoch is never predicted to be worse at equal probe total.
        for k in (2, 3):
            for w in range(1, Dn.MAX_WORK // k + 1):
                self.assertGreaterEqual(Dn.splits(1, k * w), Dn.splits(k, w))

    def test_single_epoch_reserves_less(self):
        for k in (2, 3):
            for w in range(5, 130, 7):
                e = Dn.efficient(k, w)
                if e is not None: self.assertTrue(Dn.dominates_reservation(e, (k, w)), (k, w))
        self.assertFalse(Dn.dominates_reservation((2, 9), (1, 17)))
        self.assertFalse(Dn.dominates_reservation((1, 17), (1, 17)))

    def test_kernel_follows_the_model(self):
        claim = Dn.family('diagonal')[0][1]; seen = {}
        for e, w in ((1, 9), (1, 12), (1, 17), (1, 18), (2, 9), (2, 11), (1, 21), (1, 22), (2, 12)):
            leaves, probes = kernel(claim, e, w)
            self.assertEqual(len(leaves), 1 + Dn.splits(e, w), (e, w))
            self.assertEqual(sum(probes), Dn.used_probes(e, w), (e, w))
            self.assertTrue(all(p <= w for p in probes))
            self.assertEqual(seen.setdefault(Dn.splits(e, w), leaves), leaves, (e, w))
        self.assertNotEqual(seen[4], seen[5])

    def test_families(self):
        digests = set()
        for name in Dn.TRAINING + (Dn.HELDOUT,):
            models = Dn.family(name); self.assertEqual(len(models), 5)
            for label, claim in models:
                q = parse(claim); self.assertEqual((q.depth, q.budget, q.eps), (6, 64, F(1, 2))); digests.add(sha(canonical(claim)))
        self.assertEqual(len(digests), 20)
        self.assertRaises(Invalid, Dn.family, 'grcar')
        self.assertNotIn(Dn.HELDOUT, Dn.TRAINING)

    def test_run_order(self):
        a = Dn.run_order('jordan-b1'); self.assertEqual(sorted(a), sorted(Dn.PROFILES)); self.assertEqual(a, Dn.run_order('jordan-b1'))
        self.assertNotEqual(a, Dn.run_order('jordan-b2'))

    def test_bootstrap(self):
        b = Dn.bootstrap([F(3)] * 4, resamples=200); self.assertEqual((b['estimate'], b['low'], b['high']), ('3', '3', '3'))
        x = [F(i) for i in (1, 2, 4, 8, 16)]; b = Dn.bootstrap(x, resamples=500)
        self.assertEqual(b, Dn.bootstrap(x, resamples=500)); self.assertEqual(b['estimate'], '31/5')
        self.assertLessEqual(F(b['low']), F(b['high'])); self.assertLessEqual(F(1), F(b['low'])); self.assertLessEqual(F(b['high']), F(16))
        self.assertNotEqual(b, Dn.bootstrap(x, resamples=500, seed=1))
        self.assertEqual(Dn.median([F(3), F(1), F(2), F(10)]), F(5, 2)); self.assertEqual(Dn.median([F(3), F(1), F(2)]), F(2))
        self.assertRaises(Invalid, Dn.bootstrap, []); self.assertRaises(Invalid, Dn.median, []); self.assertRaises(Invalid, Dn.mean, [])
        self.assertRaises(Invalid, Dn.width, ['2', '1']); self.assertEqual(Dn.width(['9/4', '27']), F(99, 4))


class Coverage(unittest.TestCase):
    def test_rev05_counterexample(self):
        # Rev05 report, figure 4: Jordan b=8, sources 1/4 and 3/4, candidates 3/8, 1/2, 5/8, 16x16 grid.
        inst, out, rate = C.jordan_series(F(8), [F(1, 4), F(3, 4)], [F(3, 8), F(1, 2), F(5, 8)]); u = inst['unit']
        self.assertEqual(u, F(9, 64))
        self.assertEqual([C.unknown(inst, i).bit_count() for i in range(3)], [124, 124, 124])
        self.assertEqual(C.proxy(inst, [1]) / u, 124); self.assertEqual(C.realized(inst, out, [1]) / u, 168)
        self.assertEqual(C.proxy(inst, [0, 1, 2]) / u, 372); self.assertEqual(C.realized(inst, out, [0, 1, 2]) / u, 252)
        # The width sum is no bound in either direction; f_1 of the full batch is the width sum.
        self.assertEqual(C.expected(inst, [0, 1, 2]), C.proxy(inst, [0, 1, 2]))
        self.assertGreater(C.expected(inst, [1]), C.proxy(inst, [1]))
        self.assertTrue(0 < rate < 1)

    def test_chain_of_five(self):
        rel = [[i <= j for j in range(5)] for i in range(5)]; ch = C.instance(list('abcde'), rel, [0] * 5, [0] * 5, 1, ONE)
        self.assertEqual(C.expected(ch, [2]), 3); self.assertEqual(C.expected(ch, [0]), F(5, 3))
        g, steps = C.greedy(ch, 2); self.assertEqual(g, [2, 0]); self.assertEqual(steps[-1]['value'], '11/3')
        self.assertEqual(C.exhaustive(ch, 2), (F(4), [1, 3]))
        self.assertEqual(C.expected(ch, range(5)), 5); self.assertEqual(C.expected(ch, []), 0)
        self.assertEqual(C.expected(ch, [2], F(1, 2)), F(3, 2))
        self.assertEqual(len(C.labelings(ch, tuple(range(5)))), 6)

    def test_additive_without_coupling(self):
        rng = random.Random(56); m = 5; rel = [[i == j for j in range(m)] for i in range(m)]
        ins = [rng.randrange(1 << 12) for _ in range(m)]; outs = [rng.randrange(1 << 12) & ~i for i in ins]
        inst = C.instance([f'c{i}' for i in range(m)], rel, ins, outs, (1 << 12) - 1, F(9, 4))
        for n in range(m + 1):
            for s in itertools.combinations(range(m), n): self.assertEqual(C.expected(inst, s), C.proxy(inst, s))
        self.assertEqual(C.greedy(inst, 3)[0], C.prefix(inst, 3))

    def test_monotone_submodular_and_greedy_bound(self):
        rng = random.Random(1978); checked = 0
        for _ in range(25):
            m = rng.randrange(2, 6); inst, _ = random_instance(rng, m)
            for rho in (ONE, F(1, 2), F(1, 3)):
                f = {s: C.expected(inst, s, rho) for n in range(m + 1) for s in itertools.combinations(range(m), n)}
                for s in f:
                    for x in range(m):
                        if x in s: continue
                        sx = tuple(sorted(s + (x,))); gain = f[sx] - f[s]; self.assertGreaterEqual(gain, 0)
                        for t in f:
                            if x not in t and set(s) <= set(t):
                                self.assertGreaterEqual(gain, f[tuple(sorted(t + (x,)))] - f[t]); checked += 1
                for k in (1, 2, 3):
                    g, _ = C.greedy(inst, k, rho); opt, best = C.exhaustive(inst, k, rho)
                    self.assertLessEqual(C.expected(inst, g, rho), opt)
                    # k greedy steps reach at least 1-(1-1/k)^k of the best k-set (>= 1-1/e), exact rational bound.
                    self.assertGreaterEqual(C.expected(inst, g, rho), (1 - (1 - F(1, k)) ** k) * opt)
        self.assertGreater(checked, 1000)

    def test_expectation_is_mean_of_realized(self):
        # One cell per monotone labeling: the realized total under ideal outcomes equals f_1 * (#labelings).
        rng = random.Random(7)
        for _ in range(10):
            m = rng.randrange(2, 6); base, _ = random_instance(rng, m, cells=1); rel = base['rel']
            empty = C.instance(base['ids'], rel, [0] * m, [0] * m, 1, ONE); labs = C.labelings(empty, tuple(range(m))); L = len(labs)
            inst = C.instance(base['ids'], rel, [0] * m, [0] * m, (1 << L) - 1, ONE)
            outcomes = [(sum(1 << n for n, lab in enumerate(labs) if i in lab), sum(1 << n for n, lab in enumerate(labs) if i not in lab)) for i in range(m)]
            for n in range(m + 1):
                for s in itertools.combinations(range(m), n): self.assertEqual(C.realized(inst, outcomes, s), C.expected(inst, s))

    def test_realized_is_monotone_and_bounded(self):
        rng = random.Random(3)
        for _ in range(20):
            m = rng.randrange(2, 6); inst, out = random_instance(rng, m); total = sum((C.width(inst, i) for i in range(m)), F(0))
            prev = F(0)
            for n in range(m + 1):
                v = C.realized(inst, out, range(n)); self.assertGreaterEqual(v, prev); self.assertLessEqual(v, total); prev = v
            self.assertEqual(C.realized(inst, out, range(m)), total)

    def test_engine_binding_matches_a17g(self):
        a = c('1/4'); b = c('3/4')
        records = [synthetic(a, {'0': 'INSIDE', '1': 'UNKNOWN'}, 'a'), synthetic(b, {'0': 'UNKNOWN', '12': 'OUTSIDE', '13': 'UNKNOWN'}, 'b')]
        cands = [dict(label=e, claim=c(e)) for e in ('3/8', '1/2', '5/8', '1/4', '7/8')]
        inst = C.from_records(records, cands); rows = G.evaluate(records, cands)
        for i, r in enumerate(rows):
            self.assertEqual(inst['ids'][i], r['claim_sha256']); self.assertEqual(C.width(inst, i), F(r['unknown']))
            self.assertEqual(inst['sampled'][i], r['already_sampled'])
            self.assertEqual([str(inst['inside'][i].bit_count() * inst['unit']), str((inst['full'].bit_count() - inst['outside'][i].bit_count()) * inst['unit'])], r['interval'])
        self.assertEqual(C.eligible(inst), [0, 1, 2, 4]); self.assertTrue(inst['rel'][0][1] and not inst['rel'][1][0])
        # A17g ranks by width only; the three bracketed candidates tie and the digest decides.
        self.assertEqual(len({C.width(inst, i) for i in (0, 1, 2)}), 1)
        self.assertEqual(inst['ids'][C.greedy(inst, 1)[0][0]], sha(canonical(c('1/2'))))
        plan = C.batch_plan(cands, C.greedy(inst, 2)[0], 1, 17)
        self.assertEqual(plan['total'], {k: 2 * v for k, v in G.S.budget(1, 17).items()}); self.assertEqual(len(plan['cases']), 2)
        self.assertRaises(Invalid, C.batch_plan, cands, [], 1, 17)
        self.assertRaises(Invalid, C.from_records, records, cands + [dict(label='dup', claim=c('1/2'))])
        other = c('1/2'); other['domain'] = ['-2', '3', '-3', '3']; self.assertRaises(Invalid, C.from_records, records, [dict(label='d', claim=other)])
        clash = [synthetic(a, {'': 'INSIDE'}, 'a'), synthetic(b, {'': 'OUTSIDE'}, 'b')]
        self.assertRaises(Invalid, C.from_records, clash, cands[:1])

    def test_guards(self):
        rel = [[True, True], [False, True]]; ok = lambda **kw: C.instance(**dict(dict(ids=['a', 'b'], rel=rel, inside=[0, 0], outside=[0, 0], full=3, unit=ONE), **kw))
        inst = ok()
        self.assertRaises(Invalid, ok, rel=[[True, True], [True, False]])                       # not reflexive
        self.assertRaises(Invalid, C.instance, ['a', 'b', 'c'], [[True, True, False], [False, True, True], [False, False, True]], [0] * 3, [0] * 3, 1, ONE)  # not transitive
        self.assertRaises(Invalid, ok, inside=[4, 0])                                            # outside the cell set
        self.assertRaises(Invalid, ok, inside=[1, 0], outside=[0, 1])                            # a<=b, a INSIDE, b OUTSIDE
        self.assertRaises(Invalid, ok, ids=['a', 'a']); self.assertRaises(Invalid, ok, unit=1); self.assertRaises(Invalid, ok, full=0)
        self.assertRaises(Invalid, ok, sampled=[True]); self.assertRaises(Invalid, ok, rel=[[1, 1], [0, 1]])
        self.assertRaises(Invalid, C.instance, [f'c{i}' for i in range(13)], [[i == j for j in range(13)] for i in range(13)], [0] * 13, [0] * 13, 1, ONE)
        for bad in (F(-1, 2), F(3, 2), 1, 0.5): self.assertRaises(Invalid, C.expected, inst, [0], bad)
        self.assertRaises(Invalid, C.expected, inst, [2]); self.assertRaises(Invalid, C.expected, inst, [True])
        self.assertRaises(Invalid, C.realized, inst, [(1, 0), (0, 1)], [0, 1])                    # contradictory outcomes
        self.assertRaises(Invalid, C.realized, inst, [(4, 0), (0, 0)], [0]); self.assertRaises(Invalid, C.realized, inst, [(0, 0)], [0])
        with patch.object(C, 'WORK_CAP', 7): self.assertRaises(Invalid, C.expected, inst, [0])
        closed = ok(inside=[1, 0], outside=[0, 2]); self.assertEqual((closed['inside'], closed['outside']), ([1, 1], [2, 2]))
        done = ok(sampled=[True, False]); self.assertEqual(C.eligible(done), [1]); self.assertEqual(C.expected(done, [0]), 0)

    def test_disk_geometry(self):
        d = (F(-1), F(1), F(-1), F(1)); full = 1 | 1 << 8 | 1 << 16 | 1 << 24
        self.assertEqual(C.disk_masks((F(0), F(0)), F(2), d, 1), (1, 0))                           # corners on the circle: closed
        self.assertEqual(C.disk_masks((F(0), F(0)), F(199, 100), d, 1), (0, 0))
        self.assertEqual(C.disk_masks((F(3), F(0)), F(4), d, 1), (0, 0))                           # touches at one point: not OUTSIDE
        self.assertEqual(C.disk_masks((F(3), F(0)), F(399, 100), d, 1), (0, 1))
        self.assertEqual(C.disk_masks((F(0), F(0)), F(2), d, 2), (full, 0))
        self.assertEqual(C.disk_masks((F(-1), F(-1)), F(1, 4), d, 2), (0, 1 << 8 | 1 << 16 | 1 << 24))   # index y*n+x
        self.assertEqual(C.disk_masks((F(-1), F(1)), F(1, 4), d, 2), (0, 1 | 1 << 8 | 1 << 24))          # y counts upwards
        self.assertEqual(C.jordan_radius2(F(1, 2), F(8)), F(17, 4)); self.assertEqual(C.jordan_radius2(F(1, 2), F(-8)), F(17, 4))
        self.assertRaises(Invalid, C.jordan_radius2, F(0), F(1)); self.assertRaises(Invalid, C.disk_masks, (F(0), F(0)), F(-1), d, 1)
        self.assertRaises(Invalid, C.jordan_series, F(8), [F(1, 4)], [F(1, 4)])

    def test_certified_cells_agree_with_exact_disk(self):
        # CG-F57 against the certified classifier: every certified cell of the Jordan model lies on
        # the correct side of the exact disk (soundness check of the reference geometry).
        claim = Dn.family('jordan')[3][1]; q = parse(claim); n = 64
        leaves, _ = kernel(claim, 1, 33); cells = [dict(box=list(map(str, box_for(q, p))), tag=t) for p, t in leaves]
        ins, outs = C.masks(q, cells, n); ein, eout = C.disk_masks((F(-1), F(0)), C.jordan_radius2(q.eps, F(8)), q.domain, n)
        self.assertEqual(ins & ~ein, 0); self.assertEqual(outs & ~eout, 0); self.assertGreater(outs.bit_count(), 0)


class Study(unittest.TestCase):
    def test_clean_rows_support_all(self):
        a = St.analyze(clean_rows('m1') + clean_rows('m2'))
        self.assertTrue(a['H1']['supported'] and a['H2']['supported'] and a['H3']['supported']); self.assertEqual(a['failures'], [])
        self.assertEqual(a['H5']['deviations'], []); self.assertTrue(a['H4']['reservation_single_epoch_dominates'])
        self.assertEqual((a['H4']['pairs'], a['H4']['models'], a['H4']['median_ratio']), (10, 2, 2.0)); self.assertTrue(a['H4']['supported'])
        self.assertEqual(a['D3_D4']['2x11']['wasted_probes'], 5)
        self.assertTrue(all(d['max_width_difference'] == '0' for d in a['D1']))
        r = St.decision_rule(clean_rows()); self.assertTrue(r['accepted']); self.assertEqual(r['compared'], 5)

    def test_analysis_reports_counterexamples(self):
        def changed(profile, **kw):
            rows = clean_rows()
            for r in rows:
                if (r['epochs'], r['work']) == profile: r.update(kw)
            return rows
        a = St.analyze(changed((2, 9), signature='other')); self.assertFalse(a['H1']['supported']); self.assertEqual(a['H1']['violations'][0]['splits'], 4)
        a = St.analyze(changed((2, 11), signature='other')); self.assertFalse(a['H2']['supported']); self.assertEqual(a['H2']['violations'][0]['result'], 'DIFFERENT')
        a = St.analyze(changed((1, 21), status='HOLD_FAILED')); self.assertEqual(a['H2']['violations'][0]['result'], 'NOT_COMPARABLE'); self.assertEqual(len(a['failures']), 1)
        a = St.analyze(changed((1, 65), width='30')); self.assertFalse(a['H3']['supported'])
        a = St.analyze(changed((1, 33), leaves=7, saturated=True)); self.assertEqual(len(a['H5']['deviations']), 1); self.assertTrue(a['H5']['all_deviations_saturated'])
        a = St.analyze(changed((1, 33), leaves=7)); self.assertFalse(a['H5']['all_deviations_saturated'])
        slow = clean_rows()
        for r in slow: r['wall_ms'] = 100.0
        self.assertFalse(St.analyze(slow)['H4']['supported'])
        verdict = lambda rows: [x['verdict'] for x in St.decision_rule(rows)['counterexamples']]
        self.assertEqual(verdict(changed((1, 17), signature='other')), ['PARTITION_DIFFERS'] * 2)
        self.assertEqual(verdict(changed((1, 65), status='HOLD_FAILED')), ['REPLACEMENT_FAILS'])
        self.assertEqual(verdict(changed((1, 33), reserved=dict(G.S.budget(1, 33), cpu_s=999))), ['RESERVES_MORE'])
        self.assertTrue(St.decision_rule(changed((2, 33), status='HOLD_FAILED'))['accepted'])
        self.assertFalse(St.decision_rule([])['accepted'])

    def test_checks(self):
        pred = {'1x9': '0', '1x17': '9'}; rows = [dict(profile='1x9', observed_width_reduction='0'), dict(profile='1x17', observed_width_reduction='9')]
        self.assertTrue(St.midpoint_check(rows, pred)['supported']); rows[1]['observed_width_reduction'] = '0'
        self.assertFalse(St.midpoint_check(rows, pred)['supported']); self.assertFalse(St.midpoint_check([], pred)['supported'])
        self.assertFalse(St.midpoint_check([dict(profile='1x9', status='HOLD_FAILED')], pred)['supported'])
        series = St.coverage_exact(); self.assertEqual(len(series), 5); self.assertEqual([len(s['rows']) for s in series], [3] * 5)
        chk = St.coverage_check(series); self.assertEqual(chk['cells'], 15)
        worse = copy.deepcopy(series); worse[0]['rows'][0]['realized_greedy'] = '0'
        bad = St.coverage_check(worse); self.assertFalse(bad['supported']); self.assertEqual(bad['below_average'][0]['k'], 1)
        self.assertFalse(St.coverage_check([])['supported'])
        self.assertEqual(St.signature([dict(box=['0', '1', '0', '1'], tag='INSIDE', path='0'), dict(box=['1', '2', '0', '1'], tag='UNKNOWN', path='1')]),
                         St.signature([dict(box=['1', '2', '0', '1'], tag='UNKNOWN', path='x'), dict(box=['0', '1', '0', '1'], tag='INSIDE', path='y')]))

    def test_phase_runs_once(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []; make = lambda: calls.append(1) or dict(v=len(calls))
            self.assertEqual(St.phase(Path(d), 'p', make), dict(v=1)); self.assertEqual(St.phase(Path(d), 'p', make), dict(v=1)); self.assertEqual(calls, [1])

    def test_real_run_through_delivered_path(self):
        label, claim = Dn.family('diagonal')[0]; r = St.measure(label, claim, '1/2', 1, 9, 'diagonal', keep_cells=True)
        self.assertEqual((r['status'], r['interval'], r['leaves'], r['saturated']), ('COMPLETE', ['0', '18'], 3, False))
        self.assertEqual(r['reserved'], G.S.budget(1, 9)); self.assertEqual(r['signature'], St.signature(r['cells']))
        leaves, _ = kernel(dict(claim, epsilon='1/2'), 1, 9); q = parse(claim)
        self.assertEqual(sorted((x['box'], x['tag']) for x in r['cells']), sorted((list(map(str, box_for(q, p))), t) for p, t in leaves))

    def test_shipped_measurements_are_consistent(self):
        m = json.loads((ROOT / 'A17g2_MEASUREMENTS.json').read_text())
        self.assertEqual((m['schema'], m['release'], m['preregistration_digest']), (St.SCHEMA, 'HOLD', DIGEST))
        self.assertEqual(m['code'], {n: sha((ROOT / n).read_bytes()) for n in m['code']})
        for part in ('training', 'heldout'):
            self.assertEqual({(r['model'], r['epochs'], r['work']) for r in m[part]['rows']},
                             {(label, e, w) for f in ((Dn.HELDOUT,) if part == 'heldout' else Dn.TRAINING) for label, _ in Dn.family(f) for e, w in Dn.PROFILES})
            for r in m[part]['rows']: self.assertEqual(r['reserved'], G.S.budget(r['epochs'], r['work']))
        norm = lambda x: json.loads(json.dumps(x))
        self.assertEqual(m['training']['frozen_digest'], sha(canonical(m['training']['analysis'])))
        self.assertEqual(m['heldout']['decision_rule'], norm(St.decision_rule(m['heldout']['rows'])))
        for part in ('training', 'heldout'):
            a = norm(St.analyze(m[part]['rows']))
            for k in ('H1', 'H2', 'H3', 'H5', 'D1', 'failures', 'runs', 'complete'): self.assertEqual(m[part]['analysis'][k], a[k], (part, k))
        self.assertEqual(m['midpoint']['check'], norm(St.midpoint_check(m['midpoint']['rows'], Dn.preregistration()['midpoint_repeat']['prediction'])))
        self.assertEqual(m['coverage']['exact'], norm(St.coverage_exact()))
        for level in ('exact', 'engine'):
            self.assertEqual(m['coverage']['H6a' if level == 'exact' else 'H6b'], norm(St.coverage_check(m['coverage'][level])))

    def test_posthoc_is_labelled_and_reproducible(self):
        import a17g2_posthoc as P
        p = json.loads((ROOT / 'A17g2_POSTHOC.json').read_text()); m = json.loads((ROOT / 'A17g2_MEASUREMENTS.json').read_text())
        self.assertEqual((p['status'], p['release']), ('EXPLORATORY_POST_HOC_NOT_REGISTERED', 'HOLD'))
        self.assertEqual(p['kernel_reproduces_registered_rows'], dict(rows=30, identical=30))
        label, claim = Dn.family('diagonal')[0]; inst, outcomes = P.series(claim, 33)
        shipped = [s for s in p['series'] if s['model'] == label and s['work'] == 33][0]
        self.assertEqual(shipped['candidates'], P.describe(inst, outcomes))
        registered = [s for s in m['coverage']['engine'] if s['model'] == label][0]['rows']
        self.assertEqual([r['realized_greedy'] for r in C.comparison(inst, outcomes, St.BATCH_SIZES)], [r['realized_greedy'] for r in registered])



if __name__ == '__main__': unittest.main()
