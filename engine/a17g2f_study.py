"""A17g2f study: the stored A17g2b area rows against the independent reference.

Reads A17g2b_MEASUREMENTS.json and A17g2d_ERRATUM_A17g2b.json (both frozen, bound by SHA-256),
runs no engine and repeats no measurement. For every stored row it reports

  oracle_vs_fine      do the exact enclosure of a17g2b_oracle.area_bounds and the enclosure of
                      a17g2f_independent.fine intersect (they must, if both are right); None
                      where the oracle has no closed form (a disk crossing several edges)
  erratum_vs_fine     do the corrected decimal bounds of the A17g2d erratum intersect `fine`
  stored_upper_below  is the upper bound printed by A17g2b below the lower end of `fine`
                      (the A17g2d defect, shown here without the oracle)
  verdict_fine, verdict_slices
                      the position of the engine interval against each independent enclosure
  fine_margin         distance of the `fine` enclosure from the nearer end of the engine
                      interval (rounded down), for rows that `fine` finds CONTAINED

and, once per run, the comparison with bounds computed by another author (EXTERNAL).

    python -B a17g2f_study.py            # writes A17g2f_INDEPENDENT.json, refuses to overwrite
    python -B a17g2f_study.py --check    # recomputes and compares with the shipped file
"""
import json, sys
from fractions import Fraction as F
from pathlib import Path
import a17g2b_oracle as O
import a17g2d_bounds as B
import a17g2f_independent as I
from cg_contract import need, canonical, sha

ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2f-independent-v2'
OUT = 'A17g2f_INDEPENDENT.json'
SOURCES = ('A17g2b_MEASUREMENTS.json', 'A17g2d_ERRATUM_A17g2b.json')
CODE = ('a17g2f_independent.py', 'a17g2f_study.py', 'a17g2b_oracle.py', 'a17g2d_bounds.py')
SLICE_DIGITS = 12
MARGIN_DIGITS = 12
# Bounds by another author for the geometry of the rows /audit/47, /57, /61, /70: integer
# subdivision without pi, caps or roots (007acc2 review session 0105a454, answer R2, 2026-12-21).
EXTERNAL = dict(source='007acc2 review 0105a454 R2 (2026-12-21), integer subdivision, 12 levels',
                disk=(F(-1), F(0), F(201, 16)), domain=(F(-3), F(3), F(-3), F(3)),
                bounds=(F(3974805, 131072), F(31813317, 1048576)))
CAP_GRID = tuple((F(i, 16), F(j, 4)) for j in (1, 2, 5, 9, 50) for i in range(0, 64, 3) if F(i, 16) ** 2 < F(j, 4))


def _meets(a, b): return a[0] <= b[1] and b[0] <= a[1]


def _log2_width(e):
    """Smallest integer k with hi - lo <= 2^k (None for a point)."""
    w = e[1] - e[0]
    if w == 0: return None
    k = w.numerator.bit_length() - w.denominator.bit_length()
    return k + 1 if w > F(2) ** k else k


def components():
    """pi and circular caps, oracle against independent, at full precision."""
    po, pi = O.pi_bounds(), I.pi_enclosure()
    caps = [(O.cap_bounds(t, r2), I.cap(t, r2)) for t, r2 in CAP_GRID]
    return dict(pi_meets=_meets(po, pi), pi_log2_width=dict(oracle=_log2_width(po), independent=_log2_width(pi)),
                pi_identity_integer=str(I.gaussian_identity()),
                caps=len(caps), caps_meet=sum(_meets(a, b) for a, b in caps),
                cap_max_log2_width=dict(oracle=max(_log2_width(a) for a, _ in caps), independent=max(_log2_width(b) for _, b in caps)),
                external=external())


def external():
    """`fine` against the bounds of another author: one geometry, a third independent method."""
    f = I.fine((EXTERNAL['disk'],), EXTERNAL['domain']); b = EXTERNAL['bounds']
    return dict(source=EXTERNAL['source'], bounds=[str(v) for v in b], fine=B.report(f[0], f[1]),
                fine_inside_bounds=b[0] <= f[0] and f[1] <= b[1])


def row(path, stored, erratum_row, cache):
    need(erratum_row['path'] == path and erratum_row['interval'] == stored['oracle']['interval'], 'STUDY_ROW_MISMATCH')
    claim = stored['claim']; key = sha(canonical(claim)); lo, hi = (F(v) for v in stored['oracle']['interval'])
    if key not in cache: cache[key] = (I.reference(claim), O.area_bounds(claim), O.disks(claim))
    ref, ob, od = cache[key]; f, s = ref['fine'], ref['slices']
    need(od == ref['disks'], 'STUDY_DISK_MODEL_DIFFERS')
    need(f is not None or ob is None, 'STUDY_SUPPORT_DIFFERS')         # fine covers every geometry the oracle covers
    need(f is None or _meets(f, s), 'STUDY_FINE_SLICES_DISJOINT')
    out = dict(path=path, model=stored.get('model'), epsilon=claim['epsilon'], claim_sha256=key, interval=stored['oracle']['interval'],
               stored_verdict=stored['oracle']['area']['verdict'], erratum_verdict=erratum_row['verdict'],
               slices=B.report(s[0], s[1], SLICE_DIGITS), strips=ref['strips'],
               verdict_slices=I.verdict(s, lo, hi), verdict_fine=I.verdict(f, lo, hi))
    out.update(fine=None, fine_log2_width=None, fine_margin=None, oracle_vs_fine=None, erratum_vs_fine=None, stored_upper_below=None)
    if f is not None:
        out.update(fine=B.report(f[0], f[1]), fine_log2_width=_log2_width(f))
        if out['verdict_fine'] == 'CONTAINED': out['fine_margin'] = B.dec_down(min(f[0] - lo, hi - f[1]), MARGIN_DIGITS)
    if ob is not None:
        eb = tuple(F(v) for v in erratum_row['bounds']); su = F(stored['oracle']['area']['bounds'][1])
        out.update(oracle_vs_fine=_meets(ob, f), erratum_vs_fine=_meets(eb, f), stored_upper_below=su < f[0])
    return out


