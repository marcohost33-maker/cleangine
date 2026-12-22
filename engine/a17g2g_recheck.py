"""A17g2g, corrected evaluation beside the registered one (docs/ADR-003, class A; post-hoc).

The registered evaluation reads only runs whose analysis finished. A run that broke off, or whose
analysis raised, is listed but weakens no verdict, and a witness leaf that cg_verify.check_leaf
rejects raises there, so it removes its run instead of falsifying H5 (NR14). This module decides the
seven hypotheses again from the stored cells, without an engine run, so that missing evidence never
helps a hypothesis:

  universal claims (H1, H2, H3, H5, H6)  one counterexample falsifies; otherwise every planned run
                                         must have been read, else INCONCLUSIVE
  existence claims (H4, H7)              one example suffices; without one every planned run must
                                         have been read, else INCONCLUSIVE instead of FALSIFIED

The falsifiers are the registered ones. The registered files stay as they are.
"""
import argparse, json
from fractions import Fraction as F
from pathlib import Path
from cg_contract import Invalid, need, parse, sha
import a17g2f_independent as I
import a17g2g_study as S
import a17g2g_union as U

SCHEMA = 'cg-a17g2g-recheck-v1'
REJECTED = ('FALSE_VECTOR', 'ZERO_VECTOR', 'WITNESS_SHAPE', 'UNION_WITNESS_REJECTED')
OPEN = ('INSIDE_ONE', 'OUTSIDE')
NOT_INSIDE = ('OUTSIDE', 'TOUCH', 'CROSSING')          # UNDECIDED refutes nothing: the cover search ended at its limit


def planned(models):
    """Every run of the design with the claim it must have."""
    return {(m['label'], tuple(d), k, w): S.claim(m, d) for m in models for d in m['domains'] for k, w in S.PROFILES}


def attempt(claim, box):
    """(NONE | ACCEPTED | REJECTED, detail) for the pair witness on one box. Any other error propagates."""
    try: w = U.pair_witness(claim, box)
    except Invalid as e:
        if str(e) not in REJECTED: raise
        return 'REJECTED', str(e)
    return ('NONE', None) if w is None else ('ACCEPTED', w)


def read(row, ref):
    """(facts, problems) of one run. The engine reports two things, cells and an interval; each is
    judged on its own. A problem blocks a favourable verdict, and the facts found beside it still
    count, so a counterexample is never lost to a second fault."""
    c = row['claim']; q = parse(c); problems = []; cells = row.get('cells')
    diagonal = all(q.a[i][j] == U.ZERO for i in range(q.n) for j in range(q.n) if i != j)
    bounds = []
    for k in S.REFERENCES:
        try:
            if ref.get(k) is not None: lo, hi = map(F, ref[k]); need(lo <= hi, 'REFERENCE_ORDER'); bounds.append((lo, hi))
        except Exception as e: problems.append(f'REFERENCE_{k}:{type(e).__name__}:{str(e)[:80]}')
    if not bounds: problems.append('NO_REFERENCE')
    out = dict(diagonal=diagonal, violations=0, joint_certified=0, joint_unknown=False, open=False,
               area_violated=any(x[0] > y[1] for x in bounds for y in bounds), offered=0, rejected=[], conflicts=0, leaves=[])
    def area(name, interval):
        try: lo, hi = map(F, interval); out['area_violated'] |= any(I.verdict(b, lo, hi) == 'VIOLATED' for b in bounds)
        except Exception as e: problems.append(f'{name}:{type(e).__name__}:{str(e)[:80]}')
    area('REPORTED_INTERVAL', row.get('interval'))
    try: a = U.audit(c, cells)
    except Exception as e: problems.append(f'CELLS:{type(e).__name__}:{str(e)[:80]}'); return out, problems
    area('RECOMPUTED_INTERVAL', a['interval'])
    if a['interval'] != row.get('interval'): problems.append('INTERVAL')
    if 'UNDECIDED' in a['classes']: problems.append('UNDECIDED_CELLS')
    out.update(violations=len(a['violations']), joint_certified=a['certified']['INSIDE_JOINT']['cells'],
               joint_unknown=F(a['unknown_by_class']['INSIDE_JOINT']) > 0, open=any(F(a['unknown_by_class'][k]) > 0 for k in OPEN))
    for i, (x, k) in enumerate(zip(cells, a['classes'])):
        if not diagonal or x['tag'] != 'UNKNOWN': continue
        out['offered'] += 1
        try: what, w = attempt(c, tuple(map(F, x['box'])))
        except Exception as e: problems.append(f'CELL_{i}:{type(e).__name__}:{str(e)[:80]}'); continue
        if what == 'REJECTED': out['rejected'].append(dict(index=i, reason=w))
        elif what == 'ACCEPTED': out['leaves'].append(dict(index=i, **w)); out['conflicts'] += k in NOT_INSIDE
    return out, problems


