"""A17g4: the planned search of A17g2j for a job. It ends with a certificate that the job can check.

a17g2j_search.generate knows a limit of probes. A job also gives each of its three workers a limit of metered calls, and where one of
them runs out, the job is lost with all its probes. `generate` is that function with three changes:

  1. Plan and classifier may use all calls but RESERVE. If they run out, the search stops with the status CALL_LIMIT and seals the best
     partition for what is proven. A cell without a complete proof is UNKNOWN, which is always sound.
  2. `bill` bounds what the two verifiers need for the proven cells. A proof that would take them over the limit is not used: the cell
     stays UNKNOWN and the search stops with the status VERIFIER_LIMIT.
  3. The plan uses the shadow of a17g4_shadow: fewer and cheaper ties, fewer vain hopes for the vectors of the bank.

What comes before the first plan has no such net: if the calls end while the bank is made or the previous certificate is checked, the
worker fails, as the delivered one does. A17g2j is delivered and stays as it is (docs/ADR-002, ADR-003).
"""
from contextlib import contextmanager

import a17g2h_search as S
import a17g2j_plan as L
import a17g2j_search as P
import a17g4_shadow as W
from a10_arithmetic import ArithmeticLimit
from a9_partition import verify
from cg_contract import canonical, integer, need, parse

RESERVE = 20000        # for the last plan and the seal; test_reserve measures what is needed

# Metered calls of the verifiers for one leaf, n = 1..8, the dearest matrices found; test_prices measures them again.
# A corner is paid once by a9_partition, which keeps the Gram matrices, and with every leaf by a14_checker.
CORNER = (47, 211, 541, 1085, 1891, 3007, 4481, 6361)
SHARED = dict(AFFINE=(127, 599, 1551, 3111, 5407, 8567, 12719, 17991), BERNSTEIN22=(605, 2159, 5121, 9779, 16421, 25335, 36809, 51131))
ALONE = dict(AFFINE=(135, 679, 1951, 4263, 7927, 13255, 20559, 30151), BERNSTEIN22=(443, 1667, 4529, 9731, 17975, 29963, 46397, 67979))
EITHER = dict(VECTOR=(120, 286, 552, 938, 1428, 2022, 2720, 3522), POLY_VECTOR=(44, 200, 591, 1015, 1622, 2454, 3544, 4928),
              COUPLED_BERNSTEIN=(910, 2920, 6960, 14160, 27700, 53600, 95500, 160000))
BASE = (8571, 8746, 9386, 11258, 15284, 22712, 35078, 54206)      # all that is not a leaf: 64 cells and a bank of n vectors ...
BASIS = (8571, 8746, 11178, 17495, 32581, 63586, 120846, 218483)  # ... in the coordinates of A or of another orthonormal basis


def corners(k, depth):
    a, i, b, j = k; return {((i + s) << (depth - a), (j + t) << (depth - b)) for s in (0, 1) for t in (0, 1)}


def bill(q, bank, cells):
    """Calls that are enough for either verifier to check a certificate with these proven cells {key: proof}."""
    n = q.n - 1; one = two = 0; points = set(); outside = 0
    for k, p in cells.items():
        m = p['method']
        if m in SHARED: one += SHARED[m][n]; two += ALONE[m][n]; points |= corners(k, q.depth); outside += 1
        else: x = EITHER.get(m, EITHER['VECTOR'])[n]; one += x; two += x                    # DIAGONAL and JORDAN cost less than a vector
    one += CORNER[n] * (len(points) if len(points) <= 128 else 4 * outside)                 # a9_partition keeps 128 Gram matrices
    return (max(one, two) + (BASIS if any(w['basis'] for w in bank) else BASE)[n]) * 101 // 100


@contextmanager
def saving(meter):
    """All calls but RESERVE. Overrunning this limit ends the block; every other error goes on."""
    if meter is None: yield; return
    full = meter.limit; meter.limit = full - RESERVE
    try:
        if meter.count < meter.limit: yield                  # the native kernels take limit - count as an unsigned number
        else: raise ArithmeticLimit('ARITHMETIC_OP_LIMIT')
    finally: meter.limit = full


def generate(o, work=17, previous=None, meter=None):
    """(certificate, telemetry), as a17g2j_search.generate. `meter` is the running a10_arithmetic.Meter of the worker."""
    q = parse(o); integer(work, 1, 769); exact = {}; n = S.counters(); refused = dict(INSIDE=0, OUTSIDE=0, OPEN=0); late = plans = 0; goal = status = None
    if previous is None: basis = P.a8_basis.propose(q); bank = list(reversed(P.PG.candidates(q, canonical(basis) if basis is not None else None))); kept = {}
    else: verify(o, previous); bank = previous['bank']; kept = {x['path']: x['proof'] for x in previous['leaves'] if x['proof']['tag'] != 'UNKNOWN'}
    shadow = W.Shadow(q, bank, meter); proven = {L.key(p): x for p, x in kept.items()}
    room = meter.limit - (bill(q, bank, proven) if previous else 0) if meter else None      # with a parent the verifiers check both
    known = lambda k: k in exact and exact[k]['tag'] != 'UNKNOWN'
    hope = lambda k: known(k) if k in exact else shadow.tag(k) in ('INSIDE', 'OUTSIDE')
    planner = L.Planner(q, hope, previous)
    try:
        with saving(meter):
            while status is None:
                goal, leaves = planner.plan(); plans += 1; todo = [k for p, k in leaves if p not in kept and k not in exact]; status = 'CONFIRMED'
                for k in sorted(filter(hope, todo), key=lambda k: k[0] + k[2]) + [k for k in todo if shadow.tag(k) == 'OPEN']:       # largest first; at the end what looks undecided
                    if len(exact) == work: status = 'WORK_LIMIT'; break
                    expected = hope(k); proof = P.classify(q, bank, L.box(q, k), n)
                    if proof['tag'] != 'UNKNOWN':
                        if room is not None and bill(q, bank, {**proven, k: proof}) > room: exact[k] = S.UNKNOWN; status = 'VERIFIER_LIMIT'; break
                        proven[k] = proof
                    exact[k] = proof
                    if not known(k): refused[shadow.tag(k)] += 1
                    if known(k) != expected: late += known(k); planner.forget(k); status = None; break
    except ArithmeticLimit as e:
        if meter is None or str(e) != 'ARITHMETIC_OP_LIMIT': raise
        status = 'CALL_LIMIT'
    final, leaves = L.Planner(q, known, previous).plan(); need(status != 'CONFIRMED' or final == goal, 'PLAN_NOT_CONFIRMED')
    active = {p: kept[p] if p in kept else exact.get(k, S.UNKNOWN) for p, k in leaves}
    return (S.seal(o, q, bank, active, previous['digest'] if previous else None),
            dict(classifier=P.CLASSIFIER, epoch_probes_reported=len(exact), epoch_work_limit=work, vectors=n, attestation='GENERATOR_REPORT_ONLY',
                 plan=dict(status=status, plans=plans, refused=refused, late=late, evaluations=shadow.evaluations, open_cells=final,
                           ties=dict(settled=len(shadow.ties), unsettled=shadow.unsettled, calls=shadow.paid), tests=shadow.tests)))
