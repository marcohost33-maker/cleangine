"""A17g2b tests: analytic oracle, independent nested-set enclosure, measurement contract, study.
Exact checks, cross-implementation checks, mutation checks and real runs through the delivered path."""
import copy, json, math, random, secrets, sys, tempfile, unittest
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch
import a17g_adaptive as G
import a17g2_coverage as C
import a17g2_design as Dn
import a17g2_study as St
import a17g2b_enclosure as En
import a17g2b_measure as M
import a17g2b_oracle as O
import a17g2b_study as S2
from cg_contract import Invalid, sha, parse

ROOT = Path(__file__).resolve().parent
DOMAIN = ['-3', '3', '-3', '3']


def claim(matrix, eps='1/2', domain=DOMAIN):
    return dict(schema='cg-a3-claim-v1', matrix=matrix, domain=list(domain), epsilon=eps, depth=6, budget=64, target_unknown='0')


def diag(*values):
    n = len(values)
    return claim([[values[i] if i == j else ['0', '0'] for j in range(n)] for i in range(n)])


def at(c, eps):
    c = dict(c); c['epsilon'] = eps; return c


def grid_cells(n, tags, domain=DOMAIN):
    """Uniform n x n engine-style cells, tags given by a function of (i, j)."""
    x0, x1, y0, y1 = map(F, domain); dx = (x1 - x0) / n; dy = (y1 - y0) / n
    return [dict(box=[str(x0 + i * dx), str(x0 + (i + 1) * dx), str(y0 + j * dy), str(y0 + (j + 1) * dy)], tag=tags(i, j))
            for j in range(n) for i in range(n)]


def raises(test, code, f, *a, **k):
    """f must raise Invalid(code). Any other exception is a test failure, not a test error, so a
    removed guard is reported as a broken assertion (discrimination runs read the kind)."""
    try: f(*a, **k)
    except Invalid as e: test.assertEqual(str(e), code); return
    except Exception as e: test.fail(f'{code} expected, got {type(e).__name__}: {e}')
    test.fail(f'{code} expected, nothing raised')


