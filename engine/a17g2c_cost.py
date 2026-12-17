"""A17g2c arithmetic cost model per probe and the capped single-epoch rule.

Why: A17g2 rejected the rule "replace k x w by the single epoch of equal predicted splits"
because hatano_nelson-8 completes with 2x33 and fails with 1x65. Cause: every compute operation
reserves 3 * ops metered arithmetic calls and gives each worker role (generate, verify,
independent) a hard meter limit of ops = 2 000 000 per epoch (a16d_examples/compute.json,
a15_job.reservation and child). A single deep epoch can exceed that limit; a failed reservation is
not refunded. This module predicts the demand per role before a run and admits a single epoch
only where the upper prediction stays below the limit.

Parts:
  demand      exact meter count per role for one claim and work, measured by running the
              delivered a15_worker.py in its three modes with the limits lifted (Meter maximum
              20 000 000 calls, 32768 bits). Same code path as a job, nothing changed; the count
              is deterministic. It is the demand a capped run would reach.
  fit         per role, least squares of log(calls) on 1, log(n), log(probes) over training rows,
              where probes is the generator's reported probe count of that epoch; the upper
              envelope adds the largest training residual and a fixed margin
  predict     evaluates the fit at probes = work: the job rejects a report above work
              (a15_job: integer(epoch_probes_reported, 0, work)), so work is the largest probe
              count an epoch can spend; a generator that stops early only lowers the demand
  feasible    every role's upper prediction <= its meter limit
  rule        replace k x w by 1 x (1 + 4 splits(k, w)) only if that single epoch is feasible
              and its work is <= 129; otherwise keep k x w

No floating point enters a certificate or a ledger. Floats are used for the descriptive fit only;
coefficients are stored as decimal strings and parsed back exactly the same way.
"""
from math import exp, isfinite, log
from pathlib import Path
import json, subprocess, sys, tempfile
import a15_job as J
import a17g2_design as Dn
from cg_contract import need, load, canonical, parse

ROOT = Path(__file__).resolve().parent
ROLES = ('generate', 'verify', 'independent')
MARGIN = 1.25                    # fixed before any held-out run (A17g2c pre-registration)
LIFTED = dict(ops=20_000_000, bits=32768, cpu=120, memory=2048)
MAX_WORK = 129


def caps():
    """Per-role limits of one compute operation as the delivered path reserves them."""
    a = load((ROOT / 'a16d_examples/compute.json').read_bytes())['args']['compute']
    r = J.reservation(1, a['cpu'], a['seconds'], a['ops'], a['bits'], a['memory'])
    return dict(calls=r['arithmetic_calls'] // 3, bits=r['bits'], cpu_s=r['cpu_s'] // 3, wall_s=r['wall_s'])


def dimension(claim):
    return parse(claim).n


# ---- exact demand measurement through the delivered worker ----------------------------------

def _worker(mode, claim_path, old, arg, timeout):
    cmd = [sys.executable, '-ESsB', str(ROOT / 'a15_worker.py'), mode, str(LIFTED['memory']), str(LIFTED['cpu']),
           str(J.CAP), str(LIFTED['ops']), str(LIFTED['bits']), str(claim_path), str(old), str(arg)]
    p = subprocess.run(cmd, capture_output=True, timeout=timeout, check=False)
    if p.returncode != 0: return None, p.stderr.decode(errors='replace').strip()[-200:]
    z = load(p.stdout, J.CAP); need(set(z) == {'result', 'arithmetic', 'backend'}, 'DEMAND_WORKER_OUTPUT')
    return z, None


def demand(claim, work, timeout=600):
    """Meter count, peak bits and backend counters of the three roles for a fresh single epoch.
    A role that fails even with lifted limits is reported with its error; later roles are skipped."""
    return demand_chain(claim, 1, work, timeout)[0]


def demand_chain(claim, epochs, work, timeout=600):
    """The same for k chained epochs as a job runs them (each epoch refines the previous
    certificate). One row per epoch; the chain stops at the first error."""
    need(type(work) is int and 1 <= work <= MAX_WORK and type(epochs) is int and 1 <= epochs <= 3, 'DEMAND_WORK'); parse(claim)
    rows = []
    with tempfile.TemporaryDirectory(prefix='cg-a17g2c-') as d:
        d = Path(d); p = d / 'claim'; p.write_bytes(canonical(claim)); old = '-'
        for k in range(epochs):
            out = dict(work=work, epoch=k, roles={}, probes_reported=None, leaves=None, error=None); rows.append(out)
            z, err = _worker('generate', p, old, work, timeout)
            if z is None: out['error'] = 'generate: ' + err; break
            c = z['result']['certificate']; out['probes_reported'] = z['result']['telemetry']['epoch_probes_reported']
            out['leaves'] = len(c['leaves']); out['roles']['generate'] = _role(z)
            cp = d / f'cert{k}'; cp.write_bytes(canonical(c))
            for mode in ('verify', 'independent'):
                z, err = _worker(mode, p, old, cp, timeout)
                if z is None: out['error'] = f'{mode}: ' + err; break
                out['roles'][mode] = _role(z)
            if out['error']: break
            old = cp
    return rows


def _role(z):
    m = z['arithmetic']; b = z['backend']; need(m['scope'] == 'FRACTION_AND_SELECTED_INTEGER_KERNELS', 'DEMAND_SCOPE')
    return dict(calls=m['method_calls'], peak_bits=m['peak_conservative_bits'],
                native=b.get('native_pd_calls', 0) + b.get('native_tensor_calls', 0))


# ---- model ----------------------------------------------------------------------------------

def _solve3(a, b):
    """Gaussian elimination for a 3x3 system (normal equations)."""
    m = [row[:] + [v] for row, v in zip(a, b)]
    for i in range(3):
        k = max(range(i, 3), key=lambda r: abs(m[r][i])); m[i], m[k] = m[k], m[i]
        need(abs(m[i][i]) > 1e-12, 'FIT_SINGULAR')
        for r in range(3):
            if r != i:
                f = m[r][i] / m[i][i]; m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][3] / m[i][i] for i in range(3)]


