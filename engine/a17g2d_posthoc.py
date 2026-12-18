"""A17g2d post hoc correction of the exploration (class A, docs/ADR-003).

Defect (automated review of PR #5 on a17g2d_study.py, line 51): a17g2d_study.leaves_at returns
1 + 3 splits as the largest leaf count of a fresh single epoch. a9_search.generate classifies both
axis splits of a leaf but keeps one pair (`pairs[ax]`), so a split replaces one leaf by two and adds
one leaf (CG-F70):

    leaves(1, w) <= 1 + splits(1, w) = 1 + floor((w - 1) / 4).

The leaf-count variants of the exploration were therefore fitted on measured leaf counts and
evaluated at an inflated count (25 instead of 9 at work 33), which made them look worse than they
are. The exploration file, its reading, and the stated reason for not adopting the leaf regressor
were wrong.

a17g2d_study.py is named by hash in A17g2d_PREREGISTRATION.json and recorded by the held-out
phase, so it is not edited. This module re-evaluates the same `simulate` code with the corrected
bound and adds, clearly labelled as post hoc, the held-out rows scored by the corrected leaf model.
Nothing here changes the registered model, the registered hypotheses or their verdicts.
"""
import a17g2c_cost as K
import a17g2c_study as S3
import a17g2d_cost as K2
import a17g2d_study as S4
from cg_contract import need

SCHEMA = 'cg-a17g2d-exploration-correction-v1'


def leaves_bound(work):
    """Largest leaf count of a fresh single epoch: one leaf more per completed split (CG-F70)."""
    need(type(work) is int and 1 <= work <= K.MAX_WORK, 'LEAVES_WORK')
    return 1 + (work - 1) // 4


def with_bound(f, *a):
    """Run f with a17g2d_study.leaves_at replaced by the corrected bound; restored afterwards,
    also on an exception. Same simulate code, only the bound differs."""
    old = S4.leaves_at; S4.leaves_at = leaves_bound
    try: return f(*a)
    finally: S4.leaves_at = old


def bound_check(rows):
    """The corrected bound holds on every stored row and is reached; the old one never is."""
    rows = K2.complete(rows)
    return dict(rows=len(rows), above_corrected=sum(r['leaves'] > leaves_bound(r['work']) for r in rows),
                at_corrected=sum(r['leaves'] == leaves_bound(r['work']) for r in rows),
                at_old=sum(r['leaves'] == S4.leaves_at(r['work']) for r in rows))


def heldout_leaf_model(rows, held, caps):
    """POST HOC, after the held-out data were seen: the corrected leaf variant (pooled fit on the
    stored A17g2c rows, leave-one-family-out envelope, margin 1.25) scored on the A17g2d held-out
    rows. Descriptive only; it cannot become a confirmatory result (ADR-003, rule 4)."""
    model = K2.fit(S4._as_leaves(K2.complete(rows)))
    single = {(r['model'], r['work']): r for r in held['runs'] if r['epochs'] == 1}
    cover = {x: 0 for x in K.ROLES}; admitted = feasible = failed = 0
    for d in K2.complete(held['demand']):
        p = K.predict(model, d['n'], leaves_bound(d['work']))
        for x in K.ROLES: cover[x] += d['roles'][x]['calls'] <= p[x]['upper']
        ok = S3._within(d['roles'], caps); pf = all(p[x]['upper'] <= caps['calls'] for x in K.ROLES)
        feasible += ok; admitted += ok and pf; failed += pf and single[(d['model'], d['work'])]['status'] != 'COMPLETE'
    return dict(status='POST_HOC_AFTER_HELDOUT_DESCRIPTIVE_ONLY', rows=len(K2.complete(held['demand'])), within_upper=cover,
                admitted=admitted, feasible=feasible, admitted_and_failed=failed, model_digest=K2.model_digest(model))


def correction(rows, held, caps):
    variants = [with_bound(S4.simulate, rows, caps, *v) for v in S4.VARIANTS if v[3] == 'leaves']
    return dict(
        schema=SCHEMA, release='HOLD', status='CLASS_A_CORRECTION_STORED_ROWS_ONLY_NO_NEW_RUN',
        defect='a17g2d_study.leaves_at returns 1 + 3 splits; the largest leaf count of a fresh single epoch is 1 + splits',
        bound_check=bound_check(rows + held['demand']), corrected_leaf_variants=variants,
        heldout_post_hoc=heldout_leaf_model(rows, held, caps),
        reading=('With the corrected bound the leaf-count variant is equivalent to the registered probe-count variant: '
                 'every row of every left-out family within its upper prediction in both, 112 against 110 of 130 stored '
                 'feasible cases admitted, and post hoc on the held-out rows the same coverage (60 of 60 per role) and the '
                 'same admissions (40 of 53, 0 failed). The registered statement that it admits far fewer cases (89) was '
                 'an artefact of the wrong bound. The leaf regressor neither helps nor hurts here; not adopting it costs '
                 'nothing measurable. The registered model, hypotheses and verdicts are unaffected.'))


def main():
    """Usage (inside engine/): python a17g2d_posthoc.py --out A17g2d_EXPLORATION_CORRECTION.json"""
    import argparse, json
    from pathlib import Path
    from cg_contract import sha
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True, type=Path); a = p.parse_args(); need(not a.out.exists(), 'OUTPUT_EXISTS')
    tb, hb = ((S4.ROOT / n).read_bytes() for n in S4.SOURCES); db = (S4.ROOT / 'A17g2d_HELDOUT.json').read_bytes()
    obj = correction(S4.pooled_rows(json.loads(tb), json.loads(hb)), json.loads(db), K.caps())
    obj['sources'] = {n: sha(b) for n, b in zip(S4.SOURCES + ('A17g2d_HELDOUT.json',), (tb, hb, db))}
    S4.write_new(a.out, obj)


if __name__ == '__main__':
    main()
