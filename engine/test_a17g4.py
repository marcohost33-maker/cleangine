"""Tests of the planned-search profile. Commands run as users run them: in their own process, in a private copy."""
import ast, contextlib, io, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
import a10_arithmetic as M, a14_checker, a15_job as J, a17g2j_run as R, a17g2j_search, a17g3b_project as P, a17g4_profile as Q, a17g4_search as N
from a9_partition import verify
from a17g3b_anchor import LocalAnchor
from cg_contract import F, Invalid, canonical, load
from test_a17g3b_anchor import server
G, W, S = P.G, P.W, P.G.S
K, SK, DK = b'p' * 32, b'g' * 32, b'n' * 32
JORDAN = S.B.template('jordan')


def setUpModule():
    global BASE, DIR
    t = tempfile.TemporaryDirectory(); unittest.addModuleCleanup(t.cleanup); BASE = Path(t.name).resolve(); DIR = Q.build(BASE / 'profile')


def inside(code, *args, folder=None):
    """Run a few lines with the modules of the profile. Returns the printed JSON value, or the text of the refusal."""
    code = 'import json,sys\nfrom pathlib import Path\nfrom cg_contract import Invalid\nK,SK,DK=b"p"*32,b"g"*32,b"n"*32\na=sys.argv[1:]\ntry:\n' + '\n'.join(' ' + x for x in code.strip().splitlines()) + '\nexcept Invalid as e:v="REFUSED:"+str(e)\nprint(json.dumps(v))'
    p = subprocess.run([sys.executable, '-ESsB', '-c', code, *map(str, args)], cwd=folder or DIR, capture_output=True, text=True)
    if p.returncode: raise AssertionError(p.stderr)
    return json.loads(p.stdout)


def command(*args):
    """a17g4_profile run ... in its own process: (exit status, printed value or text)."""
    p = subprocess.run([sys.executable, '-B', str(Q.ROOT / 'a17g4_profile.py'), *map(str, args)], capture_output=True, text=True, cwd=BASE)
    return p.returncode, json.loads(p.stdout) if p.stdout.startswith(('{', '[')) else p.stdout + p.stderr


def case(eps='1/2', name='jordan'): return {**S.B.template(name), 'epsilon': eps}
def refusal(f, *a):
    try: f(*a)
    except Invalid as e: return str(e)
    return None


class Contents(unittest.TestCase):
    def test_record(self):
        """The record in the repository is what the delivered files and EDITS give."""
        self.assertEqual(Q.recorded(), Q.record(Q.derive())); self.assertEqual(set(Q.EDITS) - set(Q.FILES), set())
        r = Q.recorded(); del r['files']['cg_math.py']; (BASE / Q.RECORD).write_bytes(canonical(r))
        with mock.patch.object(Q, 'ROOT', BASE): self.assertRaisesRegex(Invalid, 'PROFILE_RECORD', Q.check, DIR)

    def test_only_the_named_lines_differ(self):
        new = Q.contents(); self.assertEqual({n for n, raw in new.items() if raw != (Q.ROOT / n).read_bytes()}, set(Q.EDITS))
        for n, edits in Q.EDITS.items():
            a, b = (x.decode().splitlines() for x in ((Q.ROOT / n).read_bytes(), new[n])); self.assertEqual(len(a), len(b)); changed = [(x, y) for x, y in zip(a, b) if x != y]
            self.assertEqual(len(changed), len(edits), n)
            for (x, y), (old, text) in zip(changed, edits): self.assertEqual(x.replace(old, text), y)

    def test_closed(self):
        """Whatever a file of the profile imports is in the profile or in the standard library, and nothing is there without use. FLINT is an optional reference in a11_native that no job calls."""
        have = {n[:-3] for n in Q.FILES if n.endswith('.py')}; todo = [*Q.COMMANDS, 'a15_worker', 'a15b_worker', 'a16b_query_worker']; seen = set(); missing = set()
        while todo:
            m = todo.pop()
            if m in seen: continue
            seen.add(m)
            for x in ast.walk(ast.parse((DIR / f'{m}.py').read_bytes())):
                for n in [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module] if isinstance(x, ast.ImportFrom) else []:
                    n = n.split('.')[0]
                    if n in have: todo.append(n)
                    elif n not in sys.stdlib_module_names: missing.add((m, n))
        self.assertEqual(missing, {('a11_native', 'flint')}); self.assertEqual(have - seen, {'a13_job', 'a13_worker'}); self.assertFalse((DIR / 'a9_search.py').exists())

    def test_a_job_binds_the_planned_search(self):
        names = inside('import a15_job as J;v=sorted(J.runtime_identity()["code_sha256"])'); self.assertLessEqual(set(Q.PLANNED), set(names)); self.assertNotIn('a9_search.py', names)
        self.assertEqual(set(names) - set(Q.PLANNED), set(J.runtime_identity()['code_sha256']) - {'a9_search.py'})
        reached = inside('import a15_job as J,a17g4_search;v=[n for n in sys.modules if (Path(n+".py")).is_file()]')      # everything the generator runs is bound
        used = {m + '.py' for m in reached} - set(names); self.assertEqual(used, set())