def collect(rows, refs, plan):
    """Facts by run, and the reasons why a planned run could not be read in full. A run whose claim
    is not the planned one says nothing about the design: it gives no facts, for or against."""
    index = {}
    for r in rows:
        key = (r['model'], tuple(r['domain']), r['epochs'], r['work']); need(key in plan and key not in index, 'RECHECK_PLAN'); index[key] = r
    facts, withheld = {}, {}
    for key in plan:
        r = index.get(key); problems = []
        if r is None: problems = ['MISSING']
        elif r.get('status') != 'COMPLETE': problems = ['STATUS_' + str(r.get('status'))]
        else:
            try: need(r['claim'] == plan[key], 'CLAIM_NOT_IN_DESIGN'); facts[key], problems = read(r, refs.get(key[0] + '|' + ','.join(key[1]), {}))
            except Exception as e: problems = [f'{type(e).__name__}:{str(e)[:80]}']
        if problems: withheld[key] = problems
    return facts, withheld


def decide(facts, withheld):
    """Universal claims need every planned run, existence claims need one example from a run read in
    full. A verdict is given only if no content of the withheld runs could change it."""
    sound = [f for k, f in facts.items() if k not in withheld]; x = list(facts.values()); diagonal = [f for f in x if f['diagonal']]; jordan = [f for f in x if not f['diagonal']]
    def universal(broken, support): return 'FALSIFIED' if broken else 'INCONCLUSIVE' if withheld or not support else 'NOT_FALSIFIED'
    def exists(example, support): return 'NOT_FALSIFIED' if example else 'INCONCLUSIVE' if withheld or not support else 'FALSIFIED'
    return dict(H1=universal(any(f['violations'] for f in x), x), H2=universal(any(f['area_violated'] for f in x), x),
                H3=universal(any(f['joint_certified'] for f in x), x), H4=exists(any(f['joint_unknown'] for f in sound), x),
                H5=universal(any(f['rejected'] or f['conflicts'] for f in x), any(f['leaves'] for f in x)),
                H6=universal(any(f['open'] for f in diagonal), diagonal), H7=exists(any(f['open'] and not f['diagonal'] for f in sound), jordan))


def recheck(x, models=S.HELDOUT):
    """The report for one held-out file. The analysis stored by the registered runner is only compared;
    it is absent where that analysis raised."""
    need(x['schema'] == S.SCHEMA and x['part'] == 'heldout', 'RECHECK_INPUT'); plan = planned(models)
    facts, withheld = collect(x['rows'], x['references'], plan); new = decide(facts, withheld)
    stored = {(r['model'], tuple(r['domain']), r['epochs'], r['work']): r for r in x['rows']}
    old = {k: (stored[k]['witness'] or dict(leaves=[]))['leaves'] for k in facts if 'witness' in stored[k]}
    return dict(planned=len(plan), read_in_full=len(plan) - len(withheld), withheld=[dict(run=[k[0], list(k[1]), k[2], k[3]], reasons=v) for k, v in withheld.items()],
                witness=dict(offered=sum(f['offered'] for f in facts.values()), accepted=sum(len(f['leaves']) for f in facts.values()),
                             rejected=sum(len(f['rejected']) for f in facts.values()), conflicts=sum(f['conflicts'] for f in facts.values()), leaves_equal_stored=all(v == facts[k]['leaves'] for k, v in old.items()), runs_compared_with_stored=len(old)),
                hypotheses={h: dict(registered=x['hypotheses'][h], corrected=new[h]) for h in sorted(new)}, changed=[h for h in sorted(new) if new[h] != x['hypotheses'][h]])


def main():
    a = argparse.ArgumentParser(description='Corrected evaluation of the stored held-out runs (post-hoc, ADR-003 class A)')
    a.add_argument('--heldout', type=Path, required=True); a.add_argument('--out', type=Path, required=True); a = a.parse_args()
    raw = a.heldout.read_bytes(); report = recheck(json.loads(raw))
    r = dict(schema=SCHEMA, status='POST_HOC_CORRECTED_ANALYSIS_BESIDE_THE_REGISTERED_ONE', release='HOLD', heldout_sha256=sha(raw),
             code_sha256={n: sha(Path(__file__).with_name(n).read_bytes()) for n in ('a17g2g_recheck.py', 'a17g2g_study.py', 'a17g2g_union.py')},
             deviation=dict(adr='ADR-003', defect_class='A', timing='after the held-out runs were seen', engine_runs=0,
                            reason='the registered evaluation drops runs whose analysis raised, and a rejected witness leaf raises (NR14)'), report=report)
    with a.out.open('x') as f: f.write(json.dumps(r, indent=1, sort_keys=True) + '\n')
    print(json.dumps(report, indent=1))


if __name__ == '__main__': main()
