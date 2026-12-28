"""A17g2k review on the stored held-out runs: how much of the best possible gain is proven for every choice made there?

    python a17g2k_review_study.py --rows A17g2k_HELDOUT.jsonl.gz --out A17g2k_REVIEW.json

It also separates two things that the registered comparison mixes: what a rule knows, and how it searches. There the uniform prior was used
as delivered (greedy), while the rates and the forecast tried every batch.

Descriptive. Made after the registered evaluation, on the same rows, so it tests no hypothesis. All candidates of a series were run,
so the bound can be compared with the best gain that was really reached. A bound below it would be an error of the proof.
"""
from multiprocessing import Pool
from pathlib import Path
import argparse, itertools, json
import a17g2_coverage as C
import a17g2j_bound as B
import a17g2k_advice as D
import a17g2k_forecast as K
import a17g2k_review as W
import a17g2k_study as S
from cg_contract import F, need, parse, sha

SCHEMA = 'cg-a17g2k-review-study-v1'


def greedy(inst, size, value):
    """Largest gain first, ties by claim digest, as a17g2_coverage.greedy."""
    b = ()
    for _ in range(size):
        x = [i for i in C.eligible(inst) if i not in b]; best = min(x, key=lambda i: (-value((*b, i)), inst['ids'][i]), default=None)
        if best is None or value((*b, best)) == value(b): break
        b = (*b, best)
    return b


def alike(inst, n, size, sources, forecasts):
    """{objective: {search: batch}}: every objective with both searches."""
    r = S.rates(sources); told = [K.masks(f, n) for f in forecasts]; goals = dict(uniform=lambda b: S.expected(inst, b, F(1), F(1)), rates=lambda b: S.expected(inst, b, *r), forecast=lambda b: K.gain(inst, told, b))
    return {k: dict(greedy=greedy(inst, size, v), every=K.best(inst, size, v)) for k, v in goals.items()}


def measure(row):
    s = [(o, r['certificate']) for o, r in zip(row['sources'], row['source_runs'])]; c = row['candidates']; runs = [(o, r['certificate']) for o, r in zip(c, row['candidate_runs'])]; inst, n, real, can = W.prepare(s, c, [x for x, i in zip(runs, range(len(c))) if i in C.eligible(D.instance(s, c)[0])])
    qs = [parse(o) for o in c]; points = [[sorted(map(list, side)) for side in B.witnesses(q, W.FINE)] for q in qs]; scale = qs[0].depth + 1 + W.FINE; need(all(q.depth == qs[0].depth for q in qs), 'REVIEW_DEPTH'); out = {}
    for size in S.SIZES:
        if len(can) <= size: continue
        b = K.choose(inst, n, row['forecasts'], size)[0]; got, most = W.most(qs, inst, n, {i: real[i] for i in b}, can, size, points, scale)
        gain = {x: C.realized(inst, [real.get(i, (0, 0)) for i in range(len(qs))], x) for r in range(size + 1) for x in itertools.combinations(can, r)}; full = [v for x, v in gain.items() if len(x) == size]
        out[str(size)] = dict(batch=sorted(b), corrected_same=sorted(D.choose(inst, n, row['forecasts'], size)[0]) == sorted(b), gained=str(got * inst['unit']), best=str(max(full)), mean=str(sum(full, F(0)) / len(full)), most=str(most * inst['unit']),
                              alike={k: {h: str(gain[tuple(sorted(x))]) for h, x in v.items()} for k, v in alike(inst, n, size, s, row['forecasts']).items()})
    return dict(label=row['label'], kind=row['kind'], family=row['family'], sizes=out)


def summary(facts):
    d = [x for f in facts for x in f['sizes'].values()]; g, b, m = (sum((F(x[k]) for x in d), F(0)) for k in ('gained', 'best', 'most')); share = sorted(F(x['gained']) / F(x['most']) for x in d if F(x['most']))
    return dict(decisions=len(d), gained=str(g), best=str(b), most=str(m), proven_share=round(float(g / m), 4), reached_share=round(float(g / b), 4), median_share=round(float(share[len(share) // 2]), 4), least_share=round(float(share[0]), 4), proven_best=sum(x['gained'] == x['most'] for x in d), below_best=sum(F(x['most']) < F(x['best']) for x in d), corrected_same=sum(x['corrected_same'] for x in d),
                alike={k: {h: dict(share_of_best=round(float(sum(F(x['alike'][k][h]) for x in d) / b), 4), below_mean=sum(F(x['alike'][k][h]) < F(x['mean']) for x in d)) for h in ('greedy', 'every')} for k in ('uniform', 'rates', 'forecast')})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--rows', type=Path, required=True); p.add_argument('--out', type=Path, required=True); a = p.parse_args(argv)
    rows = S.load_rows([a.rows])[1]
    with Pool() as pool: facts = pool.map(measure, rows, chunksize=1)
    only = lambda k: [dict(f, sizes={s: v for s, v in f['sizes'].items() if s == k}) for f in facts]
    z = dict(schema=SCHEMA, release='HOLD', status='DESCRIPTIVE_NOT_REGISTERED', rows=dict(file=a.rows.name, content_sha256=sha(S.content(a.rows))), code_sha256={m: sha((S.ROOT / m).read_bytes()) for m in ('a17g2k_advice.py', 'a17g2k_review.py', 'a17g2k_review_study.py')},
             total=summary(facts), size={str(k): summary(only(str(k))) for k in S.SIZES}, kind={k: summary([f for f in facts if f['kind'] == k]) for k in S.KINDS}, family={k: summary([f for f in facts if f['family'] == k]) for k in S.HELDOUT['families']}, facts=facts)
    with a.out.open('x') as f: f.write(json.dumps(z, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
