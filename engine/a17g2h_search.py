"""A17g2h: partition search with the better vectors. Same certificate, same delivered verifiers.

  upgrade(o, c)          a delivered cg-a9-partition-v1 certificate in, its verified refinement out:
                         every UNKNOWN leaf is offered to a17g2h_vector.propose, nothing else changes.
                         The paths stay, certified leaves stay byte for byte, so the interval can only
                         shrink from above (CG-F93: never worse, for every input).
  generate(o, work, p)   the search of a9_search with one more step after the classifier and the bank.
                         A cell keeps every tag the delivered search gives it; only UNKNOWN can become
                         INSIDE. The search is greedy, so a partition of equal size is not promised to
                         be better than the delivered one. The study measures that.

No policy is added to a verifier. The partition receipt states PARTITION_SOUNDNESS_ONLY and
NOT_PROVEN_OPTIMAL, and that stays true for any leaf that passes the exact check. The optimality
certificate of cg_verify is bound to the V1 policy and is not produced here.
"""
import a17g2h_vector as X
import a8_basis, cg_generate as G, coupled_bernstein as B, poly_cert as P, poly_generate as PG
from a9_partition import SCHEMA, box_for, identity, verify
from cg_contract import F, MAX_CERT, area, canonical, integer, need, parse, sha, split

CLASSIFIER = 'A9_BANK_THEN_PROPOSED_VECTOR_V2'
UNKNOWN = {'tag': 'UNKNOWN', 'method': 'NONE'}


def seal(o, q, bank, active, parent):
    """Certificate for the leaves in `active`, in the delivered schema."""
    size = {t: sum((area(box_for(q, k)) for k, p in active.items() if p['tag'] == t), F(0)) for t in ('INSIDE', 'UNKNOWN')}
    c = {'schema': SCHEMA, 'claim_sha256': sha(canonical(o)), 'bank': bank, 'leaves': [{'path': k, 'proof': p} for k, p in sorted(active.items())],
         'interval': [str(size['INSIDE']), str(size['INSIDE'] + size['UNKNOWN'])], 'parent': parent, 'release': 'HOLD'}
    c['digest'] = identity(c); need(len(canonical(c)) <= MAX_CERT, 'CERT_SIZE'); return c


def offer(q, b, counts):
    """The V2 step on one UNKNOWN box."""
    t = {}; p = X.propose(q, b, t); counts['offered'] += 1; counts['eigenproblems'] += t['eigenproblems']; counts['results'][t['result']] = counts['results'].get(t['result'], 0) + 1
    return p


def counters(): return dict(offered=0, eigenproblems=0, results={})


def upgrade(o, previous):
    """(certificate, telemetry). The certificate is `previous` itself if no leaf could be added."""
    q = parse(o); verify(o, previous); active = {x['path']: x['proof'] for x in previous['leaves']}; n = counters(); added = 0
    for k, p in active.items():
        if p['tag'] != 'UNKNOWN': continue
        w = offer(q, box_for(q, k), n)
        if w is not None: active[k] = w; added += 1
    c = seal(o, q, previous['bank'], active, previous['digest']) if added else previous
    return c, dict(classifier=CLASSIFIER, added=added, vectors=n, attestation='GENERATOR_REPORT_ONLY')


def generate(o, work=17, previous=None, vectors=True):
    """(certificate, telemetry). vectors=False is the delivered search, certificate byte for byte."""
    q = parse(o); integer(work, 1, 769); cache = {}; n = counters(); probes = 0
    if previous is None:
        basis = a8_basis.propose(q); bank = list(reversed(PG.candidates(q, canonical(basis) if basis is not None else None))); active = {'': UNKNOWN}
    else:
        verify(o, previous); bank = previous['bank']; active = {x['path']: x['proof'] for x in previous['leaves']}

    def classify(b):
        nonlocal probes
        if b in cache: return cache[b]
        need(probes < work, 'WORK_BUDGET'); probes += 1; p = G.classify(q, b)
        if p['tag'] == 'UNKNOWN':
            for i, v in enumerate(bank):
                if P.prove(q, b, v): p = {'tag': 'INSIDE', 'method': 'POLY_VECTOR', 'proof': i}; break
                if B.prove(q, b, v): p = {'tag': 'INSIDE', 'method': 'COUPLED_BERNSTEIN', 'proof': i}; break
        if p['tag'] == 'UNKNOWN' and vectors: p = offer(q, b, n) or p
        cache[b] = p; return p

    if previous is None: active[''] = classify(q.domain)
    elif vectors:                                                                    # leaves of the parent were never offered
        for k, p in active.items():
            if p['tag'] == 'UNKNOWN': active[k] = offer(q, box_for(q, k), n) or p
    while len(active) < q.budget:
        opts = [(k, box_for(q, k)) for k, p in active.items() if len(k) < q.depth and p['tag'] == 'UNKNOWN']
        if not opts: break
        k, b = min(opts, key=lambda x: (-area(x[1]), len(x[0]), x[0])); boxes = [split(b, a) for a in (0, 1)]
        if probes + len({x for pair in boxes for x in pair if x not in cache}) > work: break
        pairs = [[(x, classify(x)) for x in pair] for pair in boxes]
        ax = min((0, 1), key=lambda a: (sum(area(x) for x, p in pairs[a] if p['tag'] == 'UNKNOWN'), -(b[2 * a + 1] - b[2 * a]), a)); del active[k]
        for i, (x, p) in enumerate(pairs[ax]): active[k + str(2 * ax + i)] = p
    return (seal(o, q, bank, active, previous['digest'] if previous else None),
            dict(classifier=CLASSIFIER if vectors else 'A9_BANK', epoch_probes_reported=probes, epoch_work_limit=work, vectors=n, attestation='GENERATOR_REPORT_ONLY'))


def exclusions(o, c):
    """For every UNKNOWN leaf: does an exact proof exist that no constant vector certifies it?

    A statement about VECTOR leaves only: such a cell may still lie inside the pseudospectrum."""
    q = parse(o); verify(o, c); out = dict(unknown=0, excluded=0, open=[], missed=[])
    for x in c['leaves']:
        if x['proof']['tag'] != 'UNKNOWN': continue
        b = box_for(q, x['path']); t = {}; w = X.propose(q, b, t); out['unknown'] += 1
        if w is not None: out['missed'].append(x['path'])
        elif X.excluded(q, b, t['point']): out['excluded'] += 1
        else: out['open'].append(x['path'])
    return out
