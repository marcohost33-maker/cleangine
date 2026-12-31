"""A17g4: the delivered jobs, workspaces and project ledger with the planned search of A17g2j (a17g4_search).

    python a17g4_profile.py plan PLAN OUT           a plan of a17c_sweep, named for this profile
    python a17g4_profile.py run COMMAND [ARG ...]   a delivered command line in this profile
    python a17g4_profile.py build DIR               the profile as a directory, to read or to import from
    python a17g4_profile.py check DIR               is DIR exactly this profile?

COMMAND is one of a17c_sweep, a17d_workspace, a17e_cli, a17f_cli, a17g_cli, a17g3b_cli; its arguments are unchanged.

Every layer from the job to the project ledger is delivered and frozen, and every layer binds the files in its own
directory by digest. So the profile is a directory: byte for byte the delivered files, except for the lines in EDITS.
They exchange the generator, the list of files a job binds, and the names under which jobs, plans, reports and
workspaces are stored. The digest of every file is recorded in A17g4_PROFILE.json; nothing else is built or accepted.

The two profiles refuse each other's plans, jobs and workspaces. Limits, reservations and both verifiers are the same.
The contents do not depend on the place: `run` uses a new private directory each time and removes it afterwards.
Whoever imports from a directory made by `build` should do so with `python -B`: a __pycache__ in it is an unknown entry for `check`.
Trusted local use, as in all stages: `check` finds accidents, not somebody who writes to DIR while a command runs.
"""
from pathlib import Path
import os, signal, subprocess, sys, tempfile
from cg_contract import canonical, load, need, sha

ROOT = Path(__file__).resolve().parent
RECORD = 'A17g4_PROFILE.json'; SCHEMA = 'cg-a17g4-profile-v1'; PLAN = 'cg-a17g4-plan-v1'
COMMANDS = ('a17c_sweep', 'a17d_workspace', 'a17e_cli', 'a17f_cli', 'a17g_cli', 'a17g3b_cli')
PLANNED = ('a17g2h_search.py', 'a17g2h_vector.py', 'a17g2j_plan.py', 'a17g2j_search.py', 'a17g2j_vector.py', 'a17g4_search.py',
           'a17g4_shadow.py')
EDITS = {        # file: (delivered text, text of this profile), each delivered text exactly once in its file
    'a15_job.py': (("SCHEMA='cg-a15-job-v1';PROFILE='RESERVE_THREE_WORKERS_DUAL_VERIFY_V1'", "SCHEMA='cg-a17g4-job-v1';PROFILE='RESERVE_THREE_WORKERS_DUAL_VERIFY_PLANNED_SEARCH_V1'"),
                   ("'a9_search.py',", ''.join(f"'{n}'," for n in PLANNED))),
    'a15_worker.py': (('from a9_search import generate', 'from a17g4_search import generate'),       # with the meter, to end in time; three fields, the ones a job knows
                      ("c,t=generate(o,int(arg),old);result={'certificate':c,'telemetry':t}", "c,t=generate(o,int(arg),old,m);result={'certificate':c,'telemetry':{k:t[k] for k in ('epoch_probes_reported','epoch_work_limit','attestation')}}")),
    'a17c_sweep.py': (("SCHEMA='cg-a17c-plan-v1'; REPORT='cg-a17c-report-v1'", f"SCHEMA='{PLAN}'; REPORT='cg-a17g4-report-v1'"),),
    'a17d_workspace.py': (("SCHEMA='cg-a17d-workspace-v1'", "SCHEMA='cg-a17g4-workspace-v1'"),),
}
FILES = tuple(sorted((*PLANNED, *(f'{m}.py' for m in (
    *COMMANDS, 'a15_worker', 'a15b_worker', 'a16b_query_worker',                                                              # what is started
    'a8_basis', 'a8_reference', 'a9_partition', 'a9_runner', 'a10_arithmetic', 'a10_integer', 'a11_native', 'a12_poly', 'a13_norm', 'a14_checker', 'a15_cache', 'a15_job', 'a15b_replay',
    'a15c_store', 'a16_consumer', 'a16b_query', 'a16b_recovery', 'a16c_authority', 'a16d_recovery', 'a17_studio_core', 'a17_viewer', 'a17b_core', 'a17b_viewer', 'a17e_evidence', 'a17e_transfer',
    'a17f_resume', 'a17g_adaptive', 'a17g3b_anchor', 'a17g3b_project', 'cg_contract', 'cg_generate', 'cg_math', 'cg_verify', 'coupled_bernstein', 'poly_cert', 'poly_generate',      # what is imported
    'a13_job', 'a13_worker')),                                                                                                # what a job only binds
    *(f'native/{n}' for n in ('tensor.cpp', 'libcg_tensor.so', 'bareiss.cpp', 'libcg_gmp.so')), 'a16d_examples/compute.json', 'a16d_examples/profile.json',
    *(f'examples/{n}.json' for n in ('companion-4', 'companion-6', 'companion-8', 'householder-6', 'householder-8')))))


