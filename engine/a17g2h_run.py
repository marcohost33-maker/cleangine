"""A17g2h: one bounded run with the better vectors, checked by both delivered verifiers.

    python a17g2h_run.py CLAIM --out CERTIFICATE                        search with the V2 step
    python a17g2h_run.py CLAIM --out CERTIFICATE --upgrade PREVIOUS     refine a delivered certificate, no new cells
    python a17g2h_run.py CLAIM --out CERTIFICATE --continue PREVIOUS    search on from a certificate

The generator runs in its own process (a17g2h_worker) with the limits of the delivered job. Its output
is accepted only after the two delivered verifier roles of a15_worker, unchanged and each in a fresh
process, have replayed it. Nothing is written unless both pass. CERTIFICATE must not exist.

Scope: a standalone run. It does not write to a job, a ledger or a workspace: those bind the digests of
the delivered generator files (runtime_identity), and extending them is a separate stage. The meter
counts exact arithmetic only; floating-point work is bounded by the CPU and wall limits.
"""
from pathlib import Path
import argparse, os, resource, subprocess, sys, tempfile, time
import a15_job as J
import a9_runner as A9
from cg_contract import F, Invalid, MAX_CERT, MAX_INPUT, canonical, integer, keys, load, need, parse, read, sha

ROOT = Path(__file__).resolve().parent
MODES = ('delivered', 'search', 'upgrade')
LIMITS = dict(cpu=30, seconds=120, ops=2_000_000, bits=8192, memory=256)


def propose(mode, claim, old, work, deadline, r):
    """The generate role of this stage: (result, observations), the protocol of a15_job.child."""
    left = deadline - time.monotonic(); need(left > 0, 'DEADLINE'); before = resource.getrusage(resource.RUSAGE_CHILDREN); t = time.monotonic_ns()
    cmd = [sys.executable, '-ESsB', str(ROOT / 'a17g2h_worker.py'), mode, str(r['memory_mib']), str(r['cpu_s'] // 3), str(J.CAP), str(r['arithmetic_calls'] // 3), str(r['bits']), str(claim), str(old), str(work)]
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try: p = subprocess.run(cmd, stdout=out, stderr=err, timeout=left, check=False)
        except subprocess.TimeoutExpired as e: raise Invalid('WORKER_TIMEOUT') from e
        after = resource.getrusage(resource.RUSAGE_CHILDREN); err.seek(0); msg = err.read(1000).decode(errors='replace').strip()
        need(p.returncode == 0, f'WORKER_ERROR:{p.returncode}:{msg}'); out.seek(0); z = load(out.read(J.CAP + 1), J.CAP)
    keys(z, 'result arithmetic'); m = z['arithmetic']; keys(m, 'method_calls limit bit_bound_limit peak_conservative_bits scope')
    need(m['limit'] == r['arithmetic_calls'] // 3 and m['bit_bound_limit'] == r['bits'], 'METER_PROFILE'); integer(m['method_calls'], 0, m['limit'])
    return z['result'], dict(arithmetic=m, child_cpu_us=round((after.ru_utime - before.ru_utime + after.ru_stime - before.ru_stime) * 1e6), worker_wall_us=(time.monotonic_ns() - t) // 1000)


def role(name, f, *args):
    """A failure names the role it happened in: a rejected certificate is not a generator that ran out of budget."""
    try: return f(*args)
    except Invalid as e: raise Invalid(f'{name.upper()}:{e}') from e


def run(o, mode='search', work=129, previous=None, **limits):
    """dict(certificate, receipt, independent, telemetry, roles). Raises cg_contract.Invalid; returns nothing unverified."""
    need(mode in MODES, 'RUN_MODE'); need(mode != 'upgrade' or previous is not None, 'RUN_PREVIOUS_REQUIRED'); x = {**LIMITS, **limits}; keys(x, ' '.join(LIMITS))
    A9.admission(o, 256); r = J.reservation(work, x['cpu'], x['seconds'], x['ops'], x['bits'], x['memory']); deadline = time.monotonic() + x['seconds']; roles = {}
    with tempfile.TemporaryDirectory(prefix='cg-a17g2h-') as d:
        d = Path(d); claim = d / 'claim'; claim.write_bytes(canonical(o)); old = '-'
        if previous is not None: old = d / 'old'; old.write_bytes(canonical(previous))
        z, roles['generate'] = role('generate', J.child, 'generate', claim, old, work, deadline, r) if mode == 'delivered' else role('generate', propose, mode, claim, old, work, deadline, r)
        keys(z, 'certificate telemetry'); c = z['certificate']
        if previous is not None and c == previous: old = '-'                         # nothing added: the same certificate, checked on its own
        new = d / 'new'; new.write_bytes(canonical(c))
        receipt, roles['verify'] = role('verify', J.child, 'verify', claim, old, new, deadline, r); A9.bind(o, c, receipt)
        independent, roles['independent'] = role('independent', J.child, 'independent', claim, old, new, deadline, r); J.bind_independent(o, c, receipt, independent)
        need(receipt['transition'] == ('NOT_REQUESTED' if old == '-' else 'VERIFIED_REFINEMENT'), 'TRANSITION')
    return dict(certificate=c, receipt=receipt, independent=independent, telemetry=z['telemetry'], roles=roles)


def publish(path, raw):
    """The complete file or no file, and never over an existing one."""
    with tempfile.NamedTemporaryFile(dir=path.resolve().parent, prefix='.cg-a17g2h-') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno()); os.link(f.name, path)
    d = os.open(path.resolve().parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(d)
    finally: os.close(d)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('claim', type=Path); p.add_argument('--out', type=Path, required=True); g = p.add_mutually_exclusive_group()
    g.add_argument('--upgrade', type=Path, metavar='PREVIOUS'); g.add_argument('--continue', type=Path, metavar='PREVIOUS', dest='resume')
    p.add_argument('--work', type=int, default=129)
    for k, v in LIMITS.items(): p.add_argument('--' + k, type=int, default=v)
    a = p.parse_args(argv)
    try:
        need(not os.path.lexists(a.out), 'OUTPUT_EXISTS'); o = load(read(a.claim, MAX_INPUT)); old = a.upgrade or a.resume
        z = run(o, 'upgrade' if a.upgrade else 'search', a.work, load(read(old, MAX_CERT), MAX_CERT) if old else None, **{k: getattr(a, k) for k in LIMITS}); c = z['certificate']
        publish(a.out, canonical(c))
        print(canonical(dict(status='VERIFIED_BY_BOTH', digest=c['digest'], certificate_sha256=sha(canonical(c)), interval=c['interval'], unknown_fraction=z['receipt']['unknown_fraction'], leaves=len(c['leaves']),
                             optimization=z['receipt']['optimization'], target_status=z['receipt']['target_status'], calls={k: v['arithmetic']['method_calls'] for k, v in z['roles'].items()}, release='HOLD')).decode()); return 0
    except (ValueError, TypeError, KeyError, OSError, OverflowError, RecursionError) as e:
        print(canonical({'status': 'ERROR', 'reason': str(e)[:500], 'release': 'HOLD'}).decode(), file=sys.stderr); return 2


if __name__ == '__main__': sys.exit(main())