class Directory(unittest.TestCase):
    def test_check_refuses_every_change(self):
        def shadow(d): (d / 'json.py').write_text('')
        def cache(d): (d / '__pycache__').mkdir(); (d / '__pycache__/a15_job.cpython-313.pyc').write_bytes(b'')
        def empty(d): (d / 'extra').mkdir()
        def byte(d): p = d / 'a14_checker.py'; p.chmod(0o600); p.write_bytes(p.read_bytes() + b'\n')
        def delivered(d): p = d / 'a15_worker.py'; p.unlink(); shutil.copy(Q.ROOT / 'a15_worker.py', p)
        def gone(d): (d / 'examples/companion-4.json').unlink()
        def link(d): p = d / 'cg_math.py'; p.unlink(); p.symlink_to(Q.ROOT / 'cg_math.py')
        def linked_folder(d): shutil.rmtree(d / 'native'); (d / 'native').symlink_to(DIR / 'native')
        def folder(d): p = d / 'cg_math.py'; p.unlink(); p.mkdir()
        def nested(d): (d / 'native/more.so').write_bytes(b'')
        for f, code in ((shadow, 'UNKNOWN_ENTRY'), (cache, 'UNKNOWN_ENTRY'), (empty, 'UNKNOWN_ENTRY'), (byte, 'CHANGED'), (delivered, 'CHANGED'), (gone, 'INCOMPLETE'), (link, 'UNKNOWN_ENTRY'), (linked_folder, 'UNKNOWN_ENTRY'), (folder, 'UNKNOWN_ENTRY'), (nested, 'UNKNOWN_ENTRY')):
            with self.subTest(f.__name__), tempfile.TemporaryDirectory(dir=BASE) as t:
                d = Q.build(Path(t) / 'p'); self.assertEqual(Q.check(d), Q.check(DIR)); f(d); self.assertRaisesRegex(Invalid, 'PROFILE_' + code, Q.check, d)

    def test_build_creates_or_does_nothing(self):
        with tempfile.TemporaryDirectory(dir=BASE) as t:
            t = Path(t); (t / 'x').mkdir(); (t / 'l').symlink_to(t / 'nowhere')
            for n in 'xl': self.assertRaisesRegex(Invalid, 'PROFILE_EXISTS', Q.build, t / n)
            for name, broken in (('check', mock.patch.object(Q, 'check', side_effect=Invalid('PROFILE_CHANGED'))), ('write', mock.patch.object(Path, 'write_bytes', side_effect=OSError('full')))):
                with self.subTest(name), broken: self.assertRaises((Invalid, OSError), Q.build, t / 'y')
            self.assertEqual(sorted(p.name for p in t.iterdir()), ['l', 'x'])
        self.assertEqual({p.stat().st_mode & 0o777 for p in DIR.rglob('*') if p.is_file()}, {0o444})

    def test_another_delivery_is_refused(self):
        """A changed source file never becomes a profile, whether the change is in an edited line or elsewhere."""
        for name, old, new, code in (('a14_checker.py', b'\n', b'\n#\n', 'PROFILE_DIGEST'), ('a15_worker.py', b'from a9_search import generate', b'from a9_search import  generate', 'PROFILE_SOURCE'), ('a15_worker.py', b'\n', b'\n# from a9_search import generate\n', 'PROFILE_SOURCE')):
            with self.subTest(code=code, new=new), tempfile.TemporaryDirectory(dir=BASE) as t:
                for n in (*{Path(n).parts[0] for n in Q.FILES}, 'a9_search.py', Q.RECORD): (shutil.copytree if (Q.ROOT / n).is_dir() else shutil.copy)(Q.ROOT / n, Path(t) / n)
                p = Path(t) / name; p.write_bytes(p.read_bytes().replace(old, new, 1))
                with mock.patch.object(Q, 'ROOT', Path(t)): self.assertRaisesRegex(Invalid, code, Q.build, Path(t) / 'out')
                self.assertFalse((Path(t) / 'out').exists())


