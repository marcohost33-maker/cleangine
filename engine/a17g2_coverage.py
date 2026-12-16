"""A17g2: transfer-aware batch objective -- prototype, analysis only. RELEASE HOLD.

A17g ranks candidates by their own uncertainty width U-L and adds the widths of a batch.
That sum ignores the proven inclusion order: a result for one candidate transfers INSIDE
cells to every proven superset and OUTSIDE cells to every proven subset (CG-F49).

This module scores a batch S by the area it is expected to resolve over ALL candidates:

    f_rho(S) = sum over cells c of |c| * E[ sum over unknown candidates t of
               1 - (1 - rho)^{ #{ s in S : s covers t under the labeling } } ]      (CG-F56)

Model (stated, not proven about the engine): per cell, the candidates whose status is
unknown carry a uniform prior over the labelings that are monotone in the proven order;
cells are independent; a sampled candidate resolves a cell with probability rho and the
result then transfers along the order. s covers t if (s is INSIDE and s <= t) or
(s is OUTSIDE and t <= s). rho = 1 is the ideal classifier.

Facts used: for a fixed labeling the cover count is modular in S and x -> 1-(1-rho)^x is
concave and nondecreasing, so f_rho is monotone submodular. Greedy selection of k items
therefore reaches at least (1 - 1/e) of the best k-set under the model (Nemhauser,
Wolsey, Fisher 1978). If no two candidates are comparable, f_1 is the A17g width sum.

Not wired into a17g_adaptive.decide/initialize. No authorization, no ledger.
"""
from fractions import Fraction as F
import copy, itertools
import a17c_sweep as S
import a17g_adaptive as G
from cg_contract import canonical, sha, need, parse, area, integer

MAX_CANDIDATES = 12
WORK_CAP = 4_000_000


def instance(ids, rel, inside, outside, full, unit, sampled=None):
    """Validated instance. Masks are Python ints over one common cell set `full`."""
    m = len(ids)
    need(type(ids) is list and 1 <= m <= MAX_CANDIDATES and len(set(ids)) == m, 'CANDIDATE_COUNT')
    need(all(type(x) is str and x for x in ids), 'CANDIDATE_ID')
    need(type(rel) is list and len(rel) == m and all(type(r) is list and len(r) == m and
                                                      all(type(v) is bool for v in r) for r in rel), 'RELATION_SHAPE')
    need(all(rel[i][i] for i in range(m)), 'RELATION_REFLEXIVE')
    need(all(rel[i][k] for i in range(m) for j in range(m) for k in range(m) if rel[i][j] and rel[j][k]),
         'RELATION_TRANSITIVITY')
    need(type(full) is int and full > 0 and type(unit) is F and unit > 0, 'CELL_SET')
    need(len(inside) == m and len(outside) == m, 'MASK_COUNT')
    need(all(type(x) is int and x >= 0 and x & ~full == 0 for x in list(inside) + list(outside)), 'MASK_RANGE')
    inside = list(inside); outside = list(outside)
    # Close the known statuses under the proven order (idempotent for transfer-derived input).
    for i in range(m):
        for j in range(m):
            if rel[i][j]:
                inside[j] |= inside[i]; outside[i] |= outside[j]
    need(all(not inside[i] & outside[i] for i in range(m)), 'TRANSFER_CONTRADICTION')
    sampled = [False] * m if sampled is None else list(sampled)
    need(len(sampled) == m and all(type(v) is bool for v in sampled), 'SAMPLED_FLAGS')
    return dict(ids=list(ids), rel=[list(r) for r in rel], inside=inside, outside=outside, full=full,
                unit=unit, sampled=sampled)


def unknown(inst, i):
    return inst['full'] & ~(inst['inside'][i] | inst['outside'][i])


def width(inst, i):
    return unknown(inst, i).bit_count() * inst['unit']


def eligible(inst):
    return [i for i in range(len(inst['ids'])) if not inst['sampled'][i] and unknown(inst, i)]


