"""A17g2g study runner: real engine runs on direct sums whose disks OVERLAP, checked cell by cell.

Every run goes through the delivered path (a17g2b_study.run: A17d workspace, reserve, A17f
start/step/finalize, a17g_adaptive.strict_records). Nothing here changes a ledger rule or
authorizes anything. Three parts:

  exploration   models declared exploration-only; used to choose domains and profiles and to try
                the analysis end to end. Not evidence for any hypothesis.
  preregister   writes the design, the hypotheses with their decision rules and the digests of the
                analysis code. It is committed and pushed before the first held-out run.
  heldout       the registered models. Refuses to start unless the registration file is present
                and its design and code digests equal the code that is about to run.

Per run: the certified cells are audited against the complete classes of a17g2g_union; the engine
interval is compared with up to four rigorous enclosures of the exact area (closed form from two
unrelated sets of primitives where the geometry allows it, the a17g2e strip enclosure, the a17g2f
slices); on diagonal models every UNKNOWN cell is offered to the pair-witness candidate, and each
leaf it returns is checked by cg_verify.check_leaf and against the class of the cell.

Single runs on one host. Timing is recorded, never used for a decision.

Usage (inside engine/):  python a17g2g_study.py --part exploration --out <new file>
                         python a17g2g_study.py --part preregister --out <new file> --exploration <file>
                         python a17g2g_study.py --part heldout --out <new file> --registration <file>
"""
from fractions import Fraction as F
from pathlib import Path
import argparse, json, os, platform, random, time
import a17g2b_study as B
import a17g2e_overlap as E
import a17g2f_independent as I
import a17g2g_union as U
from cg_contract import Invalid, area, canonical, need, parse, sha

ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2g-measurements-v1'
REGISTRATION = 'cg-a17g2g-preregistration-v1'
SEED = 20261222
PROFILES = ((1, 33), (1, 129), (3, 129))
STRIP_TARGET = F(1, 1000); STRIP_LEAVES = 32768
MODULES = ('a17g2g_union.py', 'a17g2g_study.py')
REFERENCES = ('closed_oracle', 'closed_independent', 'strips', 'slices')

