"""A17g2j: partition search by a plan. Same certificate, same classifier, same delivered verifiers.

The searches of a9_search and a17g2h_search are greedy: they split the largest open cell and classify
both halves of both directions, so four probes buy one split. Here the whole partition is planned at
once with a floating-point shadow (a17g2j_plan), and only the leaves of the plan are classified:

  1. plan the best partition for what is known exactly and, where nothing is known, for the shadow;
  2. classify the leaves that the plan expects to be decided, largest first;
  3. a refusal is stored as exact knowledge and the plan is made again;
  4. when every such leaf is confirmed, or the probes are used up, the best partition for the exact
     knowledge alone is sealed. A cell that was never probed is UNKNOWN, which is always sound.

A search that ends by confirmation (status CONFIRMED) is optimal for its classifier if the shadow never
called a box undecided that the classifier decides (CG-F99): the plan is then the best one for more
decided boxes than there are, and it was reached. The search does not claim that; the
certificate says NOT_PROVEN_OPTIMAL as before. a17g2j_bound gives a proof for the single certificate.
"""
import a17g2h_search as S
import a17g2j_plan as L
import a17g2j_vector as X
import a8_basis, cg_generate as G, coupled_bernstein as B, poly_cert as P, poly_generate as PG
from a9_partition import verify
from cg_contract import canonical, integer, need, parse

CLASSIFIER = S.CLASSIFIER


def classify(q, bank, b, counts):
    """The classifier of a17g2h_search on one box: delivered tests, bank, proposed vector."""
    p = G.classify(q, b)
    if p['tag'] != 'UNKNOWN': return p
    for i, v in enumerate(bank):
        if P.prove(q, b, v): return {'tag': 'INSIDE', 'method': 'POLY_VECTOR', 'proof': i}
        if B.prove(q, b, v): return {'tag': 'INSIDE', 'method': 'COUPLED_BERNSTEIN', 'proof': i}
    return offer(q, b, counts) or p


def offer(q, b, counts):
    """a17g2h_search.offer with the descent of a17g2j_vector."""
    t = {}; p = X.propose(q, b, t); counts['offered'] += 1; counts['eigenproblems'] += t['eigenproblems']; counts['results'][t['result']] = counts['results'].get(t['result'], 0) + 1
    return p


def generate(o, work=17, previous=None):
    """(certificate, telemetry). `work` bounds the number of classified boxes, as in the other searches."""
    q = parse(o); integer(work, 1, 769); exact = {}; n = S.counters(); refused = dict(INSIDE=0, OUTSIDE=0, OPEN=0); late = plans = 0
    if previous is None: basis = a8_basis.propose(q); bank = list(reversed(PG.candidates(q, canonical(basis) if basis is not None else None))); kept = {}
    else: verify(o, previous); bank = previous['bank']; kept = {x['path']: x['proof'] for x in previous['leaves'] if x['proof']['tag'] != 'UNKNOWN'}
    shadow = L.Shadow(q, bank)
    known = lambda k: k in exact and exact[k]['tag'] != 'UNKNOWN'
    hope = lambda k: known(k) if k in exact else shadow.tag(k) in ('INSIDE', 'OUTSIDE')
    planner = L.Planner(q, hope, previous); status = None
    while status is None:
        goal, leaves = planner.plan(); plans += 1; todo = [k for p, k in leaves if p not in kept and k not in exact]; status = 'CONFIRMED'
        for k in sorted(filter(hope, todo), key=lambda k: k[0] + k[2]) + [k for k in todo if shadow.tag(k) == 'OPEN']:       # largest first; at the end what looks undecided
            if len(exact) == work: status = 'WORK_LIMIT'; break
            expected = hope(k); exact[k] = classify(q, bank, L.box(q, k), n)
            if not known(k): refused[shadow.tag(k)] += 1
            if known(k) != expected: late += known(k); planner.forget(k); status = None; break
    final, leaves = L.Planner(q, known, previous).plan(); need(status != 'CONFIRMED' or final == goal, 'PLAN_NOT_CONFIRMED')
    active = {p: kept[p] if p in kept else exact.get(k, S.UNKNOWN) for p, k in leaves}
    return (S.seal(o, q, bank, active, previous['digest'] if previous else None),
            dict(classifier=CLASSIFIER, epoch_probes_reported=len(exact), epoch_work_limit=work, vectors=n, attestation='GENERATOR_REPORT_ONLY',
                 plan=dict(status=status, plans=plans, refused=refused, late=late, evaluations=shadow.evaluations, open_cells=final)))
