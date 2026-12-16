"""A17g2 post hoc diagnostics. EXPLORATORY: written after the registered results were known.

Nothing here is a registered test. The script recomputes the coverage series of the 2x2
training models with the search kernel alone (no ledger, exact, deterministic), checks that
this reproduces the registered engine rows, and then looks at what the registered file does
not keep: the result of every single candidate and the direction of the newly resolved area.

Usage (inside engine/):  python a17g2_posthoc.py     (writes A17g2_POSTHOC.json)
"""
from fractions import Fraction as F
from pathlib import Path
import json
import a9_search
import a17g2_design as Dn
import a17g2_coverage as C
import a17g2_study as St
from a9_partition import box_for
from cg_contract import parse, need

FAMILIES = ('jordan', 'diagonal')


def kernel_cells(claim, work):
    cert, _ = a9_search.generate(claim, work); q = parse(claim)
    return [dict(box=list(map(str, box_for(q, x['path']))), tag=x['proof']['tag']) for x in cert['leaves']]


def series(claim, work):
    claims = St.series_claims(claim, St.SERIES_SOURCES + St.SERIES_CANDIDATES); k = len(St.SERIES_SOURCES)
    recs = [dict(claim=c, response=dict(data=dict(cells=kernel_cells(c, work)))) for c in claims]
    cand = [dict(label=r['claim']['epsilon'], claim=r['claim']) for r in recs[k:]]
    inst = C.from_records(recs[:k], cand); n = 2 ** max(parse(c).depth for c in claims)
    outcomes = [C.masks(parse(r['claim']), r['response']['data']['cells'], n) for r in recs[k:]]
    return inst, outcomes


def describe(inst, outcomes):
    m = len(inst['ids']); u = inst['unit']; rows = []
    for i in range(m):
        new_in = (C.unknown(inst, i) & outcomes[i][0]).bit_count() * u; new_out = (C.unknown(inst, i) & outcomes[i][1]).bit_count() * u
        rows.append(dict(epsilon=St.SERIES_CANDIDATES[i], width_before=str(C.width(inst, i)), own_new_inside=str(new_in),
                         own_new_outside=str(new_out), realized_alone=str(C.realized(inst, outcomes, [i]))))
    return rows


def main():
    registered = {s['model']: s for s in json.loads(Path('A17g2_MEASUREMENTS.json').read_text())['coverage']['engine']}
    out = []; same = total = 0; new_in = new_out = F(0); best = {e: 0 for e in St.SERIES_CANDIDATES}
    for fam in FAMILIES:
        for label, claim in Dn.family(fam):
            for work in (33, 65):
                inst, outcomes = series(claim, work); rows = describe(inst, outcomes)
                comp = C.comparison(inst, outcomes, St.BATCH_SIZES) if len(C.eligible(inst)) >= max(St.BATCH_SIZES) else []
                if work == St.SERIES_PROFILE[1]:
                    for a, b in zip(comp, registered[label]['rows']):
                        total += 1; same += all(a[k] == b[k] for k in ('greedy', 'realized_greedy', 'realized_mean', 'realized_best'))
                    new_in += sum((F(r['own_new_inside']) for r in rows), F(0)); new_out += sum((F(r['own_new_outside']) for r in rows), F(0))
                    top = max(F(r['realized_alone']) for r in rows)
                    if top > 0:
                        for r in rows: best[r['epsilon']] += F(r['realized_alone']) == top
                out.append(dict(model=label, family=fam, work=work, candidates=rows,
                                greedy_against_mean=[dict(k=r['k'], greedy=r['realized_greedy'], mean=r['realized_mean'], best=r['realized_best']) for r in comp]))
    need(total > 0 and same == total, 'KERNEL_DOES_NOT_REPRODUCE_REGISTERED_ROWS')
    result = dict(schema='cg-a17g2-posthoc-v1', status='EXPLORATORY_POST_HOC_NOT_REGISTERED', release='HOLD',
                  scope='2x2 training models, search kernel without ledger, sources 1/4 and 3/4, five candidates',
                  kernel_reproduces_registered_rows=dict(rows=total, identical=same),
                  direction_at_33_probes=dict(new_inside_area=str(new_in), new_outside_area=str(new_out),
                                              outside_share=str(new_out / (new_in + new_out)) if new_in + new_out else None),
                  best_single_candidate_at_33_probes=best, series=out)
    Path('A17g2_POSTHOC.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: result[k] for k in ('kernel_reproduces_registered_rows', 'direction_at_33_probes', 'best_single_candidate_at_33_probes')}, indent=1))


if __name__ == '__main__': main()