class Commands(unittest.TestCase):
    def test_only_the_named_commands(self):
        for a in (['run', 'a15_job'], ['run', '../x'], ['run'], ['build'], ['plan', 'x'], ['nothing']):
            with self.subTest(a), contextlib.redirect_stderr(io.StringIO()) as e: self.assertEqual(Q.main(a), 2); self.assertIn('PROFILE_', e.getvalue())
        code, text = command('run', 'a17d_workspace', '--help'); self.assertEqual(code, 0); self.assertIn('usage: a17d_workspace.py', text)

    def fake(self, body):
        """The parent process of `run` with a command that does what a test needs."""
        d = Path(tempfile.mkdtemp(dir=BASE)); note = d / 'note'
        parent = f'import sys;sys.path.insert(0,{str(Q.ROOT)!r})\nimport a17g4_profile as Q\nfrom pathlib import Path\ndef build(p):p.mkdir();(p/"a17g_cli.py").write_text({body!r});return p\nQ.build=build\nsys.exit(Q.main(["run","a17g_cli",{str(note)!r}]))'
        return note, subprocess.Popen([sys.executable, '-B', '-c', parent], cwd=d, start_new_session=True, env={**os.environ, 'TMPDIR': str(d), 'PYTHONPATH': str(d)}, stderr=subprocess.PIPE)

    def left(self, note): return sorted(p.name for p in note.parent.iterdir() if p != note)

    def test_exit_status_and_cleanup(self):
        for body, status in (('import sys;sys.exit(5)', 5), ('import os,signal;os.kill(os.getpid(),signal.SIGKILL)', 137), ('', 0)):
            note, p = self.fake(body); p.communicate(); self.assertEqual((p.returncode, self.left(note)), (status, []))

    def test_interrupt_waits_for_the_command(self):
        """Ctrl-C goes to the whole group. The files of the profile stay until the command has ended."""
        body = 'import sys,time,pathlib\nn=pathlib.Path(sys.argv[1]);me=pathlib.Path(__file__)\ntry:\n n.write_text("ready");time.sleep(60)\nexcept KeyboardInterrupt:\n time.sleep(1);n.write_text("files there" if me.exists() else "files gone");sys.exit(7)'
        note, p = self.fake(body); end = time.monotonic() + 30
        while not (note.exists() and note.read_text()) and time.monotonic() < end: time.sleep(.01)
        os.killpg(p.pid, signal.SIGINT); p.communicate(timeout=30); self.assertEqual((p.returncode, note.read_text(), self.left(note)), (7, 'files there', []))

    def test_foreign_modules_are_not_seen(self):
        d = Path(tempfile.mkdtemp(dir=BASE))
        for n in ('hmac.py', 'a17d_workspace.py'): (d / n).write_text('raise SystemExit("FOREIGN")')
        p = subprocess.run([sys.executable, '-B', '-c', f'import sys;sys.path=[{str(Q.ROOT)!r}]+[x for x in sys.path if x not in ("",{str(d)!r})]\nimport a17g4_profile as Q;sys.exit(Q.main(["run","a17d_workspace","--help"]))'], cwd=d, env={**os.environ, 'PYTHONPATH': str(d)}, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr); self.assertNotIn('FOREIGN', p.stdout + p.stderr)