class Oracle(unittest.TestCase):
    def test_model_recognition(self):
        fam = dict(Dn.family('diagonal') + Dn.family('jordan'))
        self.assertEqual(O.disks(at(fam['diagonal-1'], '1/2')), ((F(-1), F(0), F(1, 4)),))          # repeated eigenvalue, one disk
        self.assertEqual(len(O.disks(fam['diagonal-2'])), 2)
        self.assertEqual(O.disks(at(fam['jordan-b8'], '1/2')), ((F(-1), F(0), F(17, 4)),))         # CG-F57: 1/4 + 8/2
        for label, c in Dn.family('companion') + Dn.family('hatano_nelson'): self.assertIsNone(O.disks(c), label)
        self.assertIsNone(O.disks(claim([[['-1', '0'], ['8', '1']], [['0', '0'], ['-1', '0']]])))   # complex b
        self.assertIsNone(O.disks(claim([[['-1', '0'], ['8', '0']], [['1', '0'], ['-1', '0']]])))   # not triangular
        self.assertIsNone(O.disks(claim([[['-1', '0'], ['8', '0']], [['0', '0'], ['-2', '0']]])))   # unequal diagonal
        raises(self, 'ORACLE_EPSILON', O.disks, at(fam['diagonal-1'], '0'))

    def test_disjoint_union_is_exact(self):
        self.assertTrue(O.disjoint_union(((F(0), F(0), F(1)), (F(2), F(0), F(1)))))                  # touching
        self.assertFalse(O.disjoint_union(((F(0), F(0), F(1)), (F(2), F(0), F(1) + F(1, 10 ** 30)))))
        self.assertTrue(O.disjoint_union(((F(0), F(0), F(1)), (F(3), F(4), F(16)))))                 # d = 5 = 1 + 4
        self.assertFalse(O.disjoint_union(((F(0), F(0), F(1)), (F(3), F(4), F(16) + F(1, 10 ** 30)))))

    def test_classify_agrees_with_a17g2_disk_masks(self):
        # Two implementations of the same closed-disk classifier, written separately (CG-F57 and CG-F61).
        rng = random.Random(61); dom = tuple(map(F, DOMAIN)); checked = 0; seen = set()
        for _ in range(30):
            cx, cy = F(rng.randrange(-12, 13), 4), F(rng.randrange(-12, 13), 4); r2 = F(rng.randrange(1, 80), 16); n = rng.choice((4, 8, 16))
            ins, out = C.disk_masks((cx, cy), r2, dom, n); dx = (dom[1] - dom[0]) / n
            for y in range(n):
                for x in range(n):
                    box = (dom[0] + x * dx, dom[0] + (x + 1) * dx, dom[2] + y * dx, dom[2] + (y + 1) * dx); k = O.classify(box, ((cx, cy, r2),))
                    bit = 1 << (8 * (y * n + x))              # one byte per cell, index y*n+x
                    self.assertEqual(k == 'INSIDE', bool(ins & bit)); self.assertEqual(k == 'OUTSIDE', bool(out & bit))
                    self.assertIn(k, ('INSIDE', 'OUTSIDE', 'TOUCH', 'CROSSING')); checked += 1; seen.add(k)
        self.assertEqual((checked, seen), (2784, {'INSIDE', 'OUTSIDE', 'TOUCH', 'CROSSING'}))

    def test_classify_classes(self):
        d = ((F(0), F(0), F(1)),)
        self.assertEqual(O.classify((F(-1, 2), F(1, 2), F(-1, 2), F(1, 2)), d), 'INSIDE')
        self.assertEqual(O.classify((F(1), F(2), F(-1, 2), F(1, 2)), d), 'TOUCH')        # tangent at (1, 0)
        self.assertEqual(O.classify((F(1), F(2), F(1), F(2)), d), 'OUTSIDE')              # corner (1, 1) outside
        self.assertEqual(O.classify((F(1, 2), F(2), F(-1, 2), F(1, 2)), d), 'CROSSING')
        # Overlapping disks: every corner in the union, no disk holds the box. The oracle does not decide.
        two = ((F(-1), F(0), F(2)), (F(1), F(0), F(2)))
        self.assertEqual(O.classify((F(-1, 2), F(1, 2), F(-1, 2), F(1, 2)), two), 'UNRESOLVED')
        self.assertEqual(O.classify((F(-1, 2), F(5, 2), F(-1, 2), F(1, 2)), two), 'CROSSING')
        raises(self, 'ORACLE_BOX', O.classify, (F(1), F(1), F(0), F(1)), d)
        raises(self, 'ORACLE_BOX', O.classify, (0, 1, 0, 1), d)

    def test_audit_finds_every_mutation(self):
        c = at(dict(Dn.family('jordan'))['jordan-b8'], '1/2'); ideal = O.ideal_cells(c, 3)
        a = O.audit(c, ideal)
        self.assertEqual((a['violations'], a['boundary_contacts'], a['inside_unconfirmed']), ([], [], []))
        self.assertEqual(a['interval'], a['ideal_interval']); self.assertEqual(a['area']['verdict'], 'CONTAINED')
        ds = O.disks(c); kinds = [O.classify(tuple(map(F, x['box'])), ds) for x in ideal]
        for target, kind in (('INSIDE', 'CROSSING'), ('OUTSIDE', 'CROSSING'), ('OUTSIDE', 'INSIDE'), ('INSIDE', 'OUTSIDE')):
            i = kinds.index(kind); bad = copy.deepcopy(ideal); bad[i]['tag'] = target
            v = O.audit(c, bad)['violations']; self.assertEqual([(x['index'], x['tag'], x['oracle']) for x in v], [(i, target, kind)])
        # A box tangent to the disk and tagged OUTSIDE is a contact of measure zero, not a violation.
        touch = diag(['-1', '0'], ['-1', '0'])          # disk(-1, 1/2)
        cells = [dict(box=['-3', '-3/2', '-3', '3'], tag='UNKNOWN'), dict(box=['-3/2', '-1/2', '-3', '3'], tag='UNKNOWN'),
                 dict(box=['-1/2', '3', '-3', '3'], tag='OUTSIDE')]
        a = O.audit(touch, cells); self.assertEqual((len(a['violations']), [x['index'] for x in a['boundary_contacts']]), (0, [2]))
        self.assertEqual((a['unknown_by_oracle']['CROSSING'], a['unknown_by_oracle']['TOUCH']), ('6', '9'))
        self.assertEqual((a['interval'], a['ideal_interval']), (['0', '15'], ['0', '36']))     # TOUCH is never OUTSIDE in the ideal
        raises(self, 'ENCLOSURE_GAP', O.audit, c, ideal[1:])
        raises(self, 'ORACLE_MODEL_NOT_COVERED', O.audit, Dn.family('companion')[0][1], ideal)

    def test_rigorous_enclosures(self):
        lo, hi = O.pi_bounds(); self.assertTrue(lo < hi and hi - lo < F(1, 2 ** 180)); self.assertLess(abs(float(lo) - math.pi), 1e-15)
        self.assertLess(lo, F(355, 113)); self.assertGreater(hi, F(333, 106))                      # pi lies between these
        for x in (F(0), F(1, 4), F(1, 2), F(1), F(3), F(17, 5), F(239)):
            a, b = O.atan_bounds(x, x); self.assertTrue(a <= b and b - a < F(1, 2 ** 180), x); self.assertLess(abs(float(a) - math.atan(x)), 1e-15)
        self.assertEqual(O.sqrt_bounds(F(9, 4)), (F(3, 2), F(3, 2)))
        lo, hi = O.sqrt_bounds(F(2)); self.assertTrue(lo * lo < 2 < hi * hi and hi - lo == F(1, 2 ** 200))
        # CG-F08: A = [[-1, 8], [0, -1]], eps = 1/2, D = [-3, 3]^2: 17*pi/4 - 17*atan(1/4)/4 + 1 and the excluded cap.
        lo, hi = O.area_bounds(at(dict(Dn.family('jordan'))['jordan-b8'], '1/2'))
        self.assertTrue(hi - lo < F(1, 2 ** 180)); self.assertEqual(O._dec(lo, 12), '13.310609459467'); self.assertEqual(O._dec(hi, 12), '13.310609459467')
        clo, chi = O.cap_bounds(F(2), F(17, 4)); self.assertEqual(O._dec(clo, 12), '0.041159318289')
        self.assertTrue(clo <= chi and chi - clo < F(1, 2 ** 180))
        # R6 reference: A = -I, eps = 1/2, area pi/4 (here enclosed to 2^-190, the R6 test used 3/4 < pi/4 < 11/14).
        lo, hi = O.area_bounds(diag(['-1', '0'], ['-1', '0'])); self.assertTrue(lo <= hi and lo > F(3, 4) and hi < F(11, 14) and hi - lo < F(1, 2 ** 180))
        self.assertEqual((lo * 4, hi * 4), O.pi_bounds())
        for bad in ((O.sqrt_bounds, F(-1)), (O.atan_bounds, F(1), F(0)), (O.atan_bounds, F(-1), F(0)), (O.cap_bounds, F(2), F(4))):
            self.assertRaises(Invalid, *bad)

    def test_unsupported_geometry_fails_closed(self):
        j16 = dict(Dn.family('jordan'))['jordan-b16']
        self.assertIsNone(O.area_bounds(at(j16, '3/4')))                         # crosses two edges of the domain
        self.assertEqual(O.containment(at(j16, '3/4'), F(0), F(36))['verdict'], 'NOT_SUPPORTED')
        self.assertIsNone(O.area_bounds(diag(['0', '0'], ['1/2', '0'])))            # overlapping disks
        self.assertIsNone(O.area_bounds(Dn.family('companion')[0][1]))
        raises(self, 'ORACLE_MODEL_NOT_COVERED', O.ideal_cells, Dn.family('companion')[0][1], 2)
        self.assertEqual(O.area_bounds(at(diag(['9', '0'], ['-1', '0']), '1/2')), O.area_bounds(diag(['-1', '0'])))   # disk outside D adds 0
        self.assertIsNone(O.area_bounds(at(diag(['0', '0']), '9')))               # covers D, crosses four edges: not handled

    def test_containment_verdicts(self):
        c = diag(['-1', '0'], ['-1', '0'])
        self.assertEqual(O.containment(c, F(0), F(18))['verdict'], 'CONTAINED')
        self.assertEqual(O.containment(c, F(3, 4), F(11, 14))['verdict'], 'CONTAINED')
        self.assertEqual(O.containment(c, F(11, 14), F(18))['verdict'], 'VIOLATED')
        self.assertEqual(O.containment(c, F(0), F(3, 4))['verdict'], 'VIOLATED')
        self.assertEqual(O.containment(c, F(0), O.pi_bounds()[0] / 4)['verdict'], 'UNDECIDED')

    def test_ideal_refinement_is_nested_and_sound(self):
        c = diag(['-1', '0'], ['-1', '0']); lo, hi = O.area_bounds(c); prev = (F(0), F(36))
        for depth in range(0, 7):
            a = O.audit(c, O.ideal_cells(c, depth)); L, U = map(F, a['interval'])
            self.assertTrue(prev[0] <= L <= lo <= hi <= U <= prev[1], depth); prev = (L, U)
        self.assertEqual(prev, (F(315, 512), F(513, 512)))     # equals the R6 combined depth-6 interval
        raises(self, 'ORACLE_DEPTH', O.ideal_cells, c, 7)


