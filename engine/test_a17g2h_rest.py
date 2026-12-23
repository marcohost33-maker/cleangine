import io, json, math, random, tempfile, unittest
from contextlib import redirect_stdout
from fractions import Fraction as F
from pathlib import Path
import a17g2h_rest as Q, a17g2h_study as T
from cg_contract import canonical, sha

ROOT = Path(__file__).resolve().parent
DIAG = [[(0.0, 0.0), (0.0, 0.0)], [(0.0, 0.0), (3.0, 0.0)]]                          # disks around 0 and 3


class Rest(unittest.TestCase):
    def test_sigma(self):
        g = random.Random(1)
        for _ in range(30):
            x, y = g.uniform(-4, 4), g.uniform(-4, 4); self.assertAlmostEqual(Q.sigma(DIAG, x, y), min(math.hypot(x, y), math.hypot(x - 3, y)), places=7)
            b = g.uniform(1, 3); a = [[(0.0, 0.0), (b, 0.0)], [(0.0, 0.0), (0.0, 0.0)]]; r = math.hypot(x, y); self.assertAlmostEqual(Q.sigma(a, x, y), (math.sqrt(b * b + 4 * r * r) - b) / 2, places=6)
            m = [[(g.uniform(-1, 1), g.uniform(-1, 1)) for _ in range(3)] for _ in range(3)]; d = g.uniform(-1, 1); self.assertLessEqual(abs(Q.sigma(m, x, y) - Q.sigma(m, x + d, y)), abs(d) + 1e-7)
        self.assertEqual(Q.sigma([[(1.0, 2.0)]], 1.0, 2.0), 0.0)

    def test_answers(self):
        for box, k in (((-0.5, 0.5, -0.5, 0.5), 'INSIDE'), ((1.2, 1.8, -0.5, 0.5), 'OUTSIDE'), ((0.5, 1.5, 0.0, 1.0), 'CROSSING'), ((-1.5, 1.5, -1.5, 1.5), 'CROSSING'), ((-0.7, 0.7, -0.7, 0.7), 'INSIDE'), ((1.1, 1.9, -4.0, 4.0), 'OUTSIDE')):
            self.assertEqual(Q.locate(DIAG, 1.0, box)[0], k, box)
        self.assertEqual(Q.locate(DIAG, 1.0, (1.0, 2.0, -1.0, 1.0), 50), ('UNDECIDED', 50))     # touches both disks
        self.assertEqual(Q.locate(DIAG, 1.0, (-0.5, 0.5, -0.5, 0.5), 4)[0], 'UNDECIDED')

    def test_side_comes_from_the_bound_not_from_the_margin(self):
        """Every value lies within the margin of eps, so no value alone decides the side."""
        one = [[(0.0, 0.0)]]
        for lo, hi, k in ((1.0000004, 1.0000006, 'OUTSIDE'), (0.9999994, 0.9999996, 'INSIDE'), (0.9999996, 1.0000005, 'UNDECIDED')): self.assertEqual(Q.locate(one, 1.0, (lo, hi, -1e-8, 1e-8))[0], k, (lo, hi))

    def test_against_the_exact_reference(self):
        """Cells of the last stage, whose class is known exactly."""
        x = json.loads((ROOT / 'A17g2g_CEILING.json').read_text()); h = json.loads((ROOT / 'A17g2g_HELDOUT.json').read_text()); claims = {(r['model'], tuple(r['domain'])): r['claim'] for r in h['rows']}
        for c in x['cells']:
            o = claims[c['model'], tuple(c['domain'])]; a = [[tuple(float(F(v)) for v in z) for z in r] for r in o['matrix']]; k = Q.locate(a, float(F(o['epsilon'])), tuple(float(F(v)) for v in c['box']))[0]; self.assertIn(k, (c['oracle'].split('_')[0], 'UNDECIDED'))

    def test_certified_cells_are_confirmed(self):
        n = {}
        for r in T.load_rows([ROOT / 'A17g2h_EXPLORATION.jsonl'])[1][::5]:
            q = T.parse(r['claim']); a = [[(float(x), float(y)) for x, y in v] for v in q.a]
            for b, t in T.cells(q, r['runs']['search']['certificate']):
                if t != 'UNKNOWN': k = Q.locate(a, float(q.eps), tuple(map(float, b)))[0]; self.assertIn(k, (t, 'UNDECIDED')); n[k] = n.get(k, 0) + 1
        self.assertTrue(n['INSIDE'] > 20 and n['OUTSIDE'] > 20, n)

    def test_describe_counts_every_unknown_leaf(self):
        rows = T.load_rows([ROOT / 'A17g2h_EXPLORATION.jsonl'])[1][:6]
        for m in ('delivered', 'search'):
            d = Q.describe(rows, m); cells = [(b, t) for r in rows for b, t in T.cells(T.parse(r['claim']), r['runs'][m]['certificate']) if t == 'UNKNOWN']; self.assertEqual(sum(c['cells'] for c in d['all'].values()), len(cells)); self.assertEqual(sum(F(c['area']) for c in d['all'].values()), sum(Q.area(b) for b, _ in cells))
            self.assertEqual(sum(c['cells'] for g, v in d.items() if g != 'all' for c in v.values()), len(cells))
        self.assertEqual(Q.describe([dict(runs=dict(search=dict(status='FAILED')))], 'search'), {})

    def test_stored_result(self):
        x = json.loads((ROOT / 'A17g2h_REST.json').read_text()); self.assertEqual(x['rows'], dict(file='A17g2h_HELDOUT.jsonl', sha256=sha((ROOT / 'A17g2h_HELDOUT.jsonl').read_bytes())))
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'x.json'; Q.main(['--rows', str(ROOT / 'A17g2h_HELDOUT.jsonl'), '--out', str(f)]); self.assertEqual(f.read_bytes(), (ROOT / 'A17g2h_REST.json').read_bytes())


if __name__ == '__main__': unittest.main()
