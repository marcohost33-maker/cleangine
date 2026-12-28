import copy, io, itertools, json, random, tempfile, unittest
from contextlib import redirect_stdout
from fractions import Fraction as F
from pathlib import Path
from unittest import mock
import a17g2_coverage as C, a17g2k_forecast as K, a17g2k_study as S
from cg_contract import Invalid, canonical, sha
import test_a17g2k as B

ROOT = Path(__file__).resolve().parent
ALL = [f'H{i}' for i in range(1, 8)]
ROWS, PART = 'A17g2k_EXPLORATION.jsonl.gz', 'exploration'


def rows(name): return [json.loads(x) for x in S.content(ROOT / name).splitlines()]


class Rules(unittest.TestCase):
    def test_one_rate_is_the_delivered_objective(self):
        rng = random.Random(1)
        for _ in range(30):
            inst, _ = B.Choice().random(rng)
            for r in (F(0), F(1, 3), F(1)):
                for b in itertools.combinations(range(4), rng.randint(0, 3)): self.assertEqual(S.expected(inst, b, r, r), C.expected(inst, b, r))

    def test_two_rates_by_hand(self):
        """One tile, two candidates a < b, nothing known. Labelings: both OUTSIDE, only b INSIDE, both INSIDE, each 1/3."""
        inst = C.instance(['a', 'b'], [[True, True], [False, True]], [0, 0], [0, 0], 1, F(1)); x, y = F(1, 5), F(1, 7)
        self.assertEqual(S.expected(inst, (0,), x, y), F(1, 3) * (y + y + 2 * x))       # both OUTSIDE: a covers a; b INSIDE: a covers a; both INSIDE: a covers a and b
        self.assertEqual(S.expected(inst, (1,), x, y), F(1, 3) * (2 * y + x + x)); self.assertEqual(S.expected(inst, (0, 1), F(1), F(0)), F(1, 3) * 3)
        self.assertEqual(S.expected(inst, (0, 1), x, y), F(1, 3) * ((1 - (1 - y) ** 2 + y) + (y + x) + (x + 1 - (1 - x) ** 2)))

    def test_rates(self):
        leaf = lambda p, t: dict(path=p, proof=dict(tag=t)); c = dict(leaves=[leaf('0', 'OUTSIDE'), leaf('12', 'INSIDE'), leaf('13', 'UNKNOWN')]); self.assertEqual(S.rates([(None, c)]), [F(2, 3), F(4, 5)])
        self.assertEqual(S.rates([(None, dict(leaves=[leaf('', 'UNKNOWN')]))]), [0, 0]); self.assertEqual(S.rates([(None, dict(leaves=[leaf('', 'INSIDE')]))]), [1, 0])

    def test_no_rule_sees_an_outcome(self):
        """The rows of a series are measured with the forecasts first, and the rules get neither runs nor results."""
        order = []; x = S.plan('exploration')[0]
        with mock.patch.object(S.K, 'forecast', lambda o, w: order.append('forecast')), mock.patch.object(S, 'attempt', lambda o, w: order.append('run')): S.measure(x)
        n, m = len(x['candidates']), len(x['sources']); self.assertEqual(order, ['forecast'] * n + ['run'] * (n + m)); self.assertEqual(S.pick.__code__.co_varnames[:S.pick.__code__.co_argcount], ('rule', 'inst', 'n', 'size', 'sources', 'forecasts'))


class Design(unittest.TestCase):
    def test_plan(self):
        for part, families in (('exploration', 4), ('heldout', 8)):
            p = S.plan(part); self.assertEqual(len(p), families * 16); self.assertEqual(len({S.label(x) for x in p}), len(p))
            for x in p:
                self.assertEqual(len(x['candidates']), 5); a = [*x['sources'], *x['candidates']]; self.assertEqual(len({canonical({k: v for k, v in o.items() if k != 'epsilon'}) for o in a}), 1); self.assertEqual(len({o['epsilon'] for o in a}), len(a)); [S.parse(o) for o in a]

    def test_heldout_matrices_are_new(self):
        import a17g2h_study as T, a17g2j_study as J
        key = lambda a: canonical(a); old = {key(x['claim']['matrix']) for M, parts in ((J, ('exploration', 'round1', 'round2', 'heldout')), (T, ('exploration', 'heldout'))) for p in parts for x in M.plan(p)} | {key(x['sources'][0]['matrix']) for x in S.plan('exploration')}
        new = {key(x['sources'][0]['matrix']) for x in S.plan('heldout')}; self.assertEqual(len(new), 32); self.assertFalse(new & old)