class Apart(unittest.TestCase):
    """The two profiles never take each other's things."""
    @classmethod
    def setUpClass(cls):
        cls.d = BASE / 'apart'; cls.d.mkdir(); cls.plan = S.plan([('Jordan', JORDAN)], ['1/2'], 1, 17); cls.planned = Q.adopt(cls.plan)
        h = W.init(cls.d / 'w', SK, cls.plan)['head']; h = W.reserve(cls.d / 'w', SK, h)['head']; cls.old = W.perform(cls.d / 'w', SK, h)
        cls.new = inside('import a17d_workspace as W\nr=Path(a[0]);h=W.init(r,SK,json.loads(a[1]))["head"];h=W.reserve(r,SK,h)["head"];v=W.perform(r,SK,h)', cls.d / 'n', json.dumps(cls.planned))

    def test_plans(self):
        self.assertEqual({**self.planned, 'schema': S.SCHEMA}, self.plan); self.assertEqual(refusal(S.validate_plan, self.planned), 'PLAN_SCHEMA')
        for p, want in ((self.plan, 'REFUSED:PLAN_SCHEMA'), (self.planned, self.plan['total'])): self.assertEqual(inside('import a17c_sweep as S;v=S.validate_plan(json.loads(a[0]))', json.dumps(p)), want)
        self.assertRaises(Invalid, Q.adopt, {**self.plan, 'epochs': 2}); self.assertRaisesRegex(Invalid, 'PLAN_SCHEMA', Q.adopt, self.planned)

    def test_workspaces(self):
        self.assertEqual([self.old['events'][0]['status'], self.new['events'][0]['status']], ['COMPLETE'] * 2); self.assertEqual(self.old['reserved'], self.new['reserved'])
        self.assertEqual(refusal(W.inspect, self.d / 'n', SK, self.new['head']), 'WORKSPACE_PROFILE')
        self.assertEqual(inside('import a17d_workspace as W;v=W.inspect(Path(a[0]),SK,a[1])', self.d / 'w', self.old['head']), 'REFUSED:WORKSPACE_PROFILE')

    def test_authorities(self):
        """Below the workspace: a session of one profile does not open in the other one."""
        code = 'import a17b_core as B\nv=B.Session.attach(Path(a[0]),a[1]).status()["authority"]["status"]'
        old, new = ((self.d / n / 'case-01/case-01', v['events'][0]['register_pin']) for n, v in (('w', self.old), ('n', self.new)))
        self.assertEqual(S.B.Session.attach(*old).status()['authority']['status'], inside(code, *new)); self.assertRegex(refusal(S.B.Session.attach, *new), 'PROFILE|IDENTITY|CODE'); self.assertRegex(inside(code, *old), 'REFUSED:.*(PROFILE|IDENTITY|CODE)')

    def test_jobs(self):
        o = self.d / 'claim'; o.write_bytes(canonical(JORDAN)); total = [40, 100, 100, 50_000_000]; run = 'import a15_job as J\nv=J.execute(a[0],a[1],total=dict(zip(J.FIELDS,json.loads(a[2]))))'; look = 'import a15_job as J;v=J.inspect(a[0],a[1],True)["interval"]'
        old = J.execute(o, self.d / 'j', total=dict(zip(J.FIELDS, total))); new = inside(run, o, self.d / 'k', json.dumps(total)); self.assertNotEqual(old['interval'], new['interval'])
        self.assertEqual(refusal(J.inspect, o, self.d / 'k'), 'RUNTIME_IDENTITY'); self.assertEqual(inside(look, o, self.d / 'j'), 'REFUSED:RUNTIME_IDENTITY'); self.assertEqual(inside(look, o, self.d / 'k'), new['interval'])
        s = load((self.d / 'k').read_bytes(), J.LIMIT); s['runtime'] = J.runtime_identity(); s['digest'] = J.ident(s); (self.d / 'm').write_bytes(canonical(s)); self.assertEqual(refusal(J.inspect, o, self.d / 'm'), 'JOB_PROFILE')      # the name alone is enough

    def test_the_place_does_not_matter(self):
        other = Q.build(BASE / 'elsewhere'); self.assertEqual(inside('import a17d_workspace as W;v=W.inspect(Path(a[0]),SK,a[1])["events"]', self.d / 'n', self.new['head'], folder=other), self.new['events'])


