"""A17g2b measurement contract over the observations the engine already records.

Every committed epoch of an A15 job stores, per worker role, what the supervisor measured:
`worker_wall_us` (monotonic clock), `child_cpu_us` (scope RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR),
the A10 meter report (`method_calls`, scope FRACTION_AND_SELECTED_INTEGER_KERNELS) and the backend
counters (native GMP and tensor calls). This module reads those values back, bound to the
authenticated response by its `snapshot_sha256`, and states what they mean and what they do not.

Contract (values as recorded, never rescaled or inferred):
  * unit microseconds; no conversion to nanoseconds, which would claim a resolution never measured
  * None is a missing value, 0 is an observed zero
  * method_calls is the A10 meter count: one per metered Fraction method and selected integer kernel
    call in Python, plus the operation counts that the native GMP kernels report back into the same
    meter (a11_native and a12_poly add their count). native_calls counts how often a native kernel
    was entered; it is not an operation count. Python and native operations are not separable
    in method_calls once native_calls > 0
  * sums over roles are sums of the recorded values: not end-to-end time, not a resource bound,
    not a CPU balance; a sum is None when a value is missing or the scopes differ
  * epoch_probes_reported is a generator self-report (attestation GENERATOR_REPORT_ONLY)

Not covered: the A15b audit replay meter (stored beside the job, not bound by snapshot_sha256),
the runner process itself, and any host other than the measuring one.
"""
from dataclasses import dataclass, asdict
from fractions import Fraction as F
from math import comb, exp, log
from pathlib import Path
from statistics import median
from typing import Optional
import sqlite3, tempfile
from cg_contract import need, load, sha

ROLES = ('generate', 'verify', 'independent')
UNIT = 'us'
CPU_SCOPES = {
    'RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR':
        'user+system CPU of the worker child, rusage(CHILDREN) delta taken by the supervisor; one child at a time',
}
OPS_SCOPE = 'FRACTION_AND_SELECTED_INTEGER_KERNELS'
SUM_SCOPE = 'SUM_OF_RECORDED_ROLE_VALUES_NOT_END_TO_END_NOT_A_BOUND'
MAX_SNAPSHOT = 16 * 1024 * 1024


def _count(x):
    return x is None or (type(x) is int and 0 <= x <= 10 ** 15)


@dataclass(frozen=True)
class RoleMeasurement:
    role: str
    wall_us: Optional[int]
    cpu_us: Optional[int]
    cpu_scope: Optional[str]
    method_calls: Optional[int]
    method_scope: Optional[str]
    native_calls: Optional[int]
    backend: Optional[str]

    def validate(self):
        need(self.role in ROLES, 'MEASURE_ROLE')
        need(all(_count(x) for x in (self.wall_us, self.cpu_us, self.method_calls, self.native_calls)), 'MEASURE_VALUE')
        need((self.cpu_us is None) == (self.cpu_scope is None) and (self.cpu_scope is None or self.cpu_scope in CPU_SCOPES), 'MEASURE_CPU_SCOPE')
        need((self.method_calls is None) == (self.method_scope is None) and (self.method_scope is None or self.method_scope == OPS_SCOPE), 'MEASURE_OPS_SCOPE')
        need(self.backend is None or (type(self.backend) is str and 0 < len(self.backend) <= 40), 'MEASURE_BACKEND')
        return self


def missing():
    return {r: RoleMeasurement(r, None, None, None, None, None, None, None) for r in ROLES}


def from_observation(role, o):
    """RoleMeasurement from one stored A15 observation; absent fields stay None."""
    if type(o) is not dict: return RoleMeasurement(role, None, None, None, None, None, None, None).validate()
    m = o.get('arithmetic') if type(o.get('arithmetic')) is dict else {}
    b = o.get('backend') if type(o.get('backend')) is dict else {}
    native = None
    if type(b.get('native_pd_calls')) is int and type(b.get('native_tensor_calls')) is int:
        native = b['native_pd_calls'] + b['native_tensor_calls']
    cpu = o.get('child_cpu_us')
    return RoleMeasurement(role, o.get('worker_wall_us'), cpu, o.get('cpu_scope') if cpu is not None else None,
                           m.get('method_calls'), m.get('scope') if m.get('method_calls') is not None else None,
                           native, b.get('id')).validate()


def total(rows, field, scope=None):
    """Sum of one field over rows, or None if a value is missing or the scopes differ."""
    vals = [getattr(r, field) for r in rows]
    if not vals or any(v is None for v in vals): return None
    if scope is not None and len({getattr(r, scope) for r in rows}) != 1: return None
    return sum(vals)


def summarize(by_role):
    """Cross-role sums of one epoch (dict role -> RoleMeasurement), with the missing fields named."""
    need(type(by_role) is dict and set(by_role) == set(ROLES), 'MEASURE_ROLE_INVENTORY')
    rows = [by_role[r].validate() for r in ROLES]; need(all(by_role[r].role == r for r in ROLES), 'MEASURE_ROLE_BINDING')
    return dict(unit=UNIT, scope=SUM_SCOPE,
                wall_us=total(rows, 'wall_us'), cpu_us=total(rows, 'cpu_us', 'cpu_scope'),
                method_calls=total(rows, 'method_calls', 'method_scope'), native_calls=total(rows, 'native_calls'),
                missing={r.role: [f for f in ('wall_us', 'cpu_us', 'method_calls', 'native_calls') if getattr(r, f) is None] for r in rows})