class Study(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = {r['label']: r for r in rows(ROWS) if r['schema'] == S.ROW}; cls.plan = [x for x in S.plan(PART) if x['n'] == 2 and x['kind'] in ('below', 'above')]
        with mock.patch.object(S, 'plan', lambda part: cls.plan): cls.base = S.evaluate([cls.rows[S.label(x)] for x in cls.plan], PART)

    def facts(self): return {x['label']: copy.deepcopy(x) for x in self.base['facts']}
    def judge(self, f): return S.judge(f, [S.label(x) for x in self.plan], {S.label(x): x['family'] for x in self.plan})
    def one(self): return copy.deepcopy(self.rows[S.label(self.plan[0])])

    def test_missing_evidence_never_helps(self):
        self.assertEqual(sorted(self.judge(self.facts())), ALL); self.assertEqual(set(self.judge({}).values()), {'INCONCLUSIVE'}); self.assertEqual(set(S.judge({}, [], {}).values()), {'INCONCLUSIVE'}); f = self.facts(); k = next(iter(f)); x = f.pop(k)
        good = {h: 'INCONCLUSIVE' for h in ALL}; self.assertEqual(self.judge(f), good); f[k] = dict(label=k, read=False, rejected=[], contradiction=False, reasons=['GENERATE:X']); self.assertEqual(self.judge(f), good)

    def test_one_counterexample_decides(self):
        """Also when another row is missing."""
        def worse(x): s = x['sizes']['1']; s['rules']['forecast']['gain'] = str(F(s['mean']) - F(1, 64))
        for h, change in (('H1', lambda x: x.update(rejected=[0])), ('H1', lambda x: x.update(contradiction=True)), ('H2', worse)):
            f = self.facts(); k = list(f); del f[k[0]]; change(f[k[1]]); v = self.judge(f); self.assertEqual({i for i, y in v.items() if y != 'INCONCLUSIVE'}, {h}); self.assertEqual(v[h], 'FALSIFIED')
        f = self.facts(); x = f[next(iter(f))]['sizes']['1']; x['rules']['forecast']['gain'] = x['mean']; self.assertEqual(self.judge(f)['H2'], 'NOT_FALSIFIED')

    def test_totals_at_the_threshold(self):
        def flat(best, forecast, told, uniform, rates, width, cpu):
            f = self.facts()
            for x in f.values():
                x['run_cpu_us'], x['forecast_cpu_us'] = 1000, cpu
                for s in x['sizes'].values(): s.update(best=str(best), mean='0', foretold=str(told)); s['rules'].update({r: dict(gain=str(g)) for r, g in dict(forecast=forecast, uniform=uniform, rates=rates, width=width).items()})
            return self.judge(f)
        limit = dict(best=100, forecast=98, told=F(98) * F(103, 100), uniform=97, rates=98, width=97, cpu=200); e = F(1, 1000); self.assertEqual(set(flat(**limit).values()), {'NOT_FALSIFIED'}); self.assertEqual(set(flat(**{**limit, 'uniform': 98 - e, 'width': 98 - e}).values()), {'NOT_FALSIFIED'})
        for h, change in (('H3', dict(best=100 + e)), ('H4', dict(told=limit['told'] + e)), ('H4', dict(told=F(98) * F(97, 100) - e)), ('H5', dict(uniform=98, rates=99)), ('H5', dict(width=98)), ('H6', dict(rates=97)), ('H6', dict(rates=96)), ('H7', dict(cpu=201))):
            self.assertEqual({k for k, v in flat(**{**limit, **change}).items() if v == 'FALSIFIED'}, {h}, change)

    def test_one_bad_family(self):
        f = self.facts(); family = self.plan[0]['family']
        for k, x in f.items():
            for s in x['sizes'].values():
                if k.startswith(family): s['rules']['width'] = s['rules']['forecast']
        self.assertEqual(self.judge(f)['H5'], 'FALSIFIED'); del f[next(k for k in f if not k.startswith(family))]; self.assertEqual(self.judge(f)['H5'], 'FALSIFIED')

    def test_inspect_reads_certificates_not_words(self):
        r = self.one(); r['candidate_runs'][0].update(status='FAILED', reason='GENERATE:WORKER_TIMEOUT'); x = S.inspect(r); self.assertEqual((x['read'], x['rejected'], x['reasons']), (False, [], ['GENERATE:WORKER_TIMEOUT']))
        r = self.one(); r['source_runs'][0].update(status='FAILED', reason='VERIFY:CELL'); self.assertEqual(S.inspect(r)['rejected'], [0])
        r = self.one(); c = r['candidate_runs'][1]['certificate']; y = next(y for y in c['leaves'] if y['proof']['tag'] == 'OUTSIDE'); y['proof']['tag'] = 'INSIDE'; x = S.inspect(r); self.assertEqual((x['read'], x['rejected']), (False, [len(r['sources']) + 1]))
        r = self.one(); r['candidate_runs'][0], r['candidate_runs'][1] = r['candidate_runs'][1], r['candidate_runs'][0]; self.assertEqual(len(S.inspect(r)['rejected']), 2)                 # certificates of other claims
        full = (int.from_bytes(b'\1' * 4096, 'little'), 0)
        with mock.patch.object(S.K, 'masks', side_effect=[(0, full[0])] * len(r['sources']) + [full] * 10): x = S.inspect(self.one())
        self.assertEqual((x['read'], x['contradiction']), (False, True))

    def test_gains_of_one_series_by_hand(self):
        """Gain, best and mean from the tags of the cells, tile by tile, without the masks."""
        r = self.one(); x = S.inspect(r); eps = [F(o['epsilon']) for o in r['candidates']]; known = [(F(o['epsilon']), z['certificate']) for o, z in zip(r['sources'], r['source_runs'])]; real = [z['certificate'] for z in r['candidate_runs']]
        def tiles(c):
            g = {}
            for y in c['leaves']:
                a, i, b, j = S.K.L.key(y['path']); w, h = 64 >> a, 64 >> b
                for s in range(i * w, (i + 1) * w):
                    for t in range(j * h, (j + 1) * h): g[s, t] = y['proof']['tag']
            return g
        have = [(e, tiles(c)) for e, c in known]; new = [(e, tiles(c)) for e, c in zip(eps, real)]
        def open_(extra): return sum(not any(g[z] == ('INSIDE' if s < e else 'OUTSIDE' if s > e else g[z]) != 'UNKNOWN' for s, g in have + [new[i] for i in extra]) for e in eps for z in new[0][1])
        start = open_(()); area = F(16, 4096); every = {b: (start - open_(b)) * area for b in itertools.combinations(range(5), 1)}; s = x['sizes']['1']; self.assertEqual(F(x['width']), start * area)
        self.assertEqual((F(s['best']), F(s['mean']), F(s['worst'])), (max(every.values()), sum(every.values()) / 5, min(every.values()))); self.assertEqual({k: F(v['gain']) for k, v in s['rules'].items()}, {k: every[tuple(v['batch'])] for k, v in s['rules'].items()})

    def test_totals_by_hand(self):
        rule = lambda *g: {r: dict(gain=v, batch=[]) for r, v in zip(S.RULES, g)}; size = lambda told, *g: dict(best='8', mean='4', worst='2', foretold=told, rules=rule(*g)); more = dict(run_cpu_us=100, forecast_cpu_us=7, probes=3, tiles=dict(told=5, real=6, both=4))
        a = dict(read=True, sizes={'1': size('9', '3', '4', '8', '8'), '2': size('5', '2', '3', '5', '6')}, same=[True, False], **more); b = dict(read=True, sizes={'1': size('8', '4', '8', '1', '8')}, same=[True, True], **more); t = S.totals([a, b, dict(read=False)])
        self.assertEqual((t['series'], t['decisions'], t['error'], t['forecast_changed'], t['probes'], t['run_cpu_us'], t['forecast_cpu_us'], t['tiles']), (2, 3, '2', 1, 6, 200, 14, dict(told=10, real=12, both=8)))
        self.assertEqual(t['gain'], dict(width='9', uniform='15', rates='14', forecast='22', best='24', mean='12', worst='6')); self.assertEqual(t['share_of_best']['uniform'], .625); self.assertEqual(t['share_of_best']['forecast'], .9167)
        self.assertEqual(t['below_mean'], dict(width=2, uniform=1, rates=1, forecast=0)); self.assertEqual(t['equal_to_best'], dict(width=0, uniform=1, rates=1, forecast=2))

    def test_groups(self):
        by = self.base['by']; self.assertEqual(set(by['kind']), {'below', 'above'}); self.assertEqual(set(by['size']), {'1', '2', '3'}); total = self.base['total']
        for g in by: self.assertEqual(sum(t['decisions'] for t in by[g].values()), total['decisions']); self.assertEqual(sum(F(t['gain']['best']) for t in by[g].values()), F(total['gain']['best']))
        k = [x for x in self.base['facts'] if x['label'].endswith('-below')]; self.assertEqual(by['kind']['below'], S.totals(k)); self.assertEqual(by['size']['2']['decisions'], sum('2' in x['sizes'] for x in self.base['facts']))
        for x in self.base['facts']: self.assertEqual(x['same'], [True] * 5)

    def test_nothing_to_choose(self):
        """A batch size counts only if more candidates are open than it takes."""
        r = self.one(); r['sources'] = [*r['sources'], *r['candidates'][:3]]; r['source_runs'] = [*r['source_runs'], *r['candidate_runs'][:3]]; self.assertLessEqual(set(S.inspect(r)['sizes']), {'1'})

    def test_rows_outside_the_design(self):
        a, b = (copy.deepcopy(self.rows[S.label(x)]) for x in self.plan[:2]); other = copy.deepcopy(b); other['work'] += 1; third = copy.deepcopy(b); third['candidates'][0]['budget'] = 9
        for extra in ([a], [dict(b, label='x')], [dict(b, schema='x')], [other], [third]):
            with mock.patch.object(S, 'plan', lambda part: self.plan[:2]): e = S.evaluate([a, *extra], PART)
            self.assertEqual(e['counted'], 0 if extra == [a] else 1); self.assertEqual(e['missing'], [S.label(x) for x in self.plan[:2]][0 if extra == [a] else 1:]); self.assertEqual(set(e['hypotheses'].values()), {'INCONCLUSIVE'})

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); reg = d / 'r'; reg.write_text(json.dumps(S.registration([ROOT / 'a17g2k_study.py']))); S.registered(reg)
            for change in (lambda x: x['design'].update(seed=1), lambda x: x['code_sha256'].update({'a17g2k_forecast.py': '0'}), lambda x: x.update(design_sha256='0'), lambda x: x.update(schema='x'), lambda x: x['hypotheses'].pop()):
                x = json.loads(reg.read_text()); change(x); (d / 'bad').write_text(json.dumps(x)); self.assertRaises(Invalid, S.registered, d / 'bad')
            head = dict(schema=S.HEADER, code_sha256=S.code()); f = d / 'rows'; f.write_bytes(canonical(head) + b'\n' + canonical(dict(label='a')) + b'\n'); self.assertEqual(S.load_rows([f])[1], [dict(label='a')])
            for bad in (canonical(head), canonical(dict(label='a')) + b'\n', canonical(dict(head, code_sha256={})) + b'\n'): f.write_bytes(bad); self.assertRaises(Invalid, S.load_rows, [f])
            self.assertRaises(Invalid, S.main, ['--part', 'heldout', '--out', str(d / 'o')]); self.assertFalse((d / 'o').exists()); self.assertRaises(Invalid, S.main, ['--part', 'evaluate', '--out', str(d / 'o')])
            for bad in (['--part', 'preregister'], ['--part', 'exploration', '--shard', '0/2'], ['--part', 'exploration', '--shard', '3/2']): self.assertRaises(Invalid, S.main, [*bad, '--out', str(d / 'o')]); self.assertFalse((d / 'o').exists())
            ran = []
            with mock.patch.object(S, 'measure', side_effect=lambda x: ran.append(S.label(x)) or dict(label=S.label(x), source_runs=[], candidate_runs=[])), redirect_stdout(io.StringIO()):
                for i in (1, 2, 3): S.main(['--part', 'exploration', '--shard', f'{i}/3', '--out', str(d / f's{i}')])
            self.assertEqual(sorted(ran), sorted(S.label(x) for x in S.plan('exploration'))); self.assertEqual(ran[:2], [S.label(x) for x in S.plan('exploration')[0:4:3]])