def build():
    raw = {n: (ROOT / n).read_bytes() for n in SOURCES}
    meas, err = (json.loads(raw[n]) for n in SOURCES)
    need(err['target']['sha256'] == sha(raw[SOURCES[0]]), 'STUDY_ERRATUM_TARGET')
    need(meas['code_sha256']['a17g2b_oracle.py'] == sha((ROOT / 'a17g2b_oracle.py').read_bytes()), 'STUDY_ORACLE_HASH')
    stored = list(B.stored_rows(meas)); need(len(stored) == len(err['rows']) >= 1, 'STUDY_ROW_COUNT')
    cache = {}; rows = [row(p, r, e, cache) for (p, r), e in zip(stored, err['rows'])]
    fine = [r for r in rows if r['fine'] is not None]; orc = [r for r in rows if r['oracle_vs_fine'] is not None]
    margin = min((r for r in rows if r['fine_margin'] is not None), key=lambda r: (F(r['fine_margin']), r['path']))

    def agree(k): return sum(r[k] == r['stored_verdict'] for r in rows)
    return dict(
        schema=SCHEMA, release='HOLD', status='ADDITIVE_ANALYSIS_NO_MEASUREMENT_REPEATED',
        scope='INDEPENDENT_IMPLEMENTATION_AGREEMENT_NOT_A_PROOF',
        sources={n: sha(raw[n]) for n in SOURCES}, code_sha256={n: sha((ROOT / n).read_bytes()) for n in CODE},
        parameters=dict(bits=I.BITS, guard=I.GUARD, halvings=I.HALVINGS, slice_bits=I.SLICE_BITS, max_strips=I.MAX_STRIPS, slice_digits=SLICE_DIGITS),
        components=components(), rows=rows,
        summary=dict(
            rows=len(rows), geometries=len(cache), oracle_supported=len(orc), fine_supported=len(fine), fine_not_supported=len(rows) - len(fine),
            oracle_vs_fine_meet=sum(r['oracle_vs_fine'] for r in orc), erratum_vs_fine_meet=sum(r['erratum_vs_fine'] for r in orc),
            stored_upper_below_fine=sum(r['stored_upper_below'] for r in orc),
            fine_max_log2_width=max(r['fine_log2_width'] for r in fine),
            verdict_fine_equals_stored=sum(r['verdict_fine'] == r['stored_verdict'] for r in orc),
            verdict_fine_decided=sum(r['verdict_fine'] in ('CONTAINED', 'VIOLATED') for r in rows),
            fine_min_margin=dict(path=margin['path'], margin=margin['fine_margin']),
            verdict_slices_equals_stored=agree('verdict_slices'),
            verdict_slices_decided=sum(r['verdict_slices'] in ('CONTAINED', 'VIOLATED') for r in rows),
            verdict_slices_violated=sum(r['verdict_slices'] == 'VIOLATED' for r in rows),
            verdict_fine_violated=sum(r['verdict_fine'] == 'VIOLATED' for r in rows),
            newly_decided=[dict(path=r['path'], verdict_fine=r['verdict_fine'], verdict_slices=r['verdict_slices'], fine=r['fine'], fine_margin=r['fine_margin'])
                           for r in rows if r['stored_verdict'] == 'NOT_SUPPORTED' and r['verdict_slices'] != 'UNDECIDED'],
            undecided_by_slices=[r['path'] for r in rows if r['verdict_slices'] == 'UNDECIDED'],
            undecided_by_fine=[r['path'] for r in rows if r['verdict_fine'] in ('UNDECIDED', 'NOT_SUPPORTED')]))


def main(argv):
    need(argv in ([], ['--check']), 'STUDY_ARGUMENTS')
    if argv == []:
        if (ROOT / OUT).exists(): raise FileExistsError(OUT)      # refuse before any work
    obj = build(); text = json.dumps(obj, indent=1, sort_keys=True) + '\n'
    if argv == ['--check']:
        ok = (ROOT / OUT).read_text() == text; print('A17g2f_INDEPENDENT', 'IDENTICAL' if ok else 'DIFFERENT'); return 0 if ok else 1
    with open(ROOT / OUT, 'x') as f: f.write(text)
    print(json.dumps(obj['summary'], indent=1, sort_keys=True)); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
