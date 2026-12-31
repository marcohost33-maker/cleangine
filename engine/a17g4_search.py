"""A17g4: the planned search of A17g2j, which ends with a certificate when the calls of a job run out.

a17g2j_search.generate knows a limit of probes. A job also has a limit of metered calls, and one cell can cost anything from a few
calls to several hundred thousand. In round 1 of the study one claim needed 2 083 620 calls where a job has 2 000 000. The worker was
stopped, and 33 probes were lost for the last few of them.

`generate` is that function with one more way to end. A cell may use all calls but RESERVE. If they run out, the cell counts as not
probed, the search stops with the status CALL_LIMIT, and the best partition for what is proven is sealed. A cell without a proof is
UNKNOWN, which is always sound. As long as the calls suffice, the certificate is the one of a17g2j_search, byte for byte.
A17g2j is delivered and stays as it is (docs/ADR-002, ADR-003).
"""
import a17g2h_search as S
import a17g2j_plan as L
import a17g2j_search as P
from a10_arithmetic import ArithmeticLimit
from a9_partition import verify
from cg_contract import canonical, integer, need, parse

RESERVE = 20000        # for the last plan and the seal; test_reserve measures what is needed


def classify(q, bank, b, counts, meter):
    """P.classify, or None if it cannot be finished with all calls but RESERVE."""
    if meter is None: return P.classify(q, bank, b, counts)
    full = meter.limit
    if meter.count >= full - RESERVE: return None            # the native kernels take limit - count as an unsigned number
    meter.limit = full - RESERVE
    try: return P.classify(q, bank, b, counts)
    except ArithmeticLimit as e:
        if str(e) != 'ARITHMETIC_OP_LIMIT': raise
        return None
    finally: meter.limit = full


def generate(o, work=17, previous=None, meter=None):
    """(certificate, telemetry), as a17g2j_search.generate. `meter` is the running a10_arithmetic.Meter of the worker."""
    q = parse(o); integer(work, 1, 769); exact = {}; n = S.counters(); refused = dict(INSIDE=0, OUTSIDE=0, OPEN=0); late = plans = 0
    if previous is None: basis = P.a8_basis.propose(q); bank = list(reversed(P.PG.candidates(q, canonical(basis) if basis is not None else None))); kept = {}
    else: verify(o, previous); bank = previous['bank']; kept = {x['path']: x['proof'] for x in previous['leaves'] if x['proof']['tag'] != 'UNKNOWN'}
    shadow = L.Shadow(q, bank)
    known = lambda k: k in exact and exact[k]['tag'] != 'UNKNOWN'
    hope = lambda k: known(k) if k in exact else shadow.tag(k) in ('INSIDE', 'OUTSIDE')
    planner = L.Planner(q, hope, previous); status = None
    while status is None:
        goal, leaves = planner.plan(); plans += 1; todo = [k for p, k in leaves if p not in kept and k not in exact]; status = 'CONFIRMED'
        for k in sorted(filter(hope, todo), key=lambda k: k[0] + k[2]) + [k for k in todo if shadow.tag(k) == 'OPEN']:       # largest first; at the end what looks undecided
            if len(exact) == work: status = 'WORK_LIMIT'; break
            expected = hope(k); proof = classify(q, bank, L.box(q, k), n, meter)
            if proof is None: status = 'CALL_LIMIT'; break
            exact[k] = proof
            if not known(k): refused[shadow.tag(k)] += 1
            if known(k) != expected: late += known(k); planner.forget(k); status = None; break
    final, leaves = L.Planner(q, known, previous).plan(); need(status != 'CONFIRMED' or final == goal, 'PLAN_NOT_CONFIRMED')
    active = {p: kept[p] if p in kept else exact.get(k, S.UNKNOWN) for p, k in leaves}
    return (S.seal(o, q, bank, active, previous['digest'] if previous else None),
            dict(classifier=P.CLASSIFIER, epoch_probes_reported=len(exact), epoch_work_limit=work, vectors=n, attestation='GENERATOR_REPORT_ONLY',
                 plan=dict(status=status, plans=plans, refused=refused, late=late, evaluations=shadow.evaluations, open_cells=final)))