def quadtree(rng, box, depth):
    if depth == 0 or rng.random() < 0.3: return [box]
    x0, x1, y0, y1 = box; xm = (x0 + x1) / 2; ym = (y0 + y1) / 2
    return [b for q in ((x0, xm, y0, ym), (xm, x1, y0, ym), (x0, xm, ym, y1), (xm, x1, ym, y1)) for b in quadtree(rng, q, depth - 1)]


class Enclosure(unittest.TestCase):
    base = staticmethod(lambda: G.B.template('diagonal'))

    def test_partition(self):
        c = self.base(); cells = grid_cells(2, lambda i, j: 'UNKNOWN'); self.assertTrue(En.partition(c, cells))
        raises(self, 'ENCLOSURE_GAP', En.partition, c, cells[1:])
        raises(self, 'ENCLOSURE_OVERLAP', En.partition, c, cells + [dict(box=['-3', '-1', '-3', '-1'], tag='UNKNOWN')])
        raises(self, 'ENCLOSURE_CELL_DOMAIN', En.partition, c, cells + [dict(box=['3', '4', '-3', '-1'], tag='UNKNOWN')])
        for bad in (dict(box=['-3', '0', '-3', '0'], tag='MAYBE'), dict(box=['-3', '0', '-3'], tag='UNKNOWN'), dict(box=[-3, 0, -3, 0], tag='UNKNOWN'), ['-3', '0', '-3', '0']):
            raises(self, 'ENCLOSURE_CELL', En.partition, c, [bad] + cells[1:])
        raises(self, 'ENCLOSURE_CELLS', En.partition, c, [])
        # Axes that miss an edge of a box are an internal error, never silently rounded.
        boxes = [(tuple(map(F, x['box'])), x['tag']) for x in cells]
        raises(self, 'ENCLOSURE_AXIS', En._labels, boxes, [F(-3), F(3)], [F(-3), F(0), F(3)])

    def test_nesting_rule(self):
        c = self.base(); first = lambda t: (lambda i, j: t if (i, j) == (0, 0) else 'UNKNOWN')
        ins = (at(c, '1/4'), grid_cells(2, first('INSIDE'))); out = (at(c, '3/4'), grid_cells(2, lambda i, j: 'OUTSIDE' if (i, j) == (1, 1) else 'UNKNOWN'))
        self.assertEqual(En.combine([ins], '1/2')['interval'], ['9', '36'])     # INSIDE at 1/4 holds at 1/2
        self.assertEqual(En.combine([ins], '1/8')['interval'], ['0', '36'])     # but not below 1/4
        self.assertEqual(En.combine([out], '1/2')['interval'], ['0', '27'])     # OUTSIDE at 3/4 holds at 1/2
        self.assertEqual(En.combine([out], '1')['interval'], ['0', '36'])
        r = En.combine([ins, out], '1/4'); self.assertEqual((r['interval'], r['inside_from'], r['outside_from']), (['9', '27'], ['1/4'], ['1/4', '3/4']))
        self.assertEqual(En.combine([ins, out], '1')['interval'], ['9', '36'])
        clash = (at(c, '3/4'), grid_cells(2, first('OUTSIDE')))                # same cell INSIDE at 1/4, OUTSIDE at 3/4
        for t in ('1/8', '1/2', '1'): raises(self, 'ENCLOSURE_NESTING_CONTRADICTION', En.combine, [ins, clash], t)
        same = (at(c, '1/4'), grid_cells(2, first('OUTSIDE')))
        self.assertEqual(En.combine([same, (at(c, '3/4'), grid_cells(2, first('INSIDE')))], '1/2')['interval'], ['0', '36'])
        raises(self, 'ENCLOSURE_DIFFERENT_MODEL', En.combine, [ins, (at(dict(Dn.family('jordan'))['jordan-b1'], '3/4'), grid_cells(2, first('UNKNOWN')))], '1/2')
        moved = dict(at(c, '3/4'), domain=['-3', '3', '-3', '4']); raises(self, 'ENCLOSURE_DIFFERENT_MODEL', En.combine, [ins, (moved, grid_cells(2, first('UNKNOWN'), moved['domain']))], '1/2')
        raises(self, 'ENCLOSURE_COUNT', En.combine, [], '1/2'); raises(self, 'ENCLOSURE_COUNT', En.combine, [ins] * 13, '1/2')
        raises(self, 'ENCLOSURE_TARGET', En.combine, [ins], '-1/2'); raises(self, 'ENCLOSURE_TARGET', En.combine, [ins], 0.5)

    def test_combine_matches_pointwise_reference(self):
        # Random quadtrees, tags drawn from a hidden monotone truth (cell in Lambda_e iff e >= tau),
        # combined against a pointwise evaluation on the finest grid.
        rng = random.Random(1214); c = self.base(); dom = tuple(map(F, DOMAIN)); n = 8; side = F(6, n); levels = ['1/4', '3/8', '1/2', '5/8', '3/4']
        for trial in range(40):
            tau = [[rng.choice(levels + [None]) for _ in range(n)] for _ in range(n)]
            def truth(box, e):
                i0, i1 = int((box[0] - dom[0]) / side), int((box[1] - dom[0]) / side); j0, j1 = int((box[2] - dom[2]) / side), int((box[3] - dom[2]) / side)
                vals = [tau[i][j] is not None and F(tau[i][j]) <= F(e) for i in range(i0, i1) for j in range(j0, j1)]
                return 'INSIDE' if all(vals) else 'OUTSIDE' if not any(vals) else 'UNKNOWN'
            obs = []
            for e in rng.sample(levels, rng.randrange(1, 4)):
                cells = [dict(box=[str(v) for v in b], tag=truth(b, e) if rng.random() < 0.7 else 'UNKNOWN') for b in quadtree(rng, dom, 3)]
                obs.append((at(c, e), cells))
            t = rng.choice(levels); r = En.combine(obs, t)
            inside = outside = F(0)
            for i in range(n):
                for j in range(n):
                    px, py = dom[0] + (i + F(1, 2)) * side, dom[2] + (j + F(1, 2)) * side
                    tags = [(F(q['epsilon']), x['tag']) for q, cells in obs for x in cells
                            if F(x['box'][0]) < px < F(x['box'][1]) and F(x['box'][2]) < py < F(x['box'][3])]
                    inside += side * side * any(e <= F(t) and g == 'INSIDE' for e, g in tags)
                    outside += side * side * any(e >= F(t) and g == 'OUTSIDE' for e, g in tags)
            self.assertEqual(r['interval'], [str(inside), str(36 - outside)], trial)

    def test_round_gain_and_monotonicity_guard(self):
        c = self.base(); first = lambda t: (lambda i, j: t if (i, j) == (0, 0) else 'UNKNOWN')
        src = [(at(c, '1/4'), grid_cells(2, first('UNKNOWN'))), (at(c, '3/4'), grid_cells(2, first('UNKNOWN')))]
        g = En.round_gain(src, (at(c, '1/2'), grid_cells(4, lambda i, j: 'OUTSIDE' if i > 1 else 'UNKNOWN')))
        self.assertEqual(g, dict(before=['0', '36'], after=['0', '18'], observed_width_reduction='18'))
        fake = iter([dict(interval=['0', '18']), dict(interval=['0', '36'])])
        with patch.object(En, 'combine', lambda *a: next(fake)):
            raises(self, 'ENCLOSURE_NONMONOTONE', En.round_gain, src, (at(c, '1/2'), grid_cells(2, first('UNKNOWN'))))

    def test_ideal_series_reproduces_r6(self):
        r6 = json.loads((ROOT / S2.R6_INPUT).read_text()); mine = S2.ideal_midpoint()
        self.assertEqual([(m['depth'], m['before'], m['after'], m['observed_width_reduction']) for m in mine],
                         [(r['depth'], r['before'], r['after'], r['gain']) for r in r6['ideal_midpoint']])
        self.assertEqual([F(m['width']) for m in mine], [F(18), F(9), F(27, 8), F(27, 16), F(99, 128), F(99, 256)])
        self.assertEqual({m['containment'] for m in mine}, {'CONTAINED'})