def classes(inst):
    """{tuple of unknown candidates: number of cells}. Only the unknown set matters per cell."""
    blocks = [((), inst['full'])]
    for i in range(len(inst['ids'])):
        u = unknown(inst, i); nxt = []
        for key, mask in blocks:
            a = mask & u; b = mask & ~u
            if a: nxt.append((key + (i,), a))
            if b: nxt.append((key, b))
        blocks = nxt
    out = {}
    for key, mask in blocks:
        if key: out[key] = out.get(key, 0) + mask.bit_count()
    need(sum(2 ** len(k) for k in out) * len(inst['ids']) <= WORK_CAP, 'COVERAGE_WORK_CAP')
    return out


def labelings(inst, members):
    """All INSIDE-sets that are up-sets of the proven order restricted to `members`."""
    rel = inst['rel']; out = []
    for bits in range(2 ** len(members)):
        ins = {t for n, t in enumerate(members) if bits >> n & 1}
        if all(j in ins for i in ins for j in members if rel[i][j]): out.append(frozenset(ins))
    return out


def expected(inst, batch, rho=F(1)):
    """f_rho(batch) as an exact rational area."""
    need(type(rho) is F and 0 <= rho <= 1, 'RATE_RANGE')
    batch = sorted(set(batch)); m = len(inst['ids'])
    need(all(type(s) is int and 0 <= s < m for s in batch), 'BATCH_INDEX')
    rel = inst['rel']; total = F(0); miss = 1 - rho
    for members, cells in classes(inst).items():
        picks = [s for s in batch if s in members and not inst['sampled'][s]]
        if not picks: continue
        labs = labelings(inst, members); acc = F(0)
        for ins in labs:
            for t in members:
                n = sum(1 for s in picks if (rel[s][t] if s in ins else rel[t][s]))
                if n: acc += 1 - miss ** n
        total += cells * acc / len(labs)
    return total * inst['unit']


def proxy(inst, batch):
    """A17g objective: sum of the candidates' own widths (CG-F51)."""
    return sum((width(inst, i) for i in set(batch)), F(0))


def prefix(inst, k):
    """A17g ranking: widest first, ties by candidate id (claim digest)."""
    integer(k, 0, MAX_CANDIDATES)
    return sorted(eligible(inst), key=lambda i: (-width(inst, i), inst['ids'][i]))[:k]


def greedy(inst, k, rho=F(1)):
    """Largest marginal gain first, ties by candidate id. Stops when nothing is gained."""
    integer(k, 0, MAX_CANDIDATES); chosen = []; value = F(0); steps = []
    for _ in range(k):
        best = None
        for i in eligible(inst):
            if i in chosen: continue
            v = expected(inst, chosen + [i], rho); key = (-(v - value), inst['ids'][i])
            if best is None or key < best[0]: best = (key, i, v)
        if best is None or best[2] == value: break
        chosen.append(best[1]); steps.append(dict(id=inst['ids'][best[1]], gain=str(best[2] - value), value=str(best[2])))
        value = best[2]
    return chosen, steps


def exhaustive(inst, k, rho=F(1)):
    """Best batch of at most k eligible candidates under the model. Reference, exponential."""
    integer(k, 0, MAX_CANDIDATES); e = eligible(inst); n = min(k, len(e)); best = (F(0), ())
    for combo in itertools.combinations(e, n):
        v = expected(inst, combo, rho)
        if v > best[0] or (v == best[0] and tuple(inst['ids'][i] for i in combo) < tuple(inst['ids'][i] for i in best[1])):
            best = (v, combo)
    return best[0], list(best[1])