# A block is ('D', re, im): the 1x1 block (re + i im), or ('J', re, im, b): [[a, b], [0, a]], b real.
EXPLORATION = (
    dict(label='E1 diag(-15/16, 15/16)', blocks=(('D', '-15/16', '0'), ('D', '15/16', '0')), epsilon='1',
         domains=(('-2', '3', '-2', '2'), ('-3/8', '5/8', '-1/2', '1/2'), ('-1/3', '2/3', '-1/2', '1/2'), ('-1', '1', '-1', '1'))),
    dict(label='E2 J(0;1) + (1)', blocks=(('J', '0', '0', '1'), ('D', '1', '0')), epsilon='1/2',
         domains=(('-2', '5/2', '-2', '2'), ('1/4', '5/4', '-1/3', '2/3'))),
    dict(label='E3 J(0;1) + J(1;1)', blocks=(('J', '0', '0', '1'), ('J', '1', '0', '1')), epsilon='1/2',
         domains=(('-2', '3', '-2', '2'),)),
)
HELDOUT = (
    dict(label='H1 thin pair diag(0, 7/4)', blocks=(('D', '0', '0'), ('D', '7/4', '0')), epsilon='1',
         domains=(('-3/2', '3', '-3/2', '3/2'), ('1/3', '4/3', '-2/5', '3/5'))),
    dict(label='H2 thick pair diag(-1, 1/2)', blocks=(('D', '-1', '0'), ('D', '1/2', '0')), epsilon='1',
         domains=(('-5/2', '9/4', '-3/2', '3/2'), ('-2/3', '1/3', '0', '1'))),
    dict(label='H3 chain diag(-3/2, 0, 3/2)', blocks=(('D', '-3/2', '0'), ('D', '0', '0'), ('D', '3/2', '0')), epsilon='1',
         domains=(('-3', '7/2', '-3/2', '3/2'), ('1/3', '4/3', '-1/2', '1/2'))),
    dict(label='H4 triangle with hole diag(0, 3/2, 3/4+9/5i)', blocks=(('D', '0', '0'), ('D', '3/2', '0'), ('D', '3/4', '9/5')), epsilon='1',
         domains=(('-3/2', '3', '-3/2', '3'), ('1/4', '5/4', '1/4', '5/4'))),
    dict(label='H5 nested J(0;3) + (1/2)', blocks=(('J', '0', '0', '3'), ('D', '1/2', '0')), epsilon='1',
         domains=(('-5/2', '3', '-5/2', '5/2'), ('1', '2', '0', '1'))),
    dict(label='H6 unequal J(-1;5/4) + (1)', blocks=(('J', '-1', '0', '5/4'), ('D', '1', '0')), epsilon='1',
         domains=(('-3', '5/2', '-2', '2'), ('-1/3', '2/3', '0', '1'))),
    dict(label='H7 two Jordan J(-1;5/4) + J(1;5/4)', blocks=(('J', '-1', '0', '5/4'), ('J', '1', '0', '5/4')), epsilon='1',
         domains=(('-3', '7/2', '-2', '2'), ('-1/3', '2/3', '0', '1'))),
)
HYPOTHESES = (
    dict(id='H1', name='soundness',
         statement='No certified cell contradicts the reference: no INSIDE cell with positive area outside the union, no OUTSIDE cell with positive area inside it.',
         falsified_if='violations > 0 in any complete held-out run', inconclusive_if='no complete held-out run'),
    dict(id='H2', name='area',
         statement='The engine interval meets every rigorous enclosure of the exact area, and the enclosures meet each other.',
         falsified_if='any verdict VIOLATED, or two enclosures of one model and domain are disjoint', inconclusive_if='no complete held-out run'),
    dict(id='H3', name='block-local certificates',
         statement='The delivered generator certifies no cell INSIDE that lies in the union and in no single disk (predicted from cg_generate.schur and one exploration model).',
         falsified_if='certified INSIDE_JOINT cells > 0 in any complete held-out run', inconclusive_if='no complete held-out run'),
    dict(id='H4', name='certification slack exists',
         statement='At least one held-out run leaves a cell UNKNOWN that lies in the union and in no single disk.',
         falsified_if='UNKNOWN area of class INSIDE_JOINT is 0 in every complete held-out run', inconclusive_if='no complete held-out run'),
    dict(id='H6', name='diagonal classifier is exact for single disks',
         statement='On diagonal models no UNKNOWN cell lies in one disk and none is disjoint from the union (the DIAGONAL method uses the same exact tests as the reference).',
         falsified_if='UNKNOWN area of class INSIDE_ONE or OUTSIDE > 0 in any complete held-out run of a diagonal model', inconclusive_if='no complete held-out run of a diagonal model'),
    dict(id='H7', name='slack on sums with a Jordan block',
         statement='On models with a Jordan block at least one run leaves a cell UNKNOWN that lies in one disk or is disjoint from the union (VECTOR, AFFINE and BERNSTEIN22 are sufficient tests only).',
         falsified_if='UNKNOWN area of class INSIDE_ONE and OUTSIDE is 0 in every complete held-out run of a model with a Jordan block', inconclusive_if='no complete held-out run of such a model'),
    dict(id='H5', name='pair witness is sound',
         statement='Every leaf the pair-witness candidate returns passes cg_verify.check_leaf and belongs to a cell of class INSIDE_ONE or INSIDE_JOINT.',
         falsified_if='witness_rejected > 0 or witness_conflicts > 0', inconclusive_if='the candidate returns no leaf in any held-out run'),
)
DESCRIPTIVE = ('share of the UNKNOWN INSIDE_JOINT area that the pair witness recovers on diagonal models',
               'UNKNOWN area by class on models with a Jordan block (cells the reference decides and the engine leaves open)',
               'metered arithmetic per run')


def matrix(blocks):
    n = sum(1 if b[0] == 'D' else 2 for b in blocks); m = [[['0', '0'] for _ in range(n)] for _ in range(n)]; i = 0
    for b in blocks:
        need(b[0] in ('D', 'J') and len(b) == (3 if b[0] == 'D' else 4), 'STUDY_BLOCK')
        m[i][i] = [b[1], b[2]]
        if b[0] == 'J': m[i + 1][i + 1] = [b[1], b[2]]; m[i][i + 1] = [b[3], '0']; i += 1
        i += 1
    return m