class Stored(unittest.TestCase):
    """The held-out run as it was, with the falsified hypothesis."""
    @classmethod
    def setUpClass(cls): cls.e = json.loads((ROOT / 'A17g2k_EVALUATION.json').read_text()); cls.raw = rows('A17g2k_HELDOUT.jsonl.gz'); cls.facts = {x['label']: x for x in cls.e['facts']}; cls.plan = S.plan('heldout')
    def decisions(self): return [(k, size, s) for k, x in self.facts.items() for size, s in x['sizes'].items()]

    def test_files_belong_together(self):
        reg = S.registered(ROOT / 'A17g2k_PREREGISTRATION.json'); heads = [x for x in self.raw if x['schema'] == S.HEADER]; self.assertEqual(self.e['headers'], heads); self.assertEqual([(h['part'], h['shard'], h['registration_sha256'], h['code_sha256']) for h in heads], [('heldout', f'{i}/4', reg, S.code()) for i in range(1, 5)])
        self.assertEqual(self.e['files'], [dict(file='A17g2k_HELDOUT.jsonl.gz', content_sha256=sha(S.content(ROOT / 'A17g2k_HELDOUT.jsonl.gz')))]); self.assertEqual(self.e['code_sha256'], S.code()); self.assertEqual(sorted(r['label'] for r in self.raw if r['schema'] == S.ROW), sorted(map(S.label, self.plan)))
        for x in json.loads((ROOT / 'A17g2k_PREREGISTRATION.json').read_text())['known']: self.assertEqual(sha((ROOT / x['file']).read_bytes()), x['sha256'])
        self.assertEqual({x['schema'] for x in rows(ROWS)}, {S.HEADER, S.ROW}); self.assertTrue(all(x['part'] == PART and x['code_sha256'] == S.code() for x in rows(ROWS) if x['schema'] == S.HEADER))

    def test_verdicts_follow_from_the_facts(self):
        self.assertEqual((self.e['planned'], self.e['counted'], self.e['missing'], self.e['outside'], len(self.facts)), (128, 128, [], [], 128)); self.assertEqual(self.e['total'], S.totals(list(self.facts.values())))
        self.assertEqual(self.e['hypotheses'], S.judge(self.facts, list(map(S.label, self.plan)), {S.label(x): x['family'] for x in self.plan})); self.assertEqual(self.e['hypotheses'], dict.fromkeys(ALL, 'NOT_FALSIFIED') | dict(H2='FALSIFIED'))
        self.assertEqual([(k, size, s['rules']['forecast']['gain'], s['mean']) for k, size, s in self.decisions() if F(s['rules']['forecast']['gain']) < F(s['mean'])], [('lauchli-5-between', '3', '16', '161/10')])

    def test_facts_follow_from_the_certificates(self):
        """The falsified series and two others, from the stored rows."""
        for r in self.raw:
            if r.get('label') in ('lauchli-5-between', 'dense6-2-below', 'forsythe-3-spread'): self.assertEqual(json.loads(canonical(S.inspect(r))), self.facts[r['label']]); self.assertEqual(self.facts[r['label']]['same'], [True] * 5)

    def test_loss_seen_after_the_runs(self):
        """No batch brought more than was foretold for the chosen one, so foretold minus gained bounds the loss (CG-F101)."""
        d = [(F(s['foretold']), F(s['rules']['forecast']['gain']), F(s['best'])) for _, _, s in self.decisions()]; self.assertEqual(len(d), 384); self.assertTrue(all(told >= best >= got for told, got, best in d))
        true = [best == got for told, got, best in d if told == got]; self.assertEqual((len(true), all(true)), (274, True)); self.assertEqual((sum(b - g for _, g, b in d), sum(t - g for t, g, _ in d)), (F(323, 16), F(1291, 16)))


if __name__ == '__main__': unittest.main()