def realized(inst, outcomes, batch):
    """Total width reduction over all candidates once `batch` has returned `outcomes`.
    outcomes[i] = (inside mask, outside mask) of candidate i; any classifier, not only the ideal one."""
    m = len(inst['ids']); rel = inst['rel']; total = 0
    need(len(outcomes) == m, 'OUTCOME_COUNT')
    for t in range(m):
        I = inst['inside'][t]; O = inst['outside'][t]
        for s in set(batch):
            a, b = outcomes[s]; need(type(a) is int and type(b) is int and (a | b) & ~inst['full'] == 0, 'MASK_RANGE')
            if rel[s][t]: I |= a
            if rel[t][s]: O |= b
        need(not I & O, 'TRANSFER_CONTRADICTION')
        total += unknown(inst, t).bit_count() - (inst['full'] & ~(I | O)).bit_count()
    return total * inst['unit']


# ---- engine binding -------------------------------------------------------------------------

def masks(q, cells, n):
    """(inside, outside) masks of one partition on the common dyadic n x n grid (engine layout)."""
    g = S.grid(q, dict(data=dict(cells=cells)), n)
    return tuple(int.from_bytes(bytes(v == t for v in g), 'little') for t in (1, 2))


def from_records(records, candidates):
    """Instance from source partitions and candidate claims. Same inclusion test, grid and
    transfer rule as a17g_adaptive.evaluate; its intervals are reproduced exactly."""
    need(type(records) is list and 1 <= len(records) <= MAX_CANDIDATES, 'SOURCE_COUNT')
    need(type(candidates) is list and 1 <= len(candidates) <= MAX_CANDIDATES, 'CANDIDATE_COUNT')
    qs = [parse(v['claim']) for v in records]; cq = [parse(c['claim']) for c in candidates]
    need(all(q.domain == qs[0].domain for q in qs + cq), 'COMMON_DOMAIN_REQUIRED')
    need(len({G.semantic(q) for q in cq}) == len(cq), 'DUPLICATE_SEMANTIC_CANDIDATE')
    n = 2 ** max(q.depth for q in qs + cq); N = n * n; full = int.from_bytes(b'\x01' * N, 'little')
    raw = [masks(q, v['response']['data']['cells'], n) for v, q in zip(records, qs)]
    inside = []; outside = []
    for q in cq:
        I = O = 0
        for s, (a, b) in zip(qs, raw):
            if G.inclusion(s, q): I |= a
            if G.inclusion(q, s): O |= b
        inside.append(I); outside.append(O)
    rel = [[G.inclusion(a, b) for b in cq] for a in cq]
    done = {G.semantic(q) for q in qs}
    return instance([sha(canonical(c['claim'])) for c in candidates], rel, inside, outside, full,
                    area(qs[0].domain) / N, [G.semantic(q) in done for q in cq])


def batch_plan(candidates, batch, epochs, work):
    """A standard A17c/A17d plan for the chosen batch (validated). Creating a workspace from it
    is ordinary plan admission by the operator; this module authorizes nothing."""
    need(len(batch) >= 1, 'EMPTY_BATCH'); t = S.budget(epochs, work)
    plan = dict(schema=S.SCHEMA, cases=[dict(id=f'case-{j + 1:02}', **copy.deepcopy(candidates[i]))
                                        for j, i in enumerate(batch)],
                epochs=epochs, work=work, total={k: t[k] * len(batch) for k in S.FIELDS})
    S.validate_plan(plan)
    return plan


# ---- exact reference geometry ----------------------------------------------------------------

def jordan_radius2(eps, b):
    """A = [[a, b], [0, a]]: sigma_min(zI - A) <= eps  <=>  |z - a|^2 <= eps^2 + eps*|b|  (CG-F57).
    Rational for rational eps and real rational b."""
    need(type(eps) is F and eps > 0 and type(b) is F, 'JORDAN_PARAMETERS')
    return eps * eps + eps * abs(b)


