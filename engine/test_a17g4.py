"""Tests of the planned-search profile. Commands run as users run them: in their own process, in a private copy."""
import ast, contextlib, gzip, io, json, os, random, shutil, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
import a10_arithmetic as M, a14_checker, a9_search, a17g4_range as C, a15_job as J, a17g2j_run as R, a17g2j_search, a17g3b_project as P, a17g4_profile as Q, a17g4_search as N, a17g4_shadow as X, a17g4_study as Y
from a9_partition import verify
from a17g3b_anchor import LocalAnchor
from cg_contract import F, Invalid, canonical, load, parse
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
        self.assertEqual({p.stat().st_mode & 0o777 for p in DIR.rglob('*') if p.is_file()}, {0o444}); self.assertEqual(DIR.stat().st_mode & 0o777, 0o700)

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

    def test_termination_is_passed_on(self):
        """SIGTERM goes to one process only. The command gets it, may end in its own way, and nothing is left."""
        ready = 'import signal,sys,time,pathlib\nn=pathlib.Path(sys.argv[1]);me=pathlib.Path(__file__)\n'
        for body, status, text in ((ready + 'n.write_text("ready");time.sleep(60)', 143, 'ready'), (ready + 'def f(*_):n.write_text("files there" if me.exists() else "files gone");sys.exit(7)\nsignal.signal(signal.SIGTERM,f);n.write_text("ready");time.sleep(60)', 7, 'files there')):
            note, p = self.fake(body); end = time.monotonic() + 30
            while not (note.exists() and note.read_text()) and time.monotonic() < end: time.sleep(.01)
            p.send_signal(signal.SIGTERM); p.communicate(timeout=30); self.assertEqual((p.returncode, note.read_text(), self.left(note)), (status, text, []))

    def test_signals_while_the_command_starts_and_after_it(self):
        real = subprocess.Popen; seen = []; before = [signal.signal(n, f) for n, f in ((signal.SIGTERM, lambda *_: seen.append('mine')), (signal.SIGINT, lambda *_: seen.append('mine')))]; mine = [signal.getsignal(n) for n in (signal.SIGTERM, signal.SIGINT)]
        def start(*a, **k): os.kill(os.getpid(), signal.SIGTERM); return real([sys.executable, '-c', 'import time;time.sleep(30)'], **k)
        try:
            with mock.patch.object(subprocess, 'Popen', start): self.assertEqual(Q.run('a17g_cli', []), -signal.SIGTERM)
            self.assertEqual((seen, [signal.getsignal(n) for n in (signal.SIGTERM, signal.SIGINT)]), ([], mine))
        finally: signal.signal(signal.SIGTERM, before[0]); signal.signal(signal.SIGINT, before[1])

    def test_the_interpreter_is_isolated(self):
        note, p = self.fake('import sys,pathlib;f=sys.flags;pathlib.Path(sys.argv[1]).write_text(str([f.ignore_environment,f.no_site,f.no_user_site,f.dont_write_bytecode]))'); p.communicate(); self.assertEqual(note.read_text(), '[1, 1, 1, 1]')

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
        real = N.classify
        def f(*a):
            self.assertLess(meter.count, meter.limit)        # the native kernels take limit - count as an unsigned number
            if meter.count + price > meter.limit: meter.count = meter.limit; raise M.ArithmeticLimit(error)
            meter.count += price; return real(*a)
        return mock.patch.object(N, 'classify', f)

    def test_same_as_the_delivered_search(self):
        """The same certificates here. Over all stored claims the study counts how often: A17g4_REVISIT_4.json."""
        few = lambda t: (t['epoch_probes_reported'], t['plan']['status'], t['plan']['refused'])
        for o in (JORDAN, {**case('1/3'), 'budget': 9}, known('dense8-3-coarse')):
            old = new = None
            for work in (7, 7, 33):
                a, b = a17g2j_search.generate(o, work, old), N.generate(o, work, new); self.assertEqual((a[0], few(a[1])), (b[0], few(b[1]))); m = Meter(10 ** 9); self.assertEqual(N.generate(o, work, new, m), b); self.assertEqual(m.limit, 10 ** 9); old, new = a[0], b[0]
        o = case('1/8', 'companion-4'); a, b = (f(o, 7)[0]['interval'] for f in (a17g2j_search.generate, N.generate)); self.assertLess(F(b[1]) - F(b[0]), F(a[1]) - F(a[0]))        # three of the seven probes were vain hopes for the bank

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
        self.assertRaisesRegex(Invalid, 'INTERVAL|DIGEST', N.generate, JORDAN, 33, {**first, 'interval': ['0', '1']}, m)        # a parent is checked before it is used

    def test_only_this_limit_ends_the_search(self):
        for error in ('ARITHMETIC_BIT_BOUND', 'NONEXACT_OPERAND'):
            m = Meter(N.RESERVE + 10)
            with self.priced(m, 1000, error): self.assertRaisesRegex(M.ArithmeticLimit, error, N.generate, JORDAN, 33, None, m)
            self.assertEqual(m.limit, N.RESERVE + 10)
        with self.priced(Meter(10), 1000): self.assertRaises(M.ArithmeticLimit, N.generate, JORDAN, 33)

    def test_a_job_that_the_delivered_search_loses(self):
        """With 70 000 calls the delivered job ends without a result and the planned one with a certificate, checked twice as always."""
        o = {**case('1/8', 'companion-4')}; p = BASE / 'c4'; p.write_bytes(canonical(o)); total = dict(probes=99, cpu_s=99, wall_s=99, arithmetic_calls=99000000); self.assertRaisesRegex(Invalid, 'WORKER_ERROR:2:ArithmeticLimit: ARITHMETIC_OP_LIMIT', J.execute, p, BASE / 'j4', 33, ops=70000, total=total)
        v = inside('import a15_job as J\nr=J.execute(a[0],a[1],33,ops=70000,total=json.loads(a[2]))\nv=[r["last_status"],json.loads(Path(a[1]).read_bytes())["events"][0]]', p, BASE / 'k4', json.dumps(total)); self.assertEqual(v[0], 'COMMITTED'); seen = v[1]['observations']
        self.assertLess(0, seen['generator_telemetry']['epoch_probes_reported']); self.assertLess(seen['generator_telemetry']['epoch_probes_reported'], 33); self.assertLessEqual(seen['generate']['arithmetic']['method_calls'], 70000 - N.RESERVE * 3 // 4); self.assertLessEqual(max(seen[r]['arithmetic']['method_calls'] for r in ('verify', 'independent')), 70000); verify(o, v[1]['certificate'])

    def test_reserve(self):
        """What comes after the last cell is a twentieth of the reserve, also with many leaves (a claim of depth 6 has at most 64)."""
        code = WORKER + '''last = []; real = N.classify
def f(*x): z = real(*x); last.append(m.count); return z
N.classify = f; m = M.Meter(20000000, 8192)
with worker(m): c, t = N.generate(json.loads(a[0]), 129, None, m)
v = [m.count - last[-1], len(c['leaves'])]'''
        spent = [inside(code, json.dumps({**x['claim'], 'budget': 128})) for x in Y.plan('round1') if Y.label(x) in ('rankone-2-wide', 'vandermonde-2-wide', 'birthdeath-2-coarse')]; self.assertGreater(max(n for _, n in spent), 40); self.assertLess(20 * max(x for x, _ in spent), N.RESERVE)


WORKER = '''import a10_arithmetic as M, a17g4_search as N
from contextlib import contextmanager
@contextmanager
def worker(m):
    with M.guarded(m):
        import a10_integer, a12_poly, a15_cache
        for x in (a10_integer, a12_poly, a15_cache): x.install(m)
        yield
'''


def known(name): return next(x['claim'] for p in ('scaled', 'round1', 'round2', 'round3', 'round4') for x in Y.plan(p) if Y.label(x) == name)


class ProcessorTime(unittest.TestCase):
    """A search that knows the CPU seconds of its worker. Found after round 3, where one job had used 3.9985 of its 4 s."""
    def timed(self, name, clock, seconds=4, previous='null'):
        """The search of a worker with a clock made by hand: `clock` is an expression in i, the number of the reading."""
        return inside(WORKER + f'''import itertools
i = itertools.count(); N.seconds = lambda: {seconds}; N.process_time = lambda: (lambda i: {clock})(next(i)); m = M.Meter(2000000, 8192); bank = []; real = N.W.Shadow
def shadow(*x): z = real(*x); bank.append(m.count); return z
N.W.Shadow = shadow; o, old = json.loads(a[0]), json.loads(a[1])
with worker(m): c, t = N.generate(o, 33, old, m)
q = N.parse(o); v = dict(certificate=c, plan=t['plan'], probes=t['epoch_probes_reported'], bank=bank[0], bill=N.bill(q, c['bank'], {{N.L.key(x['path']): x['proof'] for x in c['leaves'] if x['proof']['tag'] != 'UNKNOWN'}}))''', json.dumps(known(name)), previous)

    def test_time_runs_out(self):
        """Each reading is 0.05 s after the last, but for the first two: the longest probe takes 0.05 s, and none begins later than 0.1 s before 7/8 of the time."""
        o = known('tournament-3-wide'); full = self.timed('tournament-3-wide', '0.0'); self.assertNotEqual(full['plan']['status'], 'TIME_LIMIT'); self.assertGreater(full['probes'], 9)
        for seconds, probes in ((1, 8), (.5, 3), (.1, 1), (.05, 0)):
            z = self.timed('tournament-3-wide', '0.05 * max(i - 1, 0)', seconds); self.assertEqual(z['plan']['status'], 'TIME_LIMIT'); self.assertEqual(z['probes'], probes); self.assertEqual(verify(o, z['certificate'])['interval'], a14_checker.verify(o, z['certificate'])['interval'])
        self.assertEqual(self.timed('tournament-3-wide', '0.05 * max(i - 1, 0)', None)['certificate'], full['certificate'])
        with mock.patch.object(N, 'seconds', lambda: 1e-9): self.assertEqual(N.generate(o, 9), N.generate(o, 9, None, None)); self.assertEqual(N.generate(o, 9)[1]['plan']['status'], 'WORK_LIMIT')        # only the worker of a job has a meter and needs a net

    def test_forecast_for_the_verifiers(self):
        """The bank took 1 s here and the verifiers may use 3 of their 4 s: three times its calls. With a fast clock the forecast changes nothing."""
        slow, fast = '1.0 * (i > 0)', '0.001 * (i > 0)'; z = self.timed('birthdeath-5-wide', slow); self.assertEqual(z['plan']['status'], 'VERIFIER_LIMIT'); self.assertGreater(z['probes'], 3); self.assertLessEqual(z['bill'], 3 * z['bank'])
        full = self.timed('birthdeath-5-wide', fast); self.assertGreater(full['bill'], 3 * z['bank']); self.assertEqual(full['certificate'], self.timed('birthdeath-5-wide', '0.0', None)['certificate'])
        self.assertNotEqual(self.timed('birthdeath-5-wide', slow, previous=json.dumps(z['certificate']))['plan']['status'], 'VERIFIER_LIMIT')        # a later epoch makes no bank: no forecast

    def test_limit_of_the_worker(self):
        """The seconds are those the worker sets. A search that needs more of them on most hosts ends by itself and is not killed."""
        self.assertEqual(inside('import resource, a17g4_search as N\nv = [N.seconds()]\nresource.setrlimit(resource.RLIMIT_CPU, (7, 7)); v.append(N.seconds())')[1], 7)
        p = BASE / 'slow'; p.write_bytes(canonical(known('tournament-8-narrow'))); r = subprocess.run([sys.executable, '-ESsB', str(DIR / 'a15_worker.py'), 'generate', '256', '2', str(8 * 1024 ** 2), '2000000', '8192', str(p), '-', '33'], capture_output=True); self.assertEqual(r.returncode, 0, r.stderr); verify(known('tournament-8-narrow'), json.loads(r.stdout)['result']['certificate'])


class BadlyScaled(unittest.TestCase):
    """Entries of very different size: where the search of round 2 lost jobs that the delivered search does not lose, and hoped in vain."""
    def search(self, o, limit=2000000, change='', work=33):
        """The search of a worker, then both verifiers with the same limit."""
        return inside(WORKER + change + '''
m = M.Meter(int(a[1]), 8192); o = json.loads(a[0])
with worker(m): c, t = N.generate(o, int(a[2]), None, m)
v = dict(certificate=c, plan=t['plan'], probes=t['epoch_probes_reported'], calls=m.count, limit=m.limit)''', json.dumps(o), limit, work)

    def checked(self, o, c, limit=2000000):
        out = []
        for mode in ('verify', 'independent'):
            out.append(inside('''import a10_arithmetic as M
m = M.Meter(int(a[2]), 8192)
with M.guarded(m):
    import a10_integer; a10_integer.install(m)
    if a[3] == 'verify': import a11_native, a9_partition as V; a11_native.install(m)
    else: import a14_checker as V
    try: v = V.verify(json.loads(a[0]), json.loads(a[1]))['interval']
    except M.ArithmeticLimit as e: v = str(e)''', json.dumps(o), json.dumps(c), limit, mode))
        return out

    def test_a_job_that_only_the_delivered_search_finished(self):
        """The first finding of the review, with the limits of a job: planning alone used up the calls."""
        o = known('stiff-5-wide'); p = BASE / 'stiff'; p.write_bytes(canonical(o)); total = dict(probes=99, cpu_s=99, wall_s=99, arithmetic_calls=99000000); old = J.execute(p, BASE / 'stiff-j', 33, total=total)
        new = inside('import a15_job as J\nv=J.execute(a[0],a[1],33,total=json.loads(a[2]))', p, BASE / 'stiff-k', json.dumps(total)); a, b = (F(x['interval'][1]) - F(x['interval'][0]) for x in (old, new)); self.assertLess(b, a)
        loose = self.search(o, change='class Old(N.L.Shadow): ties = (); unsettled = tests = 0\nN.W.Shadow = Old\n'); self.assertEqual((loose['plan']['status'], loose['probes']), ('CALL_LIMIT', 0))         # with the shadow of round 2 the net alone would save the job, not its result

    def test_exact_signs(self):
        """The integers give the sign of G.schur, for real and complex matrices, all half widths and both directions; and the shadow says 1 or -1 only where it is right."""
        g = random.Random(4); seen = {}
        for x in [x for x in C.plan('explore') if x['n'] < 6][:24] + [dict(claim=known(n)) for n in ('smoke_q-3-wide', 'tournament-5-narrow', 'ginzburg-3-few')]:
            q = parse(x['claim']); s = X.Shadow(q); e = X.Exact(q); x0, x1, y0, y1 = q.domain; k = 2 << q.depth
            for _ in range(12):
                u, w = g.randrange(k + 1), g.randrange(k + 1); a, way, axis = g.randrange(q.depth + 1), g.choice((-1, 0, 1)), g.randrange(2); half, step = (s.hy, e.dy) if axis else (s.hx, e.dx); d = way * ((y1 - y0 if axis else x1 - x0) / (2 << a)) ** 2
                real = X.L.G.schur(X.L.G.gram(q, (x0 + u * (x1 - x0) / k, y0 + w * (y1 - y0) / k), d)) is None; self.assertEqual(e.positive(u, w, way * (step << (q.depth - a)) ** 2), real)
                f = s.definite(u, w, s.e2 + way * half ** 2 / 4 ** a, s.e2 + half ** 2 / 4 ** a); self.assertIn(f, (0, 1 if real else -1)); seen[f, real] = seen.get((f, real), 0) + 1
                self.assertEqual(s.clear(u, w, *[(axis, a)] * (way != 0), way=way or 1), real)
        self.assertGreater(min(seen[1, True], seen[-1, False]), 60); self.assertGreater(sum(n for (f, _), n in seen.items() if f == 0), 3)

    def test_margin(self):
        """Too close to call is what differs by about 1e-13 of the column, not more; and the rounding of eps^2 less the half widths counts too."""
        flat = dict(known('stiff-2-wide'), matrix=[[['1', '0'], ['0', '0']], [['0', '0'], ['2000', '0']]], domain=['-1', '1', '-1', '1']); s = X.Shadow(parse(flat)); self.assertEqual([s.definite(64, 64, 1 + d, 1) for d in (-1e-10, -1e-15, 1e-15, 1e-10)], [1, 0, 0, -1])
        o = dict(flat, matrix=[[['0', '0']] * 2] * 2, epsilon='41/9', domain=['-1', '1', '-40/9', '40/9']); s = X.Shadow(parse(o)); self.assertLess(s.e2 - s.hx ** 2 - s.hy ** 2, 0); self.assertFalse(s.clear(64, 64, (0, 0), (1, 0), way=-1))        # exactly 0, in floating point a little less

    def test_few_metered_calls(self):
        """The signs cost none; what is counted are the sides of the boxes, a dozen calls for each."""
        q = parse(known('dense7-8-coarse')); m = M.Meter(2000000, 8192)
        with M.guarded(m): s = X.Shadow(q); made = m.count; [s.sign(i, j) for i in range(0, 129, 16) for j in range(0, 129, 16)]; signs = m.count; [s.tag(k) for k in N.L.every(6)]
        self.assertLess(made, 20); self.assertEqual(signs, made); self.assertLess(m.count, 13 * 769)

    def test_ties_have_a_budget(self):
        o = known('tournament-2-narrow'); q = parse(o); s = X.Shadow(q); tags = {k: s.tag(k) for k in N.L.every(6)}; self.assertGreater(len(s.ties), 5); self.assertEqual(s.unsettled, 0); d = a17g2j_search.L.Shadow(q); self.assertEqual(tags, {k: d.tag(k) for k in N.L.every(6)})
        with mock.patch.object(X.Exact, 'positive', side_effect=AssertionError): self.assertEqual({k: s.tie(*k[:2], (), 1, k[2]) for k in s.ties}, s.ties)        # settled once
        two = X.Shadow(parse({**o, 'matrix': [[['0', '0'], ['1', '0']], [['1', '0'], ['0', '0']]], 'epsilon': '2', 'domain': ['-2', '2', '-1', '1']}))       # one point, three half widths: 1 against 4, 4 - 4 and 4 - 1
        self.assertEqual([two.tie(64, 64, x, -1, 4. - y) for x, y in (((), 0), (((0, 0),), 4), (((1, 0),), 1))], [False, True, False])
        with mock.patch.object(X, 'TIES', 3 * s.exact.price):
            few = X.Shadow(q); [few.tag(k) for k in N.L.every(6)]; self.assertEqual(len(few.ties), 3); self.assertGreater(few.unsettled, 0)
        with mock.patch.object(X, 'TIES', 0):                                       # then the sign in floating point, right here: eigenvalues 1 and -1, eps 1
            none = X.Shadow(parse({**o, 'matrix': [[['0', '0'], ['1', '0']], [['1', '0'], ['0', '0']]], 'epsilon': '1/2', 'domain': ['-2', '2', '-2', '2']})); self.assertEqual([none.tie(t, 64, (), 1, .25) for t in (0, 32, 64)], [True, False, True]); self.assertEqual((none.unsettled, none.ties), (3, {}))
        big = X.Exact(parse(next(x['claim'] for x in C.plan('explore') if x['n'] == 8 and x['span'] == 44))).price; self.assertGreater(big, 3 * X.Exact(parse(known('tournament-8-wide'))).price); self.assertGreater(X.TIES / X.Exact(parse(known('tournament-8-wide'))).price, 5000)

    def test_exact_before_it_is_rounded(self):
        """Differences keep their digits beside large numbers, and nothing leaves the range of floating point on the way."""
        a = F(10) ** 40 + F(1, 3); self.assertEqual((X.apart(a, F(10) ** 40), X.apart(-a, -F(10) ** 40), X.apart(a, a), X.apart(a, F(10) ** 40, 3)), (1 / 3, -1 / 3, 0.0, 1 / 24)); m, e = X.split(10 ** 900, 3); self.assertTrue(.5 <= m <= 2); self.assertEqual(X.split(0, 7)[0], 0)
        p = [(F(1, 3), F(-2)), (F(10) ** 60, F(0)), (F(0), F(5, 7)), (F(-1), F(1, 10 ** 50))]; c = F(10) ** 9 + F(1, 7), F(-3, 11); t = X.moved(p, c, -4); w = F(3, 5), F(-1, 2); mul, add = X.P.mul, X.P.add
        z = add(c, (w[0] / 16, w[1] / 16)); exact = (F(0), F(0)); near = (F(0), F(0))
        for x in reversed(p): exact = add(mul(exact, z), x)
        for x in reversed(t): near = add(mul(near, w), tuple(F(m) * F(2) ** e for m, e in x))
        for x, y in zip(exact, near): self.assertLess(abs(x - y), abs(x) / 10 ** 14)

    def test_numbers_beyond_floating_point(self):
        """Found after round 3: the squares of the coefficients of a vector ended the search with an OverflowError. The delivered search has no such numbers."""
        for n, e in ((8, 25), (8, 46), (4, 46)):
            o = dict(known('stiff-2-wide'), matrix=[[[str(i + 1 if i == j else 10 ** e if j == i + 1 else 0), '0'] for j in range(n)] for i in range(n)], domain=['-4', str(n + 4), '-6', '6'], epsilon='1/2')
            with self.subTest(n=n, e=e): z = self.search(o); self.assertEqual(self.checked(o, z['certificate']), [z['certificate']['interval']] * 2); self.assertGreater(z['plan']['tests'], 0)
        big = {**known('tournament-3-wide')}; small = {**big}
        for o, k in ((big, F(10) ** 40), (small, F(1, 10 ** 40))): o['matrix'] = [[[str(k * F(v)) for v in x] for x in r] for r in o['matrix']]; o['epsilon'] = str(k * F(o['epsilon'])); o['domain'] = [str(k * F(v)) for v in o['domain']]
        tags = [[X.Shadow(parse(o)).tag(k) for k in N.L.every(6)] for o in (known('tournament-3-wide'), big, small)]; self.assertEqual(tags[0], tags[1]); self.assertEqual(tags[0], tags[2])
        q = parse(known('birthdeath-3-few')); s = X.Shadow(q, N.P.PG.candidates(q)); inf = float('inf'); self.assertRaises(OverflowError, X.within, inf); self.assertRaises(OverflowError, X.within, inf - inf); self.assertEqual(X.within(1.5), 1.5)
        for e, usable in ((100, True), (200, False)):                              # v = 1 + z / 10^e, r = 0: the square of the leading coefficient must be a number
            v = s.scaled(([[(F(1), F(0)), (F(1, 10 ** e), F(0))]], [[(F(0), F(0))]], [[(F(-10 ** e), F(0))]], [None]), (F(0), F(0)), 0); self.assertEqual(v[0][0][1] is not None, usable); self.assertTrue(s.bounded(v, s.edges((0, 0, 0, 0))))
        for m in (F(10) ** 400, F(1, 10 ** 400)):                                 # a common factor of vector and residual is no reason to leave the range
            v = s.scaled(([[(m, F(0)), (m, F(0))]], [[(m / 100, F(0))]], [None], [None]), (F(0), F(0)), 0); self.assertTrue(all(s.bounded(v, b) and s.bernstein(v, b) for b in [(-.1, .1, -.1, .1)]))
        inside_ = next(k for k in N.L.every(6) if s.polynomial(k))
        with mock.patch.object(X.Shadow, 'bounded', side_effect=OverflowError): self.assertTrue(s.polynomial(inside_))                    # the nine points decide
        self.assertRaises(OverflowError, s.bounded, ([([inf], None)], [([1.0], None)]), s.edges(inside_)); self.assertRaises(OverflowError, s.bernstein, ([([inf], None)], [([1.0], None)]), s.edges(inside_))

    def test_a_small_domain_beside_a_large_entry(self):
        """Found after round 3: all signs were noise, 20 of 33 hopes in vain, and the interval wider than the delivered one."""
        o = dict(known('stiff-2-wide'), matrix=[[['-600', '0'], ['-1/125000000000', '0']], [['0', '0'], ['94000', '0']]], epsilon='1/200000000', domain=['-6000000001/10000000', '-5999999999/10000000', '-1/10000000', '1/10000000'], budget=64)
        q = parse(o); bank = N.P.PG.candidates(q); s, d = X.Shadow(q, bank), a17g2j_search.L.Shadow(q, bank); wrong = [0, 0]
        for k in N.L.every(6):
            real = N.P.classify(q, bank, N.L.box(q, k), N.S.counters())['tag'] != 'UNKNOWN'
            for i, x in enumerate((s, d)): wrong[i] += (x.tag(k) in ('INSIDE', 'OUTSIDE')) != real
        self.assertEqual(wrong[0], 0); self.assertGreater(wrong[1], 50); wide = lambda c: F(c['interval'][1]) - F(c['interval'][0]); self.assertLessEqual(wide(N.generate(o, 33)[0]), wide(a9_search.generate(o, 33)[0])); self.assertGreater(wide(a17g2j_search.generate(o, 33)[0]), wide(a9_search.generate(o, 33)[0]))

    def test_descents_end(self):
        """Found in the rows of round 4: rows that differ by powers of 1000, up to 200 000 steps for a box, no vector. What the longest successful descent finds is found."""
        steps = [0]; worst = N.X.Problem.worst
        def count(g, v): steps[0] += 1; return worst(g, v)
        with mock.patch.object(N.X.Problem, 'worst', count):
            for name, box, low, high, found in (('rates-8-few', (3, 4, 3, 1), 12000, N.STEPS, True), ('steep-5-few', (2, 0, 4, 9), N.STEPS // 2, N.STEPS + 2000, False)):
                q = parse(known(name)); b = N.L.box(q, box); n = N.S.counters(); steps[0] = 0; leaf = N.offer(q, b, n); used = steps[0]; self.assertEqual(leaf is not None, found); self.assertTrue(low < used < high, used); self.assertEqual((n['offered'], sum(n['results'].values())), (1, 1))
                steps[0] = 0; self.assertEqual(N.P.offer(q, b, N.S.counters()), leaf); self.assertTrue(steps[0] == used if found else steps[0] > 5 * used)
                steps[0] = 0; self.assertEqual(N.classify(q, [], b, n), leaf or N.S.UNKNOWN); self.assertEqual((n['offered'], steps[0]), (2, used))

    def test_no_vain_hope_for_a_constant_vector(self):
        """CG-F92 at the centre and in the middle of the four sides: no box with such a leaf is given up, and most vain hopes are."""
        q = parse(known('steep-5-few')); s = X.Shadow(q); boxes = [k for k in N.L.every(6) if s.tag(k) in ('INSIDE', 'OPEN')]; middle = [k for k in boxes if not s.clear((2 * k[1] + 1) << (6 - k[0]), (2 * k[3] + 1) << (6 - k[2]), (0, k[0]), (1, k[2]), way=-1)]
        left = [k for k in middle if s.vector(k)]; self.assertLess(len(left), len(middle) * 3 // 5); self.assertTrue(all(k in middle for k in boxes if s.vector(k)))
        for k in middle:                                                           # the exact statement of A17g2h at the same four points
            box = N.L.box(q, k); h = (box[1] - box[0]) / 2, (box[3] - box[2]) / 2; self.assertEqual(s.vector(k), not any(N.X.excluded(q, box, p) for p in ((h[0], 0), (-h[0], 0), (0, h[1]), (0, -h[1]))))
        q = parse(known('graded-3-coarse')); s = X.Shadow(q); self.assertFalse(any(s.vector(k) for k in N.L.every(6)))       # too large for eps, all of them; for 64 only the centre tells
        for name in ('steep-5-few', 'hatano-5-narrow', 'gear-3-few', 'far-3-wide'):
            q = parse(known(name)); s = X.Shadow(q); c = N.generate(known(name), 33)[0]; keys = [N.L.key(x['path']) for x in c['leaves'] if x['proof'].get('method') == 'VECTOR']; self.assertTrue(keys); self.assertTrue(all(map(s.vector, keys)))
        self.assertLess(N.generate(known('steep-5-few'), 33)[1]['plan']['refused']['INSIDE'], 6)          # 18 before

    def test_hopes_for_the_bank_are_the_tests_of_the_classifier(self):
        """The image of poly_cert.prove and coupled_bernstein.prove in floating point: no box is given up that they certify, and nearly none is hoped for that they refuse."""
        both = same = 0; only = dict(P=0, B=0, both=0)
        for name in ('graded-3-coarse', 'superdiag-3-wide', 'mixed-3-coarse', 'birthdeath-3-few', 'rankone-5-wide'):
            q = parse(known(name)); basis = N.P.a8_basis.propose(q); bank = N.P.PG.candidates(q, canonical(basis) if basis is not None else None); s = X.Shadow(q, bank)
            for k in N.L.every(q.depth)[::11]:
                b = N.L.box(q, k); f = s.edges(k); p, r = (any(t.prove(q, b, w) for w in bank) for t in (N.P.P, N.P.B)); only['both' if p and r else 'P' if p else 'B'] += p or r; self.assertTrue(s.polynomial(k) or not (p or r))
                for w, v in zip(bank, s.vectors):
                    for image, exact in ((s.bounded(v, f), N.P.P.prove(q, b, w)), (s.bernstein(v, f), N.P.B.prove(q, b, w))): self.assertTrue(image or not exact, (name, k)); both += exact; same += image == exact
                m = [all(s.works(*x) >> i & 1 for x in s.lattice(k)) for i in range(len(bank))]; before = s.tests; s.polynomial(k); self.assertEqual(s.tests - before, sum(m))         # only the vectors that work at the nine points are tested
        self.assertGreater(both, 300); self.assertGreater(same, 2100); self.assertGreater(min(only['B'], only['both']), 0, only)
        q = parse({**known('stiff-3-wide'), 'matrix': [[[x, '0'] for x in r] for r in [['3', '-750000', '-100000'], ['-1/1000000', '-1', '1/40'], ['-3/400000', '20', '2']]], 'epsilon': '1/2', 'domain': ['-4', '4', '-4', '4']}); w = N.P.PG.candidates(q); k = (2, 1, 4, 8); b = N.L.box(q, k)       # rare: a box that only poly_cert certifies
        self.assertEqual([any(t.prove(q, b, x) for x in w) for t in (N.P.P, N.P.B)], [True, False]); self.assertTrue(X.Shadow(q, w).polynomial(k)); q, bank = parse(known(name)), bank
        s.tests = X.TESTS; r = X.Shadow(q, bank); d = a17g2j_search.L.Shadow(q, bank); K = N.L.every(q.depth); self.assertEqual([s.polynomial(k) for k in K], [d.polynomial(k) for k in K]); self.assertNotEqual([r.polynomial(k) for k in K], [d.polynomial(k) for k in K]); self.assertEqual(s.tests, X.TESTS); self.assertGreater(r.tests, 0)

    def test_fewer_vain_probes(self):
        o = known('stiff-2-wide'); c, t = N.generate(o, 33); d, u = a17g2j_search.generate(o, 33); self.assertLess(t['plan']['refused']['INSIDE'], u['plan']['refused']['INSIDE']); self.assertLess(F(c['interval'][1]) - F(c['interval'][0]), F(d['interval'][1]) - F(d['interval'][0]))

    def test_every_limit_gives_a_checked_certificate(self):
        """Whatever the limit of calls: the search ends with a certificate, and both verifiers finish with the same limit."""
        seen = set()
        for name, limits in (('stiff-5-wide', (30000, 60000, 90000, 200000)), ('mixed-3-coarse', (20001, 25000, 40000)), ('graded-5-few', (90000, 250000)), ('mixed-5-coarse', (300000,)), ('tournament-8-narrow', (500000, 1200000))):
            o = known(name)
            for limit in limits:
                with self.subTest(name, limit=limit): z = self.search(o, limit); seen.add(z['plan']['status']); self.assertLessEqual(z['calls'], limit); self.assertEqual(self.checked(o, z['certificate'], limit), [z['certificate']['interval']] * 2)
        self.assertLessEqual({'CALL_LIMIT', 'VERIFIER_LIMIT'}, seen)


class Bill(unittest.TestCase):
    """What the verifiers need for a certificate, bounded before it is sealed."""
    def test_prices(self):
        """Each price is measured again on dense matrices, for both verifiers: never below, and not far above the dearest one."""
        code = '''import a10_arithmetic as M, a17g4_study as Y
from cg_contract import F, canonical, parse
import a8_basis, poly_generate as PG, a17g2h_search as S, a17g2j_plan as L, a9_partition as V, a14_checker as I, cg_verify, poly_cert, coupled_bernstein, a10_integer, a11_native
import random
n = int(a[0]); g = random.Random(n); r = lambda: str(F(g.choice([-1, 1]) * g.randint(1, 97), g.choice([89, 97, 101, 103])))
o = lambda A, d, e: dict(schema='cg-a3-claim-v1', matrix=A, domain=d, epsilon=e, depth=6, budget=64, target_unknown='1/3'); A = [[[r(), r()] for _ in range(n)] for _ in range(n)]
far, near = o(A, ['1000/7', '1007/7', '500/3', '521/3'], '1/7'), o(A, ['-3', '4', '-7/2', '7/2'], '100'); U = [[F(x) for x in row] for row in PG.householder_hint(n)]; N = [[F(2, 7) if i == j else F(i + 1, 7) if j == i + 1 else F(0) for j in range(n)] for i in range(n)]
chain = o([[[str(sum(U[i][k] * N[k][l] * U[j][l] for k in range(n) for l in range(n))), '0'] for j in range(n)] for i in range(n)], ['-3', '4', '-7/2', '7/2'], '1/3'); v = {}
caches = [f for x in (cg_verify, poly_cert, coupled_bernstein, I) for f in vars(x).values() if hasattr(f, 'cache_clear')]
bank = {k: (lambda b: list(reversed(PG.candidates(parse(x), canonical(b) if b is not None else None))))(a8_basis.propose(parse(x))) for k, x in (('BASE', near), ('BASIS', chain))}
grid = [L.key(''.join(p)) for p in __import__('itertools').product('01', '23', '01', '23', '01', '23')]; names = [''.join(p) for p in __import__('itertools').product('01', '23', '01', '23', '01', '23')]
for mode in 'VI':
    m = M.Meter(20000000, 32768)
    with M.guarded(m):
        k = a10_integer.install(m); caches.append(k['real_gram'])
        if mode == 'V': a11_native.install(m)
        def cost(f, fresh=True):
            if fresh: [c.cache_clear() for c in caches]
            b = m.count; f(); return m.count - b
        q, p = parse(far), parse(near); b0, b1 = L.box(q, (2, 0, 2, 0)), L.box(p, (2, 0, 2, 0)); w = dict(tag='INSIDE', method='VECTOR', witness=[[f'{i + 1}/97', f'{2 * i + 1}/89'] for i in range(n)])
        leaf = lambda q, b, x: cost(lambda: cg_verify.check_leaf(q, b, x) if mode == 'V' else I.leaf(q, b, x, None)); again = lambda q, b, x: cost(lambda: cg_verify.check_leaf(q, b, x), False)
        for t in ('AFFINE', 'BERNSTEIN22'):
            x = dict(tag='OUTSIDE', method=t); y = leaf(q, b0, x); v[mode + t] = y if mode == 'I' else again(q, b0, x)
            if mode == 'V': v['CORNER'] = (y - v[mode + t]) / 4
        v[mode + 'VECTOR'] = leaf(p, b1, w)
        def ask(f):
            try: f()
            except ValueError: pass
        for t, f in (('POLY_VECTOR', poly_cert), ('COUPLED_BERNSTEIN', coupled_bernstein)):
            for c in bank['BASE']:          # every vector of the bank; the verifier with caches has read it before
                [x.cache_clear() for x in caches]; z = I.witness(p, canonical(c)); poly_cert._prepared(p, canonical(c))
                v[mode + t] = max(v.get(mode + t, 0), cost(lambda: f.prove(p, b1, c) if mode == 'V' else ask(lambda: I.leaf(p, b1, dict(tag='INSIDE', method=t, proof=0), [z])), False))
        for t, x in (('BASE', near), ('BASIS', chain)): s = S.seal(x, parse(x), bank[t], {k: dict(tag='UNKNOWN', method='NONE') for k in names}, None); v[mode + t] = cost(lambda: (V if mode == 'V' else I).verify(x, s))
'''
        for n in range(1, 9):
            v = inside(code, n, folder=Q.ROOT); i = n - 1
            with self.subTest(n=n):
                self.assertEqual(v['CORNER'], N.CORNER[i])
                for t in N.SHARED: self.assertEqual((v['V' + t], v['I' + t]), (N.SHARED[t][i], N.ALONE[t][i]))
                for t in N.EITHER: x = max(v['V' + t], v['I' + t]); self.assertLessEqual(x, N.EITHER[t][i]); self.assertGreater(x, N.EITHER[t][i] * (.95 if n > 4 else .3))
                for t, y in (('BASE', N.BASE), ('BASIS', N.BASIS)): x = max(v['V' + t], v['I' + t]); self.assertLessEqual(x, y[i]); self.assertGreater(x, y[i] * .95)

    def test_enough_for_every_stored_certificate(self):
        """The calls that both verifiers needed in the runs of the study, at most the bill."""
        n = 0
        for f in Y.STORED:
            for r in map(json.loads, gzip.decompress((Q.ROOT / f).read_bytes()).splitlines()):
                for m in ('planned', 'delivered') if 'runs' in r else ():
                    x = r['runs'][m]
                    if x['status'] != 'COMPLETE': continue
                    c = x['certificate']; bill = N.bill(parse(r['claim']), c['bank'], {N.L.key(y['path']): y['proof'] for y in c['leaves'] if y['proof']['tag'] != 'UNKNOWN'}); n += 1; self.assertGreaterEqual(bill, max(x['calls']['verify'], x['calls']['independent']), (r['label'], m))
        self.assertGreater(n, 900)

    def test_corners(self):
        self.assertEqual(N.corners((1, 1, 0, 0), 2), {(2, 0), (4, 0), (2, 4), (4, 4)}); q = parse(JORDAN); n = q.n - 1; out = dict(tag='OUTSIDE', method='AFFINE'); cells = {(3, i, 3, j): out for i in range(8) for j in range(8)}
        self.assertEqual(N.bill(q, [dict(basis=None)], cells), (64 * N.SHARED['AFFINE'][n] + 81 * N.CORNER[n] + N.BASE[n]) * 101 // 100)
        o = case('1/8', 'companion-4'); pairs = {(6, 3 * i + s, 6, 2 * j): out for i in range(12) for j in range(2) for s in (0, 1)}      # 48 cells, 144 corners: more than the verifier keeps
        self.assertEqual(N.bill(parse(o), [dict(basis='x')], pairs), (48 * N.SHARED['AFFINE'][3] + 192 * N.CORNER[3] + N.BASIS[3]) * 101 // 100)

    def test_a_proof_that_costs_too_much_is_not_used(self):
        """With a parent the verifiers check both certificates: the old one takes its part of the limit."""
        first, _ = N.generate(JORDAN, 5); q = parse(JORDAN); proven = lambda c: {N.L.key(x['path']): x['proof'] for x in c['leaves'] if x['proof']['tag'] != 'UNKNOWN'}; old = N.bill(q, first['bank'], proven(first))
        c, t = N.generate(JORDAN, 33, first, Meter(10 ** 9)); full = N.bill(q, c['bank'], proven(c)); self.assertEqual(t['plan']['status'], 'CONFIRMED'); self.assertEqual(N.generate(JORDAN, 33, first, Meter(old + full))[0], c)
        d, t = N.generate(JORDAN, 33, first, Meter(old + full - 1)); self.assertEqual(t['plan']['status'], 'VERIFIER_LIMIT'); self.assertLess(len(proven(d)), len(proven(c))); self.assertLessEqual(old + N.bill(q, d['bank'], proven(d)), old + full - 1); verify(JORDAN, d, first)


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