class Search(unittest.TestCase):
    def test_same_certificate_as_the_standalone_run(self):
        o = BASE / 'c1'; o.write_bytes(canonical(JORDAN)); run = 'import a15_job as J\nw=int(a[2]);r=[J.execute(a[0],a[1],w,total=dict(probes=99,cpu_s=99,wall_s=99,arithmetic_calls=99000000))["last_status"] for _ in "xx"[:int(a[3])]]\nv=dict(status=r,events=json.loads(Path(a[1]).read_bytes())["events"])'
        z = R.run(JORDAN, 33); v = inside(run, o, BASE / 'j33', 33, 2); self.assertEqual(v['events'][0]['certificate'], z['certificate']); self.assertEqual(v['status'], ['COMMITTED', 'UNCHANGED'])       # a finished plan has nothing left for a second epoch
        self.assertEqual(set(v['events'][0]['observations']['generator_telemetry']), {'epoch_probes_reported', 'epoch_work_limit', 'attestation'}); self.assertEqual(v['events'][0]['observations']['generator_telemetry']['epoch_probes_reported'], z['telemetry']['epoch_probes_reported'])
        a = R.run(JORDAN, 5); b = R.run(JORDAN, 5, a['certificate']); v = inside(run, o, BASE / 'j5', 5, 2); self.assertEqual(v['status'], ['COMMITTED'] * 2); self.assertEqual([e['certificate'] for e in v['events']], [a['certificate'], b['certificate']])

    def test_two_epochs_in_a_sweep(self):
        """An epoch that finds nothing new is still a complete epoch; the reservation is spent."""
        p = Q.adopt(S.plan([('Jordan', JORDAN)], ['1/2'], 2, 17)); r = inside('import a17c_sweep as S;v=S.run(json.loads(a[0]),Path(a[1]))["records"][0]', json.dumps(p), BASE / 's2'); self.assertEqual((r['outcome'], r['epochs'], r['reserved']), ('COMPLETE', 2, p['total']))


class Meter:
    """Counts like the meter of a worker, at the price the test sets for each cell."""
    def __init__(self, limit): self.limit = limit; self.count = 0