def disk_masks(center, r2, domain, n):
    """Ideal grid classifier of a closed disk: INSIDE if the cell lies in the disk, OUTSIDE if it
    is disjoint from it, else UNKNOWN. Exact rationals; engine layout (index y*n+x, one byte per cell)."""
    cx, cy = center; x0, x1, y0, y1 = domain; integer(n, 1, 64)
    need(all(type(v) is F for v in (cx, cy, r2, x0, x1, y0, y1)) and r2 >= 0 and x0 < x1 and y0 < y1, 'DISK_PARAMETERS')
    dx = (x1 - x0) / n; dy = (y1 - y0) / n; ins = bytearray(n * n); out = bytearray(n * n)
    for y in range(n):
        b0 = y0 + y * dy; b1 = b0 + dy
        fy = max(abs(b0 - cy), abs(b1 - cy)); ny = max(b0 - cy, cy - b1, F(0))
        for x in range(n):
            a0 = x0 + x * dx; a1 = a0 + dx
            fx = max(abs(a0 - cx), abs(a1 - cx)); nx = max(a0 - cx, cx - a1, F(0))
            if fx * fx + fy * fy <= r2: ins[y * n + x] = 1
            elif nx * nx + ny * ny > r2: out[y * n + x] = 1
    return int.from_bytes(bytes(ins), 'little'), int.from_bytes(bytes(out), 'little')


def jordan_series(b, sources, candidates, domain=(F(-3), F(3), F(-3), F(3)), n=16, a=F(-1), ids=None):
    """Exact-geometry series for one Jordan model: instance from ideal source classifications,
    the ideal outcome of every candidate, and the mean resolved domain fraction of the sources.
    The order is the chain of epsilon values."""
    need(len(set(candidates)) == len(candidates) and not set(sources) & set(candidates), 'SERIES_EPSILON')
    N = n * n; full = int.from_bytes(b'\x01' * N, 'little'); unit = (domain[1] - domain[0]) * (domain[3] - domain[2]) / N
    src = [disk_masks((a, F(0)), jordan_radius2(e, b), domain, n) for e in sources]
    outcomes = [disk_masks((a, F(0)), jordan_radius2(e, b), domain, n) for e in candidates]
    inside = []; outside = []
    for e in candidates:
        I = O = 0
        for s, (x, y) in zip(sources, src):
            if s <= e: I |= x
            if s >= e: O |= y
        inside.append(I); outside.append(O)
    rel = [[x <= y for y in candidates] for x in candidates]
    rate = sum((F((x | y).bit_count(), N) for x, y in src), F(0)) / len(src)
    ids = [f'eps={e}' for e in candidates] if ids is None else ids
    return instance(ids, rel, inside, outside, full, unit), outcomes, rate


# ---- comparison -----------------------------------------------------------------------------

def comparison(inst, outcomes, batch_sizes, rate=None):
    """Greedy (rho=1) against the width rule, the tie-class average and the oracle, per batch size."""
    e = eligible(inst); rows = []
    for k in batch_sizes:
        need(1 <= k <= len(e), 'BATCH_SIZE')
        g, _ = greedy(inst, k); p = prefix(inst, k); opt_value, opt = exhaustive(inst, k)
        every = sorted(realized(inst, outcomes, c) for c in itertools.combinations(e, k))
        rg = realized(inst, outcomes, g)
        row = dict(k=k, greedy=[inst['ids'][i] for i in g], prefix=[inst['ids'][i] for i in p],
                   model_optimum=[inst['ids'][i] for i in opt],
                   realized_greedy=str(rg), realized_prefix=str(realized(inst, outcomes, p)),
                   realized_model_optimum=str(realized(inst, outcomes, opt)),
                   realized_mean=str(sum(every, F(0)) / len(every)), realized_best=str(every[-1]),
                   realized_worst=str(every[0]), subsets=len(every),
                   greedy_rank=1 + sum(v > rg for v in every), regret=str(every[-1] - rg),
                   width_sum_greedy=str(proxy(inst, g)), f1_greedy=str(expected(inst, g)),
                   f1_model_optimum=str(opt_value),
                   tied_widths=len({width(inst, i) for i in e}) == 1)
        if rate is not None: row['frate_greedy'] = str(expected(inst, g, rate))
        rows.append(row)
    return rows