def claim(model, domain):
    return dict(schema='cg-a3-claim-v1', matrix=matrix(model['blocks']), epsilon=model['epsilon'], domain=list(domain),
                depth=6, budget=64, target_unknown='1/3')


def design(models):
    return dict(seed=SEED, profiles=[list(p) for p in PROFILES], strip_target=str(STRIP_TARGET), strip_leaves=STRIP_LEAVES,
                cover_limit=U.COVER_LIMIT,
                models=[dict(label=m['label'], blocks=[list(b) for b in m['blocks']], epsilon=m['epsilon'], domains=[list(d) for d in m['domains']]) for m in models])


def code(): return {m: sha((ROOT / m).read_bytes()) for m in MODULES}


def pair(v): return None if v is None else [str(v[0]), str(v[1])]


def reference(c):
    """Rigorous enclosures of |pseudospectrum n domain| for one claim, and whether they all meet."""
    q = parse(c); ds = U.disks(c); need(ds is not None, 'STUDY_MODEL')
    out = {'closed_' + k: pair(U.lens_union(ds, q.domain, k)) for k in U.KITS}
    s = E.enclose(list(ds), q.domain, target_width=STRIP_TARGET, max_leaves=STRIP_LEAVES)
    out['strips'] = [str(s['lower']), str(s['upper'])]; out['strips_status'] = s['status']
    out['slices'] = pair(I.slices(ds, q.domain)[:2])
    have = [tuple(map(F, out[k])) for k in REFERENCES if out[k] is not None]
    out['consistent'] = all(a[0] <= b[1] and b[0] <= a[1] for a in have for b in have)
    out['overlapping'] = not U.O.disjoint_union(ds); out['disks'] = [[str(v) for v in d] for d in ds]
    return out


def witnesses(c, cells, classes):
    """The pair-witness candidate on every UNKNOWN cell of a diagonal claim."""
    q = parse(c)
    if any(q.a[i][j] != U.ZERO for i in range(q.n) for j in range(q.n) if i != j): return None
    out = dict(offered=0, returned=0, rejected=0, conflicts=[], joint_cells=0, joint_area=F(0), recovered_cells=0, recovered_area=F(0), leaves=[])
    for i, (x, k) in enumerate(zip(cells, classes)):
        if x['tag'] != 'UNKNOWN': continue
        box = tuple(F(v) for v in x['box']); out['offered'] += 1
        if k == 'INSIDE_JOINT': out['joint_cells'] += 1; out['joint_area'] += area(box)
        try: w = U.pair_witness(c, box)
        except Invalid as e:
            if str(e) != 'UNION_WITNESS_REJECTED': raise
            out['rejected'] += 1; continue
        if w is None: continue
        out['returned'] += 1; out['leaves'].append(dict(index=i, **w))
        if k not in ('INSIDE_ONE', 'INSIDE_JOINT'): out['conflicts'].append(dict(index=i, box=x['box'], oracle=k))
        elif k == 'INSIDE_JOINT': out['recovered_cells'] += 1; out['recovered_area'] += area(box)
    out['joint_area'] = str(out['joint_area']); out['recovered_area'] = str(out['recovered_area'])
    return out


def examine(row, ref):
    """Audit, area verdicts and witness trial for one complete run."""
    c = row['claim']; a = U.audit(c, row['cells']); lo, hi = map(F, row['interval'])
    row['audit'] = a; row['interval_recomputed_equal'] = a['interval'] == row['interval']
    row['verdicts'] = {k: I.verdict(None if ref[k] is None else tuple(map(F, ref[k])), lo, hi) for k in REFERENCES}
    row['witness'] = witnesses(c, row['cells'], a['classes'])
    return row