class CallLimit(unittest.TestCase):
    """a17g4_search is a17g2j_search as long as the calls suffice, and ends with a certificate if they do not."""
    def priced(self, meter, price, error='ARITHMETIC_OP_LIMIT'):
        real = a17g2j_search.classify
        def f(*a):
            self.assertLess(meter.count, meter.limit)        # the native kernels take limit - count as an unsigned number
            if meter.count + price > meter.limit: meter.count = meter.limit; raise M.ArithmeticLimit(error)
            meter.count += price; return real(*a)
        return mock.patch.object(a17g2j_search, 'classify', f)

    def test_same_as_the_delivered_search(self):
        for o in (JORDAN, case('1/8', 'companion-4'), {**case('1/3'), 'budget': 9}):
            old = new = None
            for work in (7, 7, 33):
                a, b = a17g2j_search.generate(o, work, old), N.generate(o, work, new); self.assertEqual(a, b); m = Meter(10 ** 9); self.assertEqual(N.generate(o, work, new, m), a); self.assertEqual(m.limit, 10 ** 9); old, new = a[0], b[0]

    def test_calls_run_out(self):
        full, t = N.generate(JORDAN, 33); probes = t['epoch_probes_reported']; self.assertGreater(probes, 12); wide = None
        for cells in (0, 1, 5, 12, probes):
            m = Meter(cells * 1000 + 999 + N.RESERVE)
            with self.priced(m, 1000): c, t = N.generate(JORDAN, 33, None, m)
            self.assertEqual((t['plan']['status'], t['epoch_probes_reported']), ('CALL_LIMIT', cells) if cells < probes else ('CONFIRMED', probes)); self.assertEqual(m.limit, cells * 1000 + 999 + N.RESERVE); self.assertLessEqual(m.count, m.limit - N.RESERVE)
            self.assertEqual(verify(JORDAN, c)['interval'], a14_checker.verify(JORDAN, c)['interval']); lo, hi = map(F, c['interval']); self.assertTrue(wide is None or hi - lo <= wide); wide = hi - lo
        self.assertEqual(c, full)
        for limit in (1, N.RESERVE - 1, N.RESERVE):
            m = Meter(limit)
            with self.priced(m, 1): c, t = N.generate(JORDAN, 33, None, m); self.assertEqual((t['plan']['status'], t['epoch_probes_reported'], m.limit), ('CALL_LIMIT', 0, limit)); verify(JORDAN, c)
        first, _ = N.generate(JORDAN, 5); m = Meter(3999 + N.RESERVE)
        with self.priced(m, 1000): c, t = N.generate(JORDAN, 33, first, m)
        self.assertEqual((t['plan']['status'], t['epoch_probes_reported'], c['parent']), ('CALL_LIMIT', 3, first['digest'])); verify(JORDAN, c, first)

    def test_only_this_limit_ends_the_search(self):
        for error in ('ARITHMETIC_BIT_BOUND', 'NONEXACT_OPERAND'):
            m = Meter(N.RESERVE + 10)
            with self.priced(m, 1000, error): self.assertRaisesRegex(M.ArithmeticLimit, error, N.generate, JORDAN, 33, None, m)
            self.assertEqual(m.limit, N.RESERVE + 10)
        with self.priced(Meter(10), 1000): self.assertRaises(M.ArithmeticLimit, N.generate, JORDAN, 33)

    def test_a_job_that_the_delivered_search_loses(self):
        """With 100 000 calls the delivered job ends without a result and the planned one with a certificate, checked twice as always."""
        o = {**case('1/8', 'companion-4')}; p = BASE / 'c4'; p.write_bytes(canonical(o)); total = dict(probes=99, cpu_s=99, wall_s=99, arithmetic_calls=99000000); self.assertRaisesRegex(Invalid, 'WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT', J.execute, p, BASE / 'j4', 33, ops=100000, total=total)
        v = inside('import a15_job as J\nr=J.execute(a[0],a[1],33,ops=100000,total=json.loads(a[2]))\nv=[r["last_status"],json.loads(Path(a[1]).read_bytes())["events"][0]]', p, BASE / 'k4', json.dumps(total)); self.assertEqual(v[0], 'COMMITTED'); seen = v[1]['observations']
        self.assertLess(0, seen['generator_telemetry']['epoch_probes_reported']); self.assertLess(seen['generator_telemetry']['epoch_probes_reported'], 33); self.assertTrue(100000 - N.RESERVE <= seen['generate']['arithmetic']['method_calls'] <= 100000 - N.RESERVE * 3 // 4); verify(o, v[1]['certificate'])

    def test_reserve(self):
        """What comes after the last cell is a small part of the reserve, also with many leaves (a claim of depth 6 has at most 64)."""
        code = '''import a10_arithmetic as M, a17g4_search as N
m = M.Meter(20000000, 8192); last = []; real = N.P.classify
def f(*x): z = real(*x); last.append(m.count); return z
with M.guarded(m):
    import a10_integer, a12_poly, a15_cache
    for x in (a10_integer, a12_poly, a15_cache): x.install(m)
    N.P.classify = f; c, t = N.generate(json.loads(a[0]), 129, None, m)
v = [m.count - last[-1], len(c['leaves'])]'''
        import a17g4_study as Y
        spent = [inside(code, json.dumps({**x['claim'], 'budget': 128})) for x in Y.plan('round1') if Y.label(x) in ('rankone-2-wide', 'vandermonde-2-wide', 'birthdeath-2-coarse')]; self.assertGreater(max(n for _, n in spent), 40); self.assertLess(max(x for x, _ in spent), N.RESERVE // 5)


class Project(unittest.TestCase):
    def test_end_to_end(self):
        """Plan, workspace, decision, project ledger with a Git anchor, one case and the comparison, by command line only."""
        d = BASE / 'e2e'; d.mkdir(); repo = server(d); anchor = ['--anchor-git', f'file://{repo}', '--anchor-branch', 'anchor/main']
        for n in ('p.key', 's.key', 'n.key'): P.D.S.keygen(d / n)
        def ok(*a):
            code, v = command('run', *a); self.assertEqual(code, 0, v); return v
        (d / 'plan0').write_bytes(canonical(S.plan([('Jordan', JORDAN)], ['1/4', '3/4'], 1, 17))); self.assertEqual(command('plan', d / 'plan0', d / 'plan')[0], 0); self.assertEqual(command('plan', d / 'plan0', d / 'plan')[0], 2)
        w = ['--key', d / 's.key']; h = ok('a17d_workspace', 'init', d / 'source', *w, '--plan', d / 'plan')['head']
        for _ in range(2): h = ok('a17d_workspace', 'reserve', d / 'source', *w, '--head', h)['head']; h = ok('a17d_workspace', 'perform', d / 'source', *w, '--head', h)['head']
        unit = S.budget(1, 17); (d / 'request').write_bytes(canonical(dict(budget=unit, profiles=[dict(epochs=1, work=17)], candidates=None))); ok('a17g_cli', 'design', d / 'source', *w, '--head', h, '--request', d / 'request', '--output', d / 'decision'); x = load((d / 'decision').read_bytes(), G.CAP)
        self.assertEqual(x['selected']['plan']['schema'], Q.PLAN); self.assertEqual(x['candidates'][0]['claim']['epsilon'], '1/2')
        (d / 'limits').write_bytes(canonical(unit)); p = [d / 'project', '--key', d / 'p.key', *anchor]; ok('a17g3b_cli', 'create', *p, '--limits', d / 'limits'); pin = ['--decision-pin', x['digest']]; dest = ['--dest-key', d / 'n.key']
        v = ok('a17g3b_cli', 'activate', *p, '--decision', d / 'decision', *pin, '--source', d / 'source', '--source-key', d / 's.key', '--source-head', h, '--dest', d / 'next', *dest)
        n = load((d / 'next/workspace.json').read_bytes(), W.CAP)['head']
        self.assertEqual(refusal(W.read, d / 'next', P.D.S.key_read(d / 'n.key'), n), 'WORKSPACE_PROFILE')
        ok('a17g3b_cli', 'run-case', *p, *pin, *dest, '--dest-head', n); self.assertNotEqual(command('run', 'a17g3b_cli', 'run-case', *p, *pin, *dest, '--dest-head', n)[0], 0)
        n = load((d / 'next/workspace.json').read_bytes(), W.CAP)['head']; e = ok('a17d_workspace', 'inspect', d / 'next', '--key', d / 'n.key', '--head', n); self.assertEqual(([y['status'] for y in e['events']], len(e['comparison']['rows'])), (['COMPLETE'], 1))
        (d / 'candidates').write_bytes(canonical(dict(candidates=x['candidates']))); ok('a17g_cli', 'compare-rounds', d / 'source', *w, '--head', h, '--next-root', d / 'next', '--next-key', d / 'n.key', '--next-head', n, '--request', d / 'candidates', '--output', d / 'rounds')
        self.assertGreater(S.F(load((d / 'rounds').read_bytes(), G.CAP)['rows'][0]['observed_width_reduction']), 0)

    def test_one_ledger_for_both_profiles(self):
        """The project ledger is the same file in both profiles, so one project can limit both. A case of the other profile is refused before its start is counted."""
        d = BASE / 'both'; d.mkdir(); limits = {k: 2 * v for k, v in S.budget(1, 9).items()}; anchor = LocalAnchor(d / 'anchor'); base = (d / 'project', K, anchor); P.create(*base, limits); x = {}
        plan = S.plan([('Jordan', JORDAN)], ['1/4', '3/4'], 1, 9); make = 'import a17g_adaptive as G,a17d_workspace as W\nr=Path(a[0]);h=W.init(r,SK,json.loads(a[1]))["head"]\nfor _ in "xx":h=W.perform(r,SK,W.reserve(r,SK,h)["head"])["head"]\nv=[h,G.decide(r,SK,h,json.loads(a[2]),[dict(epochs=1,work=9)])]'
        x['new'] = inside(make, d / 'new', json.dumps(Q.adopt(plan)), json.dumps(S.budget(1, 9))); h = W.init(d / 'old', SK, plan)['head']
        for _ in 'xx': h = W.perform(d / 'old', SK, W.reserve(d / 'old', SK, h)['head'])['head']
        x['old'] = [h, G.decide(d / 'old', SK, h, S.budget(1, 9), [dict(epochs=1, work=9)])]
        P.activate(*base, d / 'old', SK, *x['old'], x['old'][1]['digest'], d / 'old2', DK)
        self.assertEqual(refusal(P.activate, *base, d / 'new', SK, *x['new'], x['new'][1]['digest'], d / 'new2', DK), 'WORKSPACE_PROFILE')
        ledger = 'import a17g3b_project as P\nfrom a17g3b_anchor import LocalAnchor\nd=Path(a[0]);base=(d/"project",K,LocalAnchor(d/"anchor"))\n'
        act = ledger + 'h,x=json.loads(a[1]);P.activate(*base,d/"new",SK,h,x,x["digest"],d/"new2",DK);v=P.status(*base)'
        s = inside(act, d, json.dumps(x['new'])); self.assertEqual(P.status(*base), s); self.assertEqual([e['status'] for e in s['activations']], ['ACTIVE'] * 2)
        head = lambda n: load((d / n / 'workspace.json').read_bytes(), W.CAP)['head']; run = ledger + 'v=P.run_case(*base,a[1],DK,a[2])'
        self.assertEqual(refusal(P.run_case, *base, x['new'][1]['digest'], DK, head('new2')), 'WORKSPACE_PROFILE'); self.assertEqual(inside(run, d, x['old'][1]['digest'], head('old2')), 'REFUSED:WORKSPACE_PROFILE')
        self.assertEqual(P.status(*base), s); P.run_case(*base, x['old'][1]['digest'], DK, head('old2')); inside(run, d, x['new'][1]['digest'], head('new2')); self.assertEqual([e['started'] for e in P.status(*base)['activations']], [1, 1])


if __name__ == '__main__': unittest.main()