def derive():
    """{path: bytes} from the delivered files next to this module."""
    out = {}
    for name in FILES:
        raw = (ROOT / name).read_bytes()
        for old, new in EDITS.get(name, ()): need(raw.count(old.encode()) == 1, 'PROFILE_SOURCE:' + name); raw = raw.replace(old.encode(), new.encode())
        out[name] = raw
    return out


def record(files): return dict(schema=SCHEMA, release='HOLD', files={n: sha(raw) for n, raw in files.items()})


def recorded():
    r = load((ROOT / RECORD).read_bytes()); need(type(r) is dict and r.get('schema') == SCHEMA and set(r['files']) == set(FILES), 'PROFILE_RECORD')
    return r


def contents():
    """The files of the profile. Refuses if one of them is not the recorded one."""
    want = recorded(); out = derive(); need(record(out) == want, 'PROFILE_DIGEST')
    return out


def check(folder):
    """The digest of the profile, if `folder` holds exactly its files: nothing missing, changed, linked or added."""
    want = recorded(); files = want['files']; folder = Path(folder); left = set(files); todo = ['']
    while todo:
        for e in list(os.scandir(folder / todo.pop())):
            name = Path(e.path).relative_to(folder).as_posix()
            if e.is_dir(follow_symlinks=False): need(any(n.startswith(name + '/') for n in files), 'PROFILE_UNKNOWN_ENTRY:' + name); todo.append(name)
            else: need(name in files and e.is_file(follow_symlinks=False), 'PROFILE_UNKNOWN_ENTRY:' + name); need(sha(Path(e.path).read_bytes()) == files[name], 'PROFILE_CHANGED:' + name); left.remove(name)
    need(not left, 'PROFILE_INCOMPLETE'); return sha(canonical(want))


def build(folder):
    """Write the profile to the new directory `folder`. It appears complete or not at all."""
    folder = Path(folder).absolute(); need(not os.path.lexists(folder), 'PROFILE_EXISTS'); files = contents()
    with tempfile.TemporaryDirectory(prefix='.cg-a17g4-', dir=folder.parent) as d:
        d = Path(d) / 'profile'; d.mkdir(mode=0o700)
        for name, raw in files.items(): p = d / name; p.parent.mkdir(exist_ok=True); p.write_bytes(raw); p.chmod(0o444)
        check(d); os.rename(d, folder)
    return folder


def run(command, args):
    """Exit status of one delivered command line in a new private copy of the profile."""
    need(command in COMMANDS, 'PROFILE_COMMAND')
    child = []; ended = []

    def stop(*_): ended.append(1); [p.terminate() for p in child]
    with tempfile.TemporaryDirectory(prefix='cg-a17g4-') as d:
        file = build(Path(d) / 'profile') / f'{command}.py'
        before = {signal.SIGINT: signal.signal(signal.SIGINT, lambda *_: None), signal.SIGTERM: signal.signal(signal.SIGTERM, stop)}     # Ctrl-C reaches the command itself, SIGTERM is passed on; its files must stay until it has ended
        try:
            child.append(subprocess.Popen([sys.executable, '-ESsB', str(file), *args]))
            if ended: stop()                                                                    # the signal came while the command was started
            return child[0].wait()
        finally:
            for n, f in before.items(): signal.signal(n, f)


def adopt(plan):
    """The same cases and limits as a plan of this profile."""
    import a17c_sweep as S
    S.validate_plan(plan); return {**plan, 'schema': PLAN}


def main(argv=None):
    a = sys.argv[1:] if argv is None else argv
    if not a or a[0] in ('-h', '--help'): print(__doc__); return 0
    try:
        if a[0] == 'run' and len(a) > 1: code = run(a[1], a[2:]); return code if code >= 0 else 128 - code
        if a[0] == 'plan' and len(a) == 3:
            import a17c_sweep as S
            v = adopt(load(S.B.D.S.B.regular_read(Path(a[1]), 65536))); S.B.publish_new(Path(a[2]), canonical(v)); v = dict(plan_sha256=S.digest(v))
        elif a[0] in ('build', 'check') and len(a) == 2: v = dict(profile_sha256=check(build(a[1]) if a[0] == 'build' else a[1]))
        else: need(False, 'PROFILE_ARGUMENTS')
        print(canonical({**v, 'release': 'HOLD'}).decode()); return 0
    except (ValueError, TypeError, KeyError, OSError) as e: print(canonical(dict(status='ERROR', reason=str(e)[:300], release='HOLD')).decode(), file=sys.stderr); return 2


if __name__ == '__main__': sys.exit(main())