class Measurement(unittest.TestCase):
    def row(self, role='generate', **kw):
        base = dict(role=role, wall_us=10, cpu_us=7, cpu_scope='RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR', method_calls=5,
                    method_scope=M.OPS_SCOPE, native_calls=0, backend='X'); base.update(kw); return M.RoleMeasurement(**base)

    def test_null_is_not_zero(self):
        rows = {r: self.row(r) for r in M.ROLES}; s = M.summarize(rows)
        self.assertEqual((s['wall_us'], s['cpu_us'], s['method_calls'], s['native_calls'], s['unit']), (30, 21, 15, 0, 'us'))
        rows['verify'] = self.row('verify', method_calls=None, method_scope=None, native_calls=None)
        s = M.summarize(rows); self.assertEqual((s['method_calls'], s['native_calls'], s['wall_us']), (None, None, 30))
        self.assertEqual(s['missing'], dict(generate=[], verify=['method_calls', 'native_calls'], independent=[]))
        self.assertEqual(M.summarize(M.missing())['wall_us'], None)
        self.assertEqual(self.row(wall_us=0).validate().wall_us, 0)

    def test_scopes_and_values(self):
        for kw, code in ((dict(cpu_scope='CPU_NS_ALL'), 'MEASURE_CPU_SCOPE'), (dict(cpu_scope=None), 'MEASURE_CPU_SCOPE'),
                         (dict(cpu_us=None), 'MEASURE_CPU_SCOPE'), (dict(method_scope='ALL_OPERATIONS'), 'MEASURE_OPS_SCOPE'),
                         (dict(method_calls=None), 'MEASURE_OPS_SCOPE'), (dict(wall_us=-1), 'MEASURE_VALUE'), (dict(wall_us=1.5), 'MEASURE_VALUE'),
                         (dict(cpu_us=True), 'MEASURE_VALUE'), (dict(native_calls=10 ** 16), 'MEASURE_VALUE'), (dict(role='audit'), 'MEASURE_ROLE'),
                         (dict(backend=''), 'MEASURE_BACKEND'), (dict(backend=7), 'MEASURE_BACKEND')):
            raises(self, code, self.row(**kw).validate)
        mixed = [self.row(), self.row('verify', cpu_scope='OTHER')]
        self.assertIsNone(M.total(mixed, 'cpu_us', 'cpu_scope')); self.assertEqual(M.total(mixed, 'cpu_us'), 14); self.assertIsNone(M.total([], 'cpu_us'))

    def test_role_inventory(self):
        rows = {r: self.row(r) for r in M.ROLES}
        raises(self, 'MEASURE_ROLE_INVENTORY', M.summarize, {k: v for k, v in rows.items() if k != 'independent'})
        raises(self, 'MEASURE_ROLE_INVENTORY', M.summarize, dict(rows, audit=self.row()))
        raises(self, 'MEASURE_ROLE_BINDING', M.summarize, dict(rows, verify=self.row('independent')))

    def test_from_observation(self):
        o = dict(worker_wall_us=12, child_cpu_us=9, cpu_scope='RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR',
                 arithmetic=dict(method_calls=100, scope=M.OPS_SCOPE), backend=dict(id='GMP_PD', native_pd_calls=3, native_tensor_calls=4))
        self.assertEqual(M.from_observation('verify', o), M.RoleMeasurement('verify', 12, 9, 'RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR', 100, M.OPS_SCOPE, 7, 'GMP_PD'))
        self.assertEqual(M.from_observation('verify', None), M.missing()['verify'])
        self.assertEqual(M.from_observation('verify', dict(worker_wall_us=3)).wall_us, 3)
        raises(self, 'MEASURE_CPU_SCOPE', M.from_observation, 'verify', dict(o, cpu_scope='WALL_NS'))
        raises(self, 'MEASURE_JOB', M.epochs, dict(events=None))

    def test_read_back_is_bound_to_the_response(self):
        label, c = Dn.family('diagonal')[0]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve() / 'w'; key = secrets.token_bytes(32); plan = G.S.plan([(label, c)], ['1/2'], 1, 9)
            head, status = St.execute(root, key, G.W.init(root, key, plan)['head']); self.assertEqual(status, 'COMPLETE')
            records, _ = G.strict_records(root, key, head); images = M.snapshots(root)
        m = M.read_back(records, images)[0]; digest = records[0]['response']['snapshot_sha256']
        self.assertIn(digest, images); self.assertEqual(m['snapshot_sha256'], digest)
        ran = [e for e in m['epochs'] if e['status'] in ('COMMITTED', 'UNCHANGED')]; self.assertEqual(len(ran), 1)
        roles = ran[0]['roles']
        self.assertEqual({r: roles[r]['backend'] for r in M.ROLES}, dict(generate='STRUCTURED_NORM_A13', verify='GMP_PD', independent='REFERENCE_A14'))
        for r in M.ROLES:
            self.assertIsInstance(roles[r]['wall_us'], int); self.assertEqual(roles[r]['cpu_scope'], 'RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR')
        self.assertGreater(m['generate_method_calls'], 0); self.assertEqual(m['probes_reported'], 9)
        self.assertEqual(F(m['generate_calls_per_probe']), F(m['generate_method_calls'], 9))
        raises(self, 'MEASURE_SNAPSHOT_NOT_FOUND', M.read_back, records, {})
        raises(self, 'MEASURE_SNAPSHOT_DIGEST', M.read_back, records, {digest: images[digest] + b' '})
        bad = copy.deepcopy(records); bad[0]['response']['claim_sha256'] = '0' * 64
        raises(self, 'MEASURE_CLAIM_BINDING', M.read_back, bad, images)

    def test_crossover_recovers_known_effects(self):
        tau, p = 0.9, 0.1; pairs = []
        for k in range(4):
            b = 1.0 + k / 10
            pairs.append(dict(order='AB', a=b * math.exp(tau - p), b=b)); pairs.append(dict(order='BA', a=b * math.exp(tau + p), b=b))
        r = M.crossover(pairs); self.assertAlmostEqual(math.log(r['ratio_crossover']), tau, 12); self.assertAlmostEqual(math.log(r['second_run_slowdown']), p, 12)
        for bad in ([], [dict(order='AB', a=1, b=1)], [dict(order='AB', a=1, b=0), dict(order='BA', a=1, b=1)], [dict(order='XY', a=1, b=1)]):
            self.assertRaises(Invalid, M.crossover, bad)
        raises(self, 'CROSSOVER_BOTH_SEQUENCES', M.crossover, [dict(order='AB', a=2, b=1)])

    def test_r6_benchmark_reanalysis(self):
        src = json.loads((ROOT / S2.R6_INPUT).read_text()); r = M.crossover(src['paired_100']); ratios = [x['a'] / x['b'] for x in src['paired_100']]
        self.assertEqual((r['median_all'], min(ratios), max(ratios)), (src['reported']['median_speedup'], src['reported']['min_speedup'], src['reported']['max_speedup']))
        self.assertAlmostEqual(r['ratio_crossover'], 2.5294, 4); self.assertAlmostEqual(r['second_run_slowdown'], 1.1020, 4)
        self.assertAlmostEqual(r['median_ab'], 2.2782, 4); self.assertAlmostEqual(r['median_ba'], 2.5950, 4)
        self.assertEqual((r['median_interval']['low'], r['median_interval']['high'], r['median_interval']['coverage']), (min(ratios), max(ratios), '31/32'))

    def test_median_interval(self):
        self.assertEqual(M.median_interval(range(6)), dict(low=0, high=5, coverage='31/32', n=6))
        r = M.median_interval(range(20)); self.assertEqual((r['low'], r['high']), (5, 14))
        self.assertGreaterEqual(F(r['coverage']), F(95, 100))
        self.assertEqual(M.median_interval([3, 1])['coverage'], '1/2')
        raises(self, 'MEDIAN_INTERVAL_SIZE', M.median_interval, [1])