def series(models, log=print):
    jobs = [(m, d, p) for m in models for d in m['domains'] for p in PROFILES]
    random.Random(SEED).shuffle(jobs); rows = []; refs = {}
    for n, (m, d, (k, w)) in enumerate(jobs):
        c = claim(m, d); key = m['label'] + '|' + ','.join(d)
        if key not in refs: refs[key] = reference(c)
        row = B.run(m['label'], c, m['epsilon'], k, w); row.update(order=n, domain=list(d), reference=key)
        if row['status'] == 'COMPLETE':
            row['measurement'] = B.compact(row['measurement'])
            try: examine(row, refs[key])                    # the engine result is kept even if the analysis fails
            except Exception as e:
                for f in ('audit', 'verdicts', 'witness', 'interval_recomputed_equal'): row.pop(f, None)
                row['analysis_error'] = f'{type(e).__name__}:{str(e)[:80]}'
        rows.append(row)
        log(f"{m['label']} {','.join(d)} {k}x{w} {row['status']} {row.get('interval')} {row.get('analysis_error', '')}"
            + ('' if 'audit' not in row else f"viol={len(row['audit']['violations'])} joint_certified={row['audit']['certified']['INSIDE_JOINT']['cells']} "
               f"joint_unknown={row['audit']['unknown_by_class']['INSIDE_JOINT']} {sorted(set(row['verdicts'].values()))}"))
    return rows, refs


def summary(rows, refs):
    done = [r for r in rows if r['status'] == 'COMPLETE' and 'analysis_error' not in r]
    unknown = {k: F(0) for k in U.CLASSES}; certified = {k: dict(cells=0, area=F(0)) for k in ('INSIDE_ONE', 'INSIDE_JOINT')}
    verdicts = {k: {} for k in REFERENCES}; width = ideal = F(0)
    w = dict(offered=0, returned=0, rejected=0, conflicts=0, joint_cells=0, joint_area=F(0), recovered_cells=0, recovered_area=F(0))
    family = {f: dict(complete=0, unknown={k: F(0) for k in U.CLASSES}) for f in ('diagonal', 'jordan')}
    for r in done:
        a = r['audit']; width += F(a['width']); ideal += F(a['ideal_width'])
        f = family['jordan' if r['witness'] is None else 'diagonal']; f['complete'] += 1
        for k, v in a['unknown_by_class'].items(): unknown[k] += F(v); f['unknown'][k] += F(v)
        for k, v in a['certified'].items(): certified[k]['cells'] += v['cells']; certified[k]['area'] += F(v['area'])
        for k, v in r['verdicts'].items(): verdicts[k][v] = verdicts[k].get(v, 0) + 1
        if r['witness'] is not None:
            for k in w: w[k] += len(r['witness'][k]) if k == 'conflicts' else F(r['witness'][k]) if k.endswith('area') else r['witness'][k]
    return dict(runs=len(rows), complete=len(done),
                analysis_errors=[dict(model=r['model'], domain=r['domain'], profile=f"{r['epochs']}x{r['work']}", error=r['analysis_error']) for r in rows if 'analysis_error' in r],
                not_complete=[dict(model=r['model'], domain=r['domain'], profile=f"{r['epochs']}x{r['work']}", status=r['status']) for r in rows if r['status'] != 'COMPLETE'],
                violations=sum(len(r['audit']['violations']) for r in done),
                boundary_contacts=sum(len(r['audit']['boundary_contacts']) for r in done),
                undecided=sum(len(r['audit']['undecided']) for r in done),
                ideal_incomplete_runs=sum(not r['audit']['ideal_complete'] for r in done),
                intervals_recomputed_equal=all(r['interval_recomputed_equal'] for r in done),
                certified={k: dict(cells=v['cells'], area=str(v['area'])) for k, v in certified.items()},
                unknown_area_by_class={k: str(v) for k, v in unknown.items()},
                by_family={f: dict(complete=v['complete'], unknown_area_by_class={k: str(x) for k, x in v['unknown'].items()}) for f, v in family.items()},
                runs_with_joint_unknown=sum(F(r['audit']['unknown_by_class']['INSIDE_JOINT']) > 0 for r in done),
                engine_width_total=str(width), ideal_width_total=str(ideal),
                verdicts=verdicts, references=len(refs), references_consistent=all(v['consistent'] for v in refs.values()),
                references_overlapping=sum(v['overlapping'] for v in refs.values()),
                closed_form_available=sum(v['closed_independent'] is not None for v in refs.values()),
                witness={k: str(v) if type(v) is F else v for k, v in w.items()})