# ---- read-back from an authenticated workspace ----------------------------------------------

def _inner_snapshot(path):
    """Job snapshot bytes inside one A16c authority database, read-only; None if absent."""
    con = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    try: row = con.execute('SELECT image FROM authority WHERE id=1').fetchone()
    finally: con.close()
    if row is None or type(row[0]) is not bytes: return None
    with tempfile.TemporaryDirectory(prefix='cg-a17g2b-') as d:
        p = Path(d) / 'inner.sqlite'; p.write_bytes(row[0])
        con = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)
        try: s = con.execute('SELECT snapshot FROM state WHERE id=1').fetchone()
        finally: con.close()
    return s[0] if s is not None and type(s[0]) is bytes else None


def snapshots(root):
    """All job snapshots under a workspace folder, keyed by sha256 of their bytes."""
    out = {}
    for p in sorted(Path(root).rglob('authority.sqlite')):
        b = _inner_snapshot(p)
        if b is not None: out[sha(b)] = b
    return out


def epochs(job):
    """Per committed epoch: role measurements, the generator's probe report and the status."""
    need(type(job) is dict and type(job.get('events')) is list, 'MEASURE_JOB')
    out = []
    for e in job['events']:
        o = e.get('observations') if type(e.get('observations')) is dict else {}
        t = o.get('generator_telemetry') if type(o.get('generator_telemetry')) is dict else {}
        roles = {r: from_observation(r, o.get(r)) for r in ROLES}
        out.append(dict(status=e.get('status'), probes_reported=t.get('epoch_probes_reported'),
                        probe_attestation=t.get('attestation'), roles={r: asdict(m) for r, m in roles.items()},
                        sums=summarize(roles)))
    return out


def read_back(records, images):
    """Measurements of strict records (a17g_adaptive.strict_records), each bound to its response
    by snapshot_sha256 and claim_sha256. Fails closed if a snapshot is missing or differs."""
    out = []
    for v in records:
        r = v['response']; d = r['snapshot_sha256']; need(d in images, 'MEASURE_SNAPSHOT_NOT_FOUND')
        b = images[d]; need(sha(b) == d, 'MEASURE_SNAPSHOT_DIGEST')
        job = load(b, MAX_SNAPSHOT)                  # load enforces the size limit (INPUT_SIZE)
        need(job.get('claim_sha256') == r['claim_sha256'], 'MEASURE_CLAIM_BINDING')
        rows = epochs(job); ran = [x for x in rows if x['status'] in ('COMMITTED', 'UNCHANGED')]
        calls = total([RoleMeasurement(**x['roles']['generate']) for x in ran], 'method_calls')
        probes = None if not ran or any(type(x['probes_reported']) is not int for x in ran) else sum(x['probes_reported'] for x in ran)
        out.append(dict(case=v['id'], epsilon=v['claim']['epsilon'], snapshot_sha256=d, epochs=rows,
                        generate_method_calls=calls, probes_reported=probes,
                        generate_calls_per_probe=None if calls is None or not probes else str(F(calls, probes))))
    return out


# ---- benchmark analysis (two-period crossover) ----------------------------------------------

def median_interval(values):
    """Distribution-free interval [x_(k), x_(n-k+1)] for the median with the largest k whose exact
    coverage 1 - 2*P(Bin(n, 1/2) <= k-1) is at least 0.95; falls back to k = 1 for small n.
    Assumes independent, identically distributed values."""
    xs = sorted(values); n = len(xs); need(n >= 2, 'MEDIAN_INTERVAL_SIZE')
    def coverage(k): return 1 - 2 * F(sum(comb(n, i) for i in range(k)), 2 ** n)
    k = 1
    while k + 1 <= n // 2 and coverage(k + 1) >= F(95, 100): k += 1
    return dict(low=xs[k - 1], high=xs[n - k], coverage=str(coverage(k)), n=n)


def crossover(pairs):
    """Two-period AB/BA crossover on log time ratios (Jones and Kenward).

    pairs: dicts with order 'AB' (reference A first) or 'BA', a = time of A, b = time of B.
    Within AB the ratio a/b carries tau - p, within BA tau + p (p = log slowdown of the second
    run of a pair). tau is estimated as the mean of the two sequence means, p as half their
    difference. Floats: this is a description of timing data, not a proof."""
    need(type(pairs) in (list, tuple) and pairs, 'CROSSOVER_PAIRS')
    seq = {'AB': [], 'BA': []}
    for x in pairs:
        need(x.get('order') in seq and x.get('a', 0) > 0 and x.get('b', 0) > 0, 'CROSSOVER_PAIR')
        seq[x['order']].append(log(x['a'] / x['b']))
    need(seq['AB'] and seq['BA'], 'CROSSOVER_BOTH_SEQUENCES')
    mab = sum(seq['AB']) / len(seq['AB']); mba = sum(seq['BA']) / len(seq['BA'])
    ratios = [x['a'] / x['b'] for x in pairs]
    return dict(n_ab=len(seq['AB']), n_ba=len(seq['BA']),
                ratio_crossover=exp((mab + mba) / 2), second_run_slowdown=exp((mba - mab) / 2),
                median_ab=exp(median(seq['AB'])), median_ba=exp(median(seq['BA'])),
                median_all=median(ratios), median_interval=median_interval(ratios),
                scope='LOCAL_TIMING_DESCRIPTION_ONE_HOST_NOT_A_GENERAL_SPEEDUP')