class Study(unittest.TestCase):
    def test_real_run_audited_by_the_oracle(self):
        r = S2.run('jordan-b8', dict(Dn.family('jordan'))['jordan-b8'], '1/2', 1, 17); self.assertEqual(r['status'], 'COMPLETE')
        a = O.audit(r['claim'], r['cells'])
        self.assertEqual((a['violations'], a['boundary_contacts'], a['area']['verdict']), ([], [], 'CONTAINED'))
        self.assertEqual(a['interval'], r['interval']); self.assertEqual(a['interval'], a['ideal_interval'])
        self.assertEqual(r['cells_sha256'], St.signature(r['cells']))

    def test_midpoint_engine_matches_independent_recombination(self):
        reg = S2.registered_midpoint()
        with patch.object(S2, 'MIDPOINT_WORK', (17,)): m = S2.midpoint_stored(log=lambda s: None)
        self.assertEqual([s['epsilon'] for s in m['sources']], ['1/4', '3/4'])
        (row,) = m['candidates']
        # Only a COMPLETE candidate carries 'agree'; under load the run can fail, and the status says so.
        self.assertEqual(row['status'], 'COMPLETE', f'midpoint candidate did not complete: {row}')
        self.assertTrue(row['agree'])
        self.assertEqual(row['engine'], {k: reg['1x17'][k] for k in ('before', 'after', 'observed_width_reduction')})
        self.assertEqual(row['containment'], dict(before='CONTAINED', after='CONTAINED')); self.assertEqual(row['oracle']['violations'], [])

    def test_dimension_fit(self):
        rows = [dict(dimension=n, epochs=1, work=w, status='COMPLETE', measurement=dict(generate_calls_per_probe=str(90 * n ** 3)))
                for n in (3, 4, 5, 6, 7) for w in (9, 17)]
        f = S2.dimension_fit(rows); self.assertIsNone(f['1x33'])
        for k in ('1x9', '1x17'):
            self.assertAlmostEqual(f[k]['exponent'], 3, 12); self.assertAlmostEqual(f[k]['constant'], 90, 9); self.assertLess(f[k]['max_relative_residual'], 1e-12)
        rows[0]['status'] = 'HOLD_FAILED'; self.assertEqual(S2.dimension_fit(rows)['1x9']['points'], 4)
        self.assertIsNone(S2.dimension_fit(rows[:4])['1x9'])

    def test_midpoint_runner_stops_on_failed_steps(self):
        with patch.object(S2.St, 'execute', lambda root, key, head: (head, 'HOLD_FAILED')):
            raises(self, 'MIDPOINT_SOURCE', S2.midpoint_stored, log=lambda s: None)
        # The decision guard alone: the source runs are stubbed as COMPLETE with no records, so a
        # slow host (a real 1x9 run can exceed its 15 s wall cap and end HOLD_FAILED) cannot turn
        # this into MIDPOINT_SOURCE. Without the guard the run would go on and fail on x['digest'].
        with patch.object(S2.St, 'execute', lambda root, key, head: (head, 'COMPLETE')), \
             patch.object(S2.G, 'strict_records', lambda root, key, head: ([], None)), \
             patch.object(S2.M, 'snapshots', lambda root: {}), \
             patch.object(S2.G, 'decide', lambda *a, **k: dict(selected=None, candidates=[])):
            raises(self, 'MIDPOINT_DECISION', S2.midpoint_stored, log=lambda s: None)

    def test_refuses_to_overwrite(self):
        with tempfile.NamedTemporaryFile() as f, patch.object(sys, 'argv', ['a17g2b_study.py', '--out', f.name, '--parts', 'r6']):
            self.assertRaises(FileExistsError, S2.main)

    def test_shipped_measurements_are_consistent(self):
        m = json.loads((ROOT / 'A17g2b_MEASUREMENTS.json').read_text())
        self.assertEqual((m['schema'], m['release']), (S2.SCHEMA, 'HOLD'))
        self.assertEqual(m['code_sha256'], {n: sha((ROOT / n).read_bytes()) for n in S2.MODULES})
        norm = lambda x: json.loads(json.dumps(x))
        self.assertEqual(m['r6'], norm(S2.r6_reanalysis()))
        self.assertEqual(m['summary'], norm(S2.summary(m['audit'], m['dimension'], m['midpoint'], m['r6'])))
        s = m['summary']
        self.assertEqual((s['audit_runs'], s['violations'], s['inside_unconfirmed'], s['dimension_runs']), (120, 0, 0, 15))
        self.assertTrue(s['midpoint_agree'] and s['midpoint_reproduces_a17g2'] and s['r6_ideal_matches'])
        self.assertEqual({(r['model'], r['epsilon'], r['epochs'], r['work']) for r in m['audit']},
                         {(label, e, k, w) for f in S2.FAMILIES for label, _ in Dn.family(f) for e in S2.EPSILONS for k, w in S2.PROFILES})
        sources = [(x['claim'], x['cells']) for x in m['midpoint']['sources']]
        for x in m['midpoint']['sources']:
            self.assertEqual(x['oracle'], norm(O.audit(x['claim'], x['cells']))); self.assertEqual(x['cells_sha256'], St.signature(x['cells']))
        for row in m['midpoint']['candidates']:
            c = row['claim']; self.assertEqual(parse(c).a, parse(G.B.template('diagonal')).a); self.assertEqual(row['cells_sha256'], St.signature(row['cells']))
            self.assertEqual(row['independent'], En.round_gain(sources, (c, row['cells']))); self.assertEqual(row['oracle'], norm(O.audit(c, row['cells'])))
        for r in m['audit']:
            if r['status'] == 'COMPLETE':
                self.assertEqual(r['interval'], r['oracle']['interval']); self.assertEqual(r['reserved'], G.S.budget(r['epochs'], r['work']))


if __name__ == '__main__': unittest.main()