def evaluate(s):
    """The registered decision rules, applied to a summary."""
    if s['complete'] == 0: return {h['id']: 'INCONCLUSIVE' for h in HYPOTHESES}
    bad = any(v.get('VIOLATED', 0) for v in s['verdicts'].values()) or not s['references_consistent']
    w = s['witness']; d, j = s['by_family']['diagonal'], s['by_family']['jordan']
    open_ = lambda f: F(f['unknown_area_by_class']['INSIDE_ONE']) + F(f['unknown_area_by_class']['OUTSIDE'])
    return dict(H6='INCONCLUSIVE' if d['complete'] == 0 else 'FALSIFIED' if open_(d) > 0 else 'NOT_FALSIFIED',
                H7='INCONCLUSIVE' if j['complete'] == 0 else 'FALSIFIED' if open_(j) == 0 else 'NOT_FALSIFIED',
                H1='FALSIFIED' if s['violations'] else 'NOT_FALSIFIED',
                H2='FALSIFIED' if bad else 'NOT_FALSIFIED',
                H3='FALSIFIED' if s['certified']['INSIDE_JOINT']['cells'] else 'NOT_FALSIFIED',
                H4='FALSIFIED' if s['runs_with_joint_unknown'] == 0 else 'NOT_FALSIFIED',
                H5='FALSIFIED' if w['rejected'] or w['conflicts'] else 'INCONCLUSIVE' if w['returned'] == 0 else 'NOT_FALSIFIED')


def registration(exploration):
    x = json.loads(Path(exploration).read_text()); need(x.get('schema') == SCHEMA and x.get('part') == 'exploration', 'STUDY_EXPLORATION')
    d = design(HELDOUT)
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS',
                written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                design=d, design_sha256=sha(canonical(d)), code_sha256=code(),
                exploration=dict(file=Path(exploration).name, sha256=sha(Path(exploration).read_bytes()),
                                 models=[m['label'] for m in EXPLORATION]),
                hypotheses=list(HYPOTHESES), descriptive=list(DESCRIPTIVE),
                rules=['Held-out models were not run through the engine before this file was pushed.',
                       'A complete run is a run with status COMPLETE whose analysis finished; a run whose analysis raised is listed under analysis_errors and counts for no hypothesis.',
                       'The reference of the held-out models (disks, enclosures) was computed while the design was written; it uses no engine output.',
                       'Every held-out run is reported, complete or not; none is repeated.',
                       'A deviation from this file is recorded as an erratum in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = design(HELDOUT)
    need(r.get('schema') == REGISTRATION and r.get('design_sha256') == sha(canonical(d)) and r.get('design') == json.loads(canonical(d)), 'STUDY_REGISTRATION_DESIGN')
    need(r.get('code_sha256') == code(), 'STUDY_REGISTRATION_CODE')
    return dict(file=Path(path).name, sha256=sha(Path(path).read_bytes()))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--part', required=True, choices=('exploration', 'preregister', 'heldout')); p.add_argument('--out', required=True, type=Path)
    p.add_argument('--exploration', type=Path); p.add_argument('--registration', type=Path)
    a = p.parse_args(); log = lambda s: print(s, flush=True)
    if a.part == 'preregister':
        need(a.exploration is not None, 'STUDY_EXPLORATION'); out = registration(a.exploration)
    else:
        reg = None
        if a.part == 'heldout': need(a.registration is not None, 'STUDY_REGISTRATION'); reg = registered(a.registration)
        models = HELDOUT if a.part == 'heldout' else EXPLORATION
    fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)      # a new run is a new file
    if a.part != 'preregister':
        started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()); rows, refs = series(models, log); s = summary(rows, refs)
        out = dict(schema=SCHEMA, part=a.part, release='HOLD',
                   status='SINGLE_RUNS_ONE_HOST' + ('_REGISTERED' if reg else '_EXPLORATION_NOT_EVIDENCE'),
                   started_utc=started, finished_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                   host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()),
                   code_sha256=code(), design=design(models), registration=reg, summary=s,
                   hypotheses=evaluate(s) if reg else None, references=refs, rows=rows)
    with os.fdopen(fd, 'w') as f: f.write(json.dumps(out, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__':
    main()