def fit(rows):
    """rows: dicts with n, probes_reported and roles[role]['calls'] (complete demand rows only).
    Returns per role: coefficients (a, b, c) of log calls = a + b log n + c log probes, and the
    largest residual over the rows (upper envelope before the margin)."""
    rows = [r for r in rows if r.get('error') is None and set(r['roles']) == set(ROLES)]
    need(len(rows) >= 6 and all(type(r['probes_reported']) is int and r['probes_reported'] >= 1 for r in rows)
         and len({r['n'] for r in rows}) >= 3 and len({r['probes_reported'] for r in rows}) >= 3, 'FIT_DESIGN')
    # Every logarithm below needs a positive integer; 0, a negative count or a float would
    # otherwise end in a bare ValueError from math.log or a silently non-integer design.
    need(all(type(r['n']) is int and r['n'] >= 1 and all(type(r['roles'][x]['calls']) is int and r['roles'][x]['calls'] >= 1
                                                          for x in ROLES) for r in rows), 'FIT_DESIGN')
    model = dict(form='log calls = a + b*log(n) + c*log(probes), predicted at probes = work', margin=repr(MARGIN), roles={}, rows=len(rows))
    for role in ROLES:
        xs = [(1.0, log(r['n']), log(r['probes_reported'])) for r in rows]; ys = [log(r['roles'][role]['calls']) for r in rows]
        ata = [[sum(x[i] * x[j] for x in xs) for j in range(3)] for i in range(3)]
        aty = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(3)]
        coef = _solve3(ata, aty); res = [y - sum(c * v for c, v in zip(coef, x)) for x, y in zip(xs, ys)]
        model['roles'][role] = dict(coefficients=[repr(c) for c in coef], max_residual=repr(max(res)),
                                    rms_residual=repr((sum(e * e for e in res) / len(res)) ** 0.5))
    return model


def predict(model, n, work):
    """Central and upper prediction of the meter count per role (floats), at probes = work."""
    need(type(n) is int and 1 <= n <= 8 and type(work) is int and 1 <= work <= MAX_WORK, 'PREDICT_ARGUMENT')
    # The margin is a safety factor on top of the residual envelope (which is clamped at >= 0 for
    # the same reason): below 1 it would shrink the upper prediction and admit heavier epochs.
    m = float(model['margin']); need(isfinite(m) and m >= 1.0, 'PREDICT_MARGIN'); out = {}
    for role in ROLES:
        a, b, c = (float(v) for v in model['roles'][role]['coefficients']); q = float(model['roles'][role]['max_residual'])
        # Same class as the margin: a coefficient of -inf made the upper prediction 0 and admitted
        # every epoch; nan made it nan and refused without a reason.
        need(all(isfinite(v) for v in (a, b, c, q)), 'PREDICT_MODEL')
        z = a + b * log(n) + c * log(work)
        central = exp(z) if z < 709.0 else float('inf')        # math.exp overflows above ~709.78: far over any cap
        envelope = exp(max(q, 0.0)) if q < 709.0 else float('inf')
        out[role] = dict(central=central, upper=central * envelope * m)
    return out


def feasible(model, n, work, limit=None):
    limit = caps()['calls'] if limit is None else limit
    p = predict(model, n, work)
    return all(p[r]['upper'] <= limit for r in ROLES), p


def rule(model, n, epochs, work):
    """Profile the capped rule chooses for a requested k x w (CG-F65)."""
    need(type(epochs) is int and 1 <= epochs <= 3, 'RULE_EPOCHS')
    single = 1 + 4 * Dn.splits(epochs, work)
    if epochs == 1 or single > MAX_WORK: return dict(epochs=epochs, work=work, replaced=False, reason='NOT_APPLICABLE')
    ok, p = feasible(model, n, single)
    if ok: return dict(epochs=1, work=single, replaced=True, reason='PREDICTED_FEASIBLE')
    return dict(epochs=epochs, work=work, replaced=False, reason='PREDICTED_OVER_CAP',
                binding=max(ROLES, key=lambda r: p[r]['upper']))


def model_digest(model):
    from cg_contract import sha
    return sha(b'CG-A17G2C-MODEL-V1\0' + canonical(model))


def load_model(path):
    return json.loads(Path(path).read_text())['model']
