"""A17g4 study: the delivered job profile against the planned one, through the commands a user runs.

For every planned claim three plans of a17c_sweep, each in its own processes with the delivered limits of a job:
  delivered       1 epoch  of 33 probes, delivered profile
  planned         1 epoch  of 33 probes, planned profile: the same reservation
  delivered_long  3 epochs of 33 probes, delivered profile: the most epochs a plan can have

Five rounds, each with eight new families; rules, modes and frames stayed.
  Round 1 (commit 0f78963, files *_1, A17g4_PREREGISTRATION.json) falsified H1 and H2. The profile got the search a17g4_search, and
  `diagnose` runs the audits as well.
  Round 2 (commit db1a2ca, files *_2) falsified nothing. An independent review then found jobs that the search of round 2 lost and the
  delivered one did not: matrices with entries of very different size. No study had such a claim, because all of them scale their matrices
  (a17g2d_families.normalise). The profile got a17g4_shadow and a search that also counts the calls of the plan and of the verifiers.
  Round 3 (commit 32562a2, files *_3) is that search. Four of its families are scaled as before, four (UNSCALED) are used as written. It falsified
  nothing. Random claims over all allowed inputs then showed jobs that this search lost and the delivered one did not (numbers beyond the range of
  floating point), wider intervals (a small domain beside a large entry), and searches with 3.99 of their 4 s of CPU time. The shadow was written
  anew, and the search minds the CPU time.
  Round 4 (commit a13afd3, files *_4) is that search. Four of its families are scaled as before. Of the others one lies far from 0, two have the size
  10^30 and 10^-30, one is steeply graded. a17g4_range.py adds 400 random claims over all allowed inputs, with a registration of its own. H2 was falsified:
  a delivered plan of three epochs was lost and completed when `diagnose` repeated it. The reason was the CPU time, which the diagnosis could not name; now it reads
  the CPU time of the repeated job. The rows of the steep family also showed a search that spent its seconds on descents that find nothing, and stopped after a third
  of its probes; now they are bounded.
  Round 5 is that search, with 400 other random claims. It is the last one: whatever it shows is what the stage reports.

  --part explore       claims of earlier studies through the same commands. Not evidence.
  --part scaled        four badly scaled families like the ones of the review, through the same commands. Not evidence.
  --part revisit       the planned profile again on every claim known before round 5, compared with the stored rows. Not evidence.
  --part preregister   design, hypotheses, decision rules, power and code digests. Pushed before the first held-out run.
  --part heldout       refuses to start unless design and code equal the registration.
  --part evaluate      reads rows, verifies every certificate again with both verifiers and applies the decision rules.

Rows, shards and files as in a17g2h_study (CG-M70, CG-M73): one synced line per claim, a failed run is a row with its
reason and is not repeated, widths and tags come from certificates verified during the evaluation.
A run without a result never helps the planned profile. There it counts as the whole domain. In the delivered profile it leaves
the claim out of both sums if the reason is a limit of the job, found by running the same job once more by itself (`diagnose`): it meets the limit
again, or it completes and one of its workers used so much CPU time that it can have been over the limit the first time (SPREAD).
In truth such a run leaves the whole domain open. Without such a reason it counts as width 0 and as a rejection.
"""
from math import comb, exp, log
from multiprocessing.pool import ThreadPool
from pathlib import Path
import argparse, gzip, json, os, platform, random, sqlite3, subprocess, sys, tempfile, time
import a14_checker as I
import a15_job as J
import a17c_sweep as S
import a17g2h_study as T
import a17g2j_study as O
import a17g4_profile as Q
import a17g4_shadow as W
import a9_partition as V
from cg_contract import F, Invalid, area, canonical, load, need, parse, sha

ROOT = Path(__file__).resolve().parent
HEADER = 'cg-a17g4-header-v1'; ROW = 'cg-a17g4-row-v1'; REGISTRATION = 'cg-a17g4-preregistration-v1'; EVALUATION = 'cg-a17g4-evaluation-v1'
MODULES = ('a17g4_profile.py', Q.RECORD, 'a17g4_study.py')
MODES = dict(delivered=dict(planned=False, epochs=1, work=33), planned=dict(planned=True, epochs=1, work=33), delivered_long=dict(planned=False, epochs=3, work=33))
ROLES = ('generate', 'verify', 'independent')
FRAMES = {k: {x: y for x, y in v.items() if x != 'work'} for k, v in O.FRAMES.items()}
EXPLORATION = dict(families=('perturbed_jordan', 'frank', 'lesp', 'dense'), sizes=(2, 3, 5, 8))
ROUND1 = dict(families=('redheffer', 'cubic_osc', 'birthdeath', 'tournament', 'vandermonde', 'rankone', 'delay_loop', 'dense7'), sizes=(2, 3, 5, 8))
ROUND2 = dict(families=('lotkin', 'colleague', 'riffle', 'edge_damped', 'ginzburg', 'smoke_q', 'triangular', 'dense8'), sizes=(2, 3, 5, 8))
SCALED = dict(families=('stiff', 'superdiag', 'graded', 'mixed'), sizes=(2, 3, 5, 8))
ROUND3 = dict(families=('riemann', 'gear', 'toeppen', 'kahan_q', 'rates', 'decades', 'slow_fast', 'spawners'), sizes=(2, 3, 5, 8))
ROUND4 = dict(families=('hatano', 'batch', 'helmholtz', 'feedforward', 'far', 'giant', 'dwarf', 'steep'), sizes=(2, 3, 5, 8))
HELDOUT = dict(families=('webgraph', 'food_chain', 'gain_loss', 'memory', 'remote', 'columns', 'two_scales', 'terraces'), sizes=(2, 3, 5, 8))
UNSCALED = (*SCALED['families'], *ROUND3['families'][4:], *ROUND4['families'][4:], *HELDOUT['families'][4:])      # as written, frames around 0 instead of the mean of the diagonal
SIZE = dict(giant=F(10) ** 30, dwarf=F(1, 10 ** 30), remote=F(1, 10 ** 12)); PLACE = dict(far=(F(123456789), F(-987654321)), remote=(F(-10) ** 9, F(271828182)))      # the whole claim times SIZE, moved to PLACE
STORED = ('A17g4_EXPLORATION.jsonl.gz', 'A17g4_HELDOUT_1.jsonl.gz', 'A17g4_HELDOUT_2.jsonl.gz', 'A17g4_SCALED.jsonl.gz', 'A17g4_HELDOUT_3.jsonl.gz', 'A17g4_HELDOUT_4.jsonl.gz', 'A17g4_RANGE.jsonl.gz')      # rows of this study known before round 5
KNOWN = tuple(f'A17g2j_HELDOUT_{i}.jsonl.gz' for i in (1, 2, 3))
BEFORE = (*STORED, 'A17g4_PREREGISTRATION.json', *(f'A17g4_PREREGISTRATION_{i}.json' for i in (2, 3, 4)), *(f'A17g4_EVALUATION_{i}.json' for i in (1, 2, 3, 4)), 'A17g4_REVISIT.json', *(f'A17g4_REVISIT_{i}.json' for i in (2, 3, 4)),
          'A17g4_RANGE_PREREGISTRATION.json', 'A17g4_RANGE_EVALUATION.json')      # all that was known when round 5 was registered
SPREAD = F(17, 10)      # the same claim has taken up to 1.7 times as long at another time on the host of the study
SAME = F(9, 10); FAMILIES = 7; SMALL = dict(H4=.30, H5=.10); DRAWS = 20000

HYPOTHESES = (
    dict(id='H1', name='completion', kind='universal', statement='Every plan of the planned profile ends COMPLETE within the delivered limits of a job.', falsified_if='one plan that does not'),
    dict(id='H2', name='soundness', kind='universal', statement='No verifier rejects a certificate, no run ends for another reason than a limit of the job, every stored answer has the cells of its certificate, and no cell certified INSIDE in one plan of a claim shares area with a cell certified OUTSIDE in another.', falsified_if='one rejection, one other reason, one different answer or one such pair'),
    dict(id='H3', name='never wider', kind='universal', statement='On no claim is the interval of the planned profile wider than that of the delivered profile with the same reservation, where that completes. Not a theorem.', falsified_if='one claim with a wider interval'),
    dict(id='H4', name='effect at the same reservation', kind='families', statement='In each of the eight families the summed interval width of the planned profile is at most 9/10 of that of the delivered profile with the same reservation.', falsified_if='one family above 9/10'),
    dict(id='H5', name='one epoch instead of three', kind='families', statement='In at least seven of the eight families the summed interval width of one planned epoch is below that of three delivered epochs, which reserve three times the probes.', falsified_if='two families or more in which it is not'),
)
DESCRIPTIVE = ('widths, probes, metered calls and CPU time per mode, frame, family and size', 'plans that do not complete, with their reasons', 'reservation per plan')


# ---- models ---------------------------------------------------------------------------------

def raw(family, n):
    """Exact entries (re, im) of a held-out family; i, j from 0."""
    def fill(f): return [[tuple(map(F, f(i, j))) for j in range(n)] for i in range(n)]
    if family == 'redheffer': return fill(lambda i, j: (1 if j == 0 else F(1, i + 1) if (j + 1) % (i + 1) == 0 else 0, 0))           # rows scaled: the plain one of size 2 is known
    if family == 'cubic_osc':                                                        # -d2/dx2 + i x^3 on n inner points of (-2, 2), central differences
        h = F(4, n + 1); x = [-2 + (i + 1) * h for i in range(n)]
        return fill(lambda i, j: (2 / h ** 2, x[i] ** 3) if i == j else (-1 / h ** 2 if abs(i - j) == 1 else 0, 0))
    if family == 'birthdeath': return fill(lambda i, j: (F(n - i, n + 1) if j == i + 1 else F(i, n + 1) if j == i - 1 else -F(n if i < n - 1 else i, n + 1) if i == j else 0, 0))      # generator of a chain
    if family == 'tournament': return fill(lambda i, j: (0 if i == j else 1 if (j - i) % n <= (n - 1) // 2 else F(-1, 2), 0))
    if family == 'vandermonde': return fill(lambda i, j: (F(2 * i - n + 1, n) ** j, 0))
    if family == 'rankone': return fill(lambda i, j: (F((-1) ** j, j + 1), F(i, 2) if i == j else 0))                                       # diagonal plus a matrix of rank one
    if family == 'delay_loop': return fill(lambda i, j: (-1 if i == j else 1 if i == j + 1 else F(-3, 2) if i == 0 and j == n - 1 else 0, 0) if n > 2 or i <= j else (1, 0))                # transport with delayed feedback
    if family == 'lotkin': return fill(lambda i, j: (1 if i == 0 else F(1, i + j + 1), 0))
    if family == 'colleague': return fill(lambda i, j: ((1 if i == 0 else F(1, 2)) * (abs(i - j) == 1) - (F(1, j + 1) if i == n - 1 else 0), F(j, 2 * n) if i == n - 1 else 0))        # polynomial in the Chebyshev basis
    if family == 'riffle': return fill(lambda i, j: (F(comb(n + 1, 2 * i - j + 1) if 0 <= 2 * i - j + 1 else 0, 2 ** n), 0))                 # descents in a riffle shuffle
    if family == 'edge_damped': return fill(lambda i, j: (-1 if i == j == n - 1 else 0, (1 if j == i + 1 else 2 if j == i - 1 else 0)))           # chain that loses energy at one end
    if family == 'ginzburg':                                                         # -2 u' + (1 - i/2) u'' + (1 - x^2/8) u, central differences on (-3, 3)
        h = F(6, n + 1); x = [-3 + (i + 1) * h for i in range(n)]; g = (1 / h ** 2, F(-1, 2) / h ** 2)
        return fill(lambda i, j: (1 - x[i] ** 2 / 8 - 2 * g[0], -2 * g[1]) if i == j else (g[0] + (i - j) / h, g[1]) if abs(i - j) == 1 else (0, 0))
    if family == 'smoke_q':                                                          # points (3+4i)^k/5^k of the circle, ones above the diagonal and in the corner
        w = [(F(1), F(0))]
        for _ in range(n): a, b = w[-1]; w.append(((3 * a - 4 * b) / 5, (4 * a + 3 * b) / 5))
        return fill(lambda i, j: w[i + 1] if i == j else (1 if j == i + 1 or (i, j) == (n - 1, 0) else 0, 0))
    if family == 'riemann': return fill(lambda i, j: (i + 1 if (j + 2) % (i + 2) == 0 else -1, 0))
    if family == 'gear': return fill(lambda i, j: ((abs(i - j) == 1) + ((i, j) == (0, n - 1)) - ((i, j) == (n - 1, 0)), 0))
    if family == 'toeppen': return fill(lambda i, j: ({-2: 1, -1: -10, 1: 10, 2: 1}.get(j - i, 0), 0))
    if family == 'kahan_q': return fill(lambda i, j: (F(3, 5) ** i * (1 if i == j else F(-4, 5) if j > i else 0), 0))              # sine 3/5, cosine 4/5
    if family == 'rates':                                                            # chain of reactions with rates 10^i there and 10^i / 2 back: columns sum to 0
        a = [[F(0)] * n for _ in range(n)]
        for i in range(n - 1): r = F(10) ** i; a[i + 1][i] += r; a[i][i] -= r; a[i][i + 1] += r / 2; a[i + 1][i + 1] -= r / 2
        return fill(lambda i, j: (a[i][j], 0))
    if family == 'decades': return fill(lambda i, j: ((-1) ** i * (10 ** i - 1), 0) if i == j else (1, 0) if j > i else (0, F(1, 2)))     # a diagonal over n decades, moderate coupling
    if family == 'slow_fast':                                                        # (n+1)/2 slow variables, each fast one follows a slow one within 10^-3 to 10^-5
        s = (n + 1) // 2; fast = lambda j: 10 ** (3 + (j - s) % 3)
        return fill(lambda i, j: (F(-1, 2) if i == j else 1 if j == i + 1 or j == s + i % (n - s) else 0, 0) if i < s else (-fast(i) if i == j else F(fast(i), 2) if j == i - s else 0, 0))
    if family == 'spawners': return fill(lambda i, j: (F(10 ** j, 2) if i == 0 else F(1, 10) if i == j + 1 else 0, 0))                    # many eggs, few survivors
    if family == 'stiff': return fill(lambda i, j: (-10 ** 5 if i == n - 1 else F(-i, 2), 0) if i == j else (1 if j == i + 1 or (i, j) == (n - 1, 0) else F(1, 4) if j == i - 1 else 0, 0))
    if family == 'superdiag': return fill(lambda i, j: (i if i == j else 10 ** 4 if j == i + 1 else 0, 0))
    if family == 'batch':                                                            # queue: k arrive at once with rate 2^-k, one leaves with rate 1; columns sum to 0
        a = [[F(1) if i == j - 1 else F(1, 2 ** (i - j)) if i > j else F(0) for j in range(n)] for i in range(n)]
        return fill(lambda i, j: (a[i][j] if i != j else -sum(a[k][j] for k in range(n)), 0))
    if family == 'helmholtz': return fill(lambda i, j: ((F(3, 2), 0) if i < n - 1 else (F(3, 4), F(-1, 2))) if i == j else (-1 if abs(i - j) == 1 else 0, 0))      # waves on a chain that leave at one end
    if family == 'webgraph':                                                         # surfer on pages i -> 2i, 2i + 1 (mod n) who jumps anywhere with probability 3/20
        return fill(lambda i, j: (F(17, 40) * (((2 * j) % n == i) + ((2 * j + 1) % n == i)) + F(3, 20 * n), 0))
    if family == 'food_chain': return fill(lambda i, j: (F(-1 - i, n) if i == j else F(-(i + 2), 2) if j == i + 1 else F(1, i + 1) if j == i - 1 else 0, 0))      # each species eats the one before
    if family == 'gain_loss': return fill(lambda i, j: (0, F((-1) ** i, 2)) if i == j else (1 if abs(i - j) == 1 else 0, 0))                  # chain with gain and loss in turn
    if family == 'memory': return fill(lambda i, j: (F(1, (i - j + 1) ** 2) if i >= j else -1 if j == i + 1 else 0, 0))
    need(family in ('triangular', 'dense7', 'dense8', 'graded', 'mixed', *ROUND4['families'], *HELDOUT['families'][4:]), 'STUDY_FAMILY')
    g = T.lcg(dict(triangular=20270101, dense7=20261231, dense8=20270202, graded=20270303, mixed=20270404, hatano=20270505, feedforward=20270606, far=20270707, giant=20270808, dwarf=20270909, steep=20271010, remote=20280303, columns=20280404, two_scales=20280505, terraces=20280606)[family] + n)
    if family == 'hatano': return fill(lambda i, j: (F(next(g) % 9 - 4, 4) if i == j else 2 if (j - i) % n == 1 else F(1, 2) if (i - j) % n == 1 else 0, 0))      # particle on a ring in a wind, random places
    if family == 'feedforward': return fill(lambda i, j: (F(next(g) % 9 - 4, 2) if j > i else F(1, 8) if (i, j) == (n - 1, 0) else 0, 0))
    if family == 'far': return fill(lambda i, j: (0, 0) if i > j + 1 else (F(next(g) % 9 - 4, 3), F(next(g) % 5 - 2, 3)))
    if family == 'giant': return fill(lambda i, j: (F(next(g) % 9 - 4, 2) if next(g) % 2 or i == j else 0, 0))
    if family == 'dwarf': return fill(lambda i, j: (F(next(g) % 7 - 3, 2) if j >= i else F(next(g) % 3 - 1, 4), 0))
    if family == 'steep': return fill(lambda i, j: (F(1000) ** i * (F(next(g) % 5 - 6, 2) if i == j else F(next(g) % 5 - 2, 4)), 0))      # each row 1000 times the one before
    if family == 'remote': return fill(lambda i, j: (F(next(g) % 9 - 4, 3), F(next(g) % 3 - 1, 2)))
    if family == 'columns': return fill(lambda i, j: (F(100) ** j * (F(next(g) % 5 - 6, 4) if i == j else F(next(g) % 5 - 2, 4)), 0))       # each column 100 times the one before
    if family == 'two_scales':                                                       # one part of size 1, one of size 10^8, little between them
        s = (n + 1) // 2; return fill(lambda i, j: (F(next(g) % 9 - 4, 2) * (1 if max(i, j) < s else F(10) ** 8 if min(i, j) >= s else F(1, 10 ** 4)), 0))
    if family == 'terraces': return fill(lambda i, j: (F(10) ** (4 * (2 * i % 3)) * F(next(g) % 5 - 2, 2 if i == j else 4), 0))      # rows of size 1, 10^8, 10^4 in turn
    if family == 'graded': e = [next(g) % 7 for _ in range(n)]; return fill(lambda i, j: (F(next(g) % 13 - 6, 2) * F(10) ** (e[i] - e[j]), 0))
    if family == 'mixed': k = next(g) % (n * n); return fill(lambda i, j: (F(10) ** 5 if i * n + j == k and i != j else F(next(g) % 9 - 4, 2), 0))
    if family == 'triangular': return fill(lambda i, j: (0, 0) if i > j else tuple(F(next(g) % 13 - 6, 6 if i == j else 2) for _ in 'xy'))
    return [[(F(next(g) % 13 - 6, 3), F(next(g) % 13 - 6, 3)) for _ in range(n)] for _ in range(n)]


def adapted(family, n):
    a = raw(family, n)
    if family not in UNSCALED: return T.D.normalise(a)
    k, c = SIZE.get(family, 1), PLACE.get(family, (0, 0)); return [[tuple(k * a[i][j][m] + (c[m] if i == j else 0) for m in (0, 1)) for j in range(n)] for i in range(n)]


def matrix(family, n): return O.matrix(family, n) if family in EXPLORATION['families'] else [[[str(x), str(y)] for x, y in r] for r in adapted(family, n)]


def claim(family, n, frame):
    f = FRAMES[frame]; a = matrix(family, n); z = SIZE.get(family, F(1)); r = z * F(f['radius'])
    c = [(PLACE.get(family, (0, 0))[k] if family in UNSCALED else F(round(4 * sum(F(a[i][i][k]) for i in range(n)) / n), 4)) + z * F(f['offset'][k]) for k in (0, 1)]
    return dict(schema='cg-a3-claim-v1', matrix=a, epsilon=str(z * F(f['epsilon'])), domain=[str(v) for v in (c[0] - r, c[0] + r, c[1] - r, c[1] + r)], depth=6, budget=f['budget'], target_unknown='1/3')


def plan(part):
    """Planned claims in a fixed order that spreads the sizes over the shards."""
    p = dict(explore=EXPLORATION, round1=ROUND1, round2=ROUND2, round3=ROUND3, round4=ROUND4, scaled=SCALED, heldout=HELDOUT)[part]
    return [dict(family=f, n=n, frame=k, claim=claim(f, n, k)) for n in p['sizes'] for k in FRAMES for f in p['families']]


def boundary(x):
    """Does the boundary of the pseudospectrum pass through the domain? Signs at 9 x 9 points, exact where floating point cannot tell."""
    s = W.Shadow(parse(x['claim'])); return len({s.clear(16 * i, 16 * j) for i in range(9) for j in range(9)}) == 2


label = T.label; plain = T.plain
def design(part): return dict(frames=FRAMES, modes=MODES, limits=load((ROOT / 'a16d_examples/compute.json').read_bytes())['args'], plan=[dict(label=label(x), claim_sha256=sha(canonical(x['claim']))) for x in plan(part)])
def code(): return dict({m: sha((ROOT / m).read_bytes()) for m in MODULES}, delivered_job=sha(canonical(J.runtime_identity()['code_sha256'])))


# ---- running --------------------------------------------------------------------------------

def stored(folder):
    """(job, reasons) of one case, read from its database. Nothing here is trusted later: the certificates are verified again."""
    with tempfile.NamedTemporaryFile() as f:
        db = sqlite3.connect(f'file:{folder / "authority.sqlite"}?mode=ro', uri=True); meta, image = db.execute('SELECT meta, image FROM authority').fetchone(); db.close(); f.write(image); f.flush()
        db = sqlite3.connect(f'file:{f.name}?mode=ro', uri=True); snapshot = db.execute('SELECT snapshot FROM state').fetchone()[0]; db.close()
    return json.loads(snapshot) if snapshot else None, [e['result'] for e in json.loads(meta)['events'] if e['status'] != 'COMMITTED']


def tags(cells): return sha(canonical(sorted(cells)))


DIAGNOSE = '''import json, sys
import a15c_store as S
db, claim, epochs, args = sys.argv[1:]; args = json.loads(args); key = b'k' * 32; head = S.init(db, key, claim, dict(probes=999, cpu_s=999, wall_s=999, arithmetic_calls=99999999))['head']
for i in range(int(epochs)):
    v = S.perform(db, key, S.reserve(db, key, head, args['compute'], args['audit'])['head']); head = v['head']
    if v['status'] != 'COMMITTED':
        with S.tx(db) as t: print(f"EPOCH_{i + 1}:{S.fetch(t, key, head)[0]['events'][-1]['evidence']}"[:300])
        sys.exit()
with S.tx(db) as t: jobs = json.loads(t.execute('SELECT snapshot FROM state').fetchone()[0])['events']
print('NOT_REPRODUCED:CPU_US:%d:OF:%d' % (max(v['child_cpu_us'] for e in jobs for v in e['observations'].values() if type(v) is dict and 'child_cpu_us' in v), args['compute']['cpu'] * 10 ** 6))'''


def diagnose(o, mode):
    """Why a plan did not complete: the ledger keeps only the kind of the error. The same epochs with their audits in a store by
    themselves, with the same limits; the store keeps the text of the error."""
    m = MODES[mode]; args = load((ROOT / 'a16d_examples/compute.json').read_bytes())['args']; args['compute']['work'] = m['work']
    with tempfile.TemporaryDirectory(prefix='cg-a17g4-study-') as d:
        d = Path(d).resolve(); (d / 'claim').write_bytes(canonical(o)); place = Q.build(d / 'profile') if m['planned'] else ROOT
        return subprocess.run([sys.executable, '-ESsB', '-c', DIAGNOSE, str(d / 'store'), str(d / 'claim'), str(m['epochs']), json.dumps(args)], cwd=place, capture_output=True, text=True).stdout.strip() or 'NO_ANSWER'


def limit(reason):
    """Does the diagnosis name a limit of the job? If the repeated job completed: can its slowest worker have been over the CPU limit the first time?"""
    x = reason.split(':')
    if x[:2] == ['NOT_REPRODUCED', 'CPU_US']: return int(x[2]) * SPREAD >= int(x[4])
    return any(k in reason for k in T.RESOURCE)


def attempt(o, mode):
    m = MODES[mode]; p = S.plan([('study', o)], [o['epsilon']], m['epochs'], m['work']); t = time.monotonic_ns()
    with tempfile.TemporaryDirectory(prefix='cg-a17g4-study-') as d:
        d = Path(d).resolve(); (d / 'plan').write_bytes(canonical(Q.adopt(p) if m['planned'] else p))
        program = [sys.executable, '-B', str(ROOT / 'a17g4_profile.py'), 'run', 'a17c_sweep'] if m['planned'] else [sys.executable, '-ESsB', str(ROOT / 'a17c_sweep.py')]
        x = subprocess.run([*program, str(d / 'plan'), str(d / 'out')], capture_output=True, text=True); out = dict(exit=x.returncode, wall_us=(time.monotonic_ns() - t) // 1000, reserved=p['total'])
        try: r = load((d / 'out/report.json').read_bytes(), S.MAX_REPORT)['records'][0]; job, reasons = stored(d / 'out/case-01')
        except (OSError, Invalid, sqlite3.Error) as e: return dict(out, status='FAILED', reason=('NO_REPORT:' + x.stderr[-200:] + repr(e))[:300], diagnosis=diagnose(o, mode))
        es = job['events'] if job else []; seen = [e['observations'] for e in es if e['status'] in ('COMMITTED', 'UNCHANGED')]
        out.update(epochs=[e['status'] for e in es], probes=sum(v['generator_telemetry']['epoch_probes_reported'] for v in seen), calls={k: sum(v[k]['arithmetic']['method_calls'] for v in seen) for k in ROLES}, cpu_us={k: sum(v[k]['child_cpu_us'] for v in seen) for k in ROLES})
        if r['outcome'] != 'COMPLETE' or x.returncode: return dict(out, status='FAILED', reason=(str(r['outcome']) + ':' + ';'.join(map(str, reasons)))[:300], diagnosis=diagnose(o, mode))
        a = r['response']; return dict(out, status='COMPLETE', certificate=next(e['certificate'] for e in reversed(es) if e['status'] == 'COMMITTED'), answer=dict(digest=a['certificate_digest'], tags=tags([c['path'], c['tag']] for c in a['data']['cells'])))


def revisit():
    """The planned profile on all known claims of this study: which certificates are the stored ones, and what the others are now."""
    rows = [r for f in STORED for r in map(json.loads, O.lines(ROOT / f)) if 'runs' in r]
    with ThreadPool(os.cpu_count()) as pool: new = pool.map(lambda r: attempt(r['claim'], 'planned'), rows, chunksize=1)
    same = lambda r, z: z['status'] == 'COMPLETE' and z['certificate'] == r['runs']['planned'].get('certificate')
    return dict(schema='cg-a17g4-revisit-v1', release='HOLD', scope='KNOWN_CLAIMS_NOT_EVIDENCE', code_sha256=code(), files=files(STORED), claims=len(rows), complete=sum(z['status'] == 'COMPLETE' for z in new), same=sum(map(same, rows, new)),
                other=[dict(label=r['label'], claim=r['claim'], before={k: v for k, v in r['runs']['planned'].items() if k in ('status', 'diagnosis', 'certificate')}, now=z) for r, z in zip(rows, new) if not same(r, z)])


def measure(x): return dict(schema=ROW, label=label(x), family=x['family'], n=x['n'], frame=x['frame'], claim=x['claim'], runs={m: attempt(x['claim'], m) for m in MODES})


# ---- evaluation -----------------------------------------------------------------------------

def inspect(row):
    """Facts of one planned row, from certificates verified here."""
    o = row['claim']; q = parse(o); out = dict(label=row['label'], area=str(area(q.domain)), rejected=[], runs={}); part = {}
    for m in MODES:
        r = row['runs'][m]; f = out['runs'][m] = dict(read=False, limit=False, reserved=r['reserved'], epochs=r.get('epochs'))
        if r['status'] != 'COMPLETE': f.update(reason=r['reason'] + ' ' + r['diagnosis'], limit=limit(r['diagnosis'])); out['rejected'] += [] if f['limit'] else [m]; continue
        c = r['certificate']
        try:
            c0 = {**c, 'parent': None}; c0['digest'] = V.identity(c0)       # a later epoch names its parent, which is not kept; the partition itself is checked in full
            a = V.verify(o, c0); b = I.verify(o, c0); need(a['interval'] == b['interval'] == c['interval'], 'STUDY_INTERVALS')
            need(c['digest'] == V.identity(c) == r['answer']['digest'] and tags([x['path'], x['proof']['tag']] for x in c['leaves']) == r['answer']['tags'], 'STUDY_ANSWER')
        except (Invalid, KeyError, TypeError) as e: out['rejected'].append(m); f['reason'] = 'EVALUATION:' + str(e)[:200]; continue
        lo, hi = map(F, c['interval']); part[m] = T.cells(q, c); f.update(read=True, interval=c['interval'], width=str(hi - lo), leaves=len(c['leaves']), probes=r['probes'], calls=r['calls'], cpu_us=r['cpu_us'], wall_us=r['wall_us'])
    out['conflicts'] = sum(T.meets(b, d) for m in part for k in part for b, t in part[m] if t == 'INSIDE' for d, s in part[k] if s == 'OUTSIDE')
    return out


def width(x, m):
    """A run without a result counts against the planned profile, whichever of the two it is."""
    r = x['runs'][m]; return F(r['width']) if r['read'] else F(x['area']) if MODES[m]['planned'] else F(0)


def below(facts, planned, family, mode, bound):
    """Families whose summed width of the planned profile is at most (bound < 1) or below (bound 1) that of `mode`; None if a row is missing."""
    if any(facts.get(k) is None for k in planned): return None
    s = {f: [sum((width(facts[k], m) for k in planned if family[k] == f and not facts[k]['runs'][mode].get('limit')), F(0)) for m in ('planned', mode)] for f in dict.fromkeys(family[k] for k in planned)}
    return [f for f, (a, b) in s.items() if b > 0 and (a <= bound * b if bound < 1 else a < b)]        # a family without any comparison does not count


def judge(facts, planned, family):
    """Verdicts from the facts of the rows that belong to the design (CG-M70)."""
    rows = [facts.get(k) for k in planned]; count = len(dict.fromkeys(family[k] for k in planned)); read = lambda x, *m: x is not None and all(x['runs'][k]['read'] for k in m); known = lambda x, *m: x is not None and all(x['runs'][k]['read'] or x['runs'][k].get('limit') for k in m)
    def universal(bad, full): return 'FALSIFIED' if any(x is not None and bad(x) for x in rows) else 'NOT_FALSIFIED' if rows and all(map(full, rows)) else 'INCONCLUSIVE'
    def families(v, least): return 'INCONCLUSIVE' if v is None or not count else 'NOT_FALSIFIED' if len(v) >= least else 'FALSIFIED'
    return dict(H1=universal(lambda x: not x['runs']['planned']['read'], lambda x: x is not None), H2=universal(lambda x: x['rejected'] or x['conflicts'], lambda x: known(x, *MODES)),
                H3=universal(lambda x: read(x, 'planned', 'delivered') and width(x, 'planned') > width(x, 'delivered'), lambda x: read(x, 'planned') and known(x, 'delivered')),
                H4=families(below(facts, planned, family, 'delivered', SAME), count), H5=families(below(facts, planned, family, 'delivered_long', 1), count - 8 + FAMILIES))


def totals(facts):
    out = dict(claims=len(facts), complete={m: sum(x['runs'][m]['read'] for x in facts) for m in MODES}); full = [x for x in facts if all(x['runs'][m]['read'] for m in MODES)]; out['compared'] = len(full)
    s = {m: sum((F(x['runs'][m]['width']) for x in full), F(0)) for m in MODES}; out['width'] = {m: str(v) for m, v in s.items()}; out['ratio'] = {m: round(float(s['planned'] / s[m]), 4) if s[m] else None for m in MODES if m != 'planned'}
    for m in ('delivered', 'delivered_long'): out['against_' + m] = {k: sum(f(F(x['runs']['planned']['width']), F(x['runs'][m]['width'])) for x in full) for k, f in (('narrower', lambda a, b: a < b), ('equal', lambda a, b: a == b), ('wider', lambda a, b: a > b))}
    for k in ('probes', 'leaves', 'wall_us'): out[k] = {m: sum(x['runs'][m][k] for x in full) for m in MODES}
    for k in ('calls', 'cpu_us'): out[k] = {m: {r: sum(x['runs'][m][k][r] for x in full) for r in ROLES} for m in MODES}
    out['reserved'] = {m: {k: sum(x['runs'][m]['reserved'][k] for x in full) for k in S.FIELDS} for m in MODES}
    return out


def shares(facts):
    """Mean part of the domain left open, on the claims that all plans completed. The sums of `totals` add widths of claims of every size, so the largest matrices decide them."""
    full = [x for x in facts if all(x['runs'][m]['read'] for m in MODES)]; s = {m: sum((F(x['runs'][m]['width']) / F(x['area']) for x in full), F(0)) for m in MODES}
    return dict(compared=len(full), mean={m: round(float(v) / max(1, len(full)), 6) for m, v in s.items()}, ratio={m: round(float(s['planned'] / v), 4) if v else None for m, v in s.items() if m != 'planned'})


def evaluate(rows, part):
    p = plan(part); want = {label(x): x for x in p}; names = [r.get('label') for r in rows]; seen = {}; outside = []
    for k, r in zip(names, rows):
        x = want.get(k)
        if r.get('schema') == ROW and x is not None and names.count(k) == 1 and plain(x['claim']) == r.get('claim'): seen[k] = r
        else: outside.append(k)
    facts = {k: inspect(r) for k, r in seen.items()}; family = {k: x['family'] for k, x in want.items()}
    groups = {g: {str(v): totals([facts[k] for k, x in want.items() if k in facts and x[g] == v]) for v in dict.fromkeys(x[g] for x in p)} for g in ('frame', 'family', 'n')}
    return dict(schema=EVALUATION, part=part, release='HOLD', planned=len(p), rows=len(rows), counted=len(facts), outside=outside, missing=[k for k in want if k not in facts], hypotheses=judge(facts, list(want), family),
                families={m: below(facts, list(want), family, m, b) for m, b in (('delivered', SAME), ('delivered_long', 1))}, incomplete={m: {k: x['runs'][m]['reason'] for k, x in facts.items() if not x['runs'][m]['read']} for m in MODES}, total=totals(list(facts.values())), shares=shares(facts.values()), by=groups, facts=[facts[k] for k in want if k in facts])


# ---- power ----------------------------------------------------------------------------------

def spread():
    """log(width of the planned search / width of the greedy search) per known family, around its mean: how much families differ."""
    out = {}
    for h, greedy in (('H4', 'greedy_small'), ('H5', 'greedy')):
        s = {}
        for f in KNOWN:
            for r in map(json.loads, O.lines(ROOT / f)):
                if 'runs' in r and all(r['runs'][m]['status'] == 'VERIFIED' for m in ('plan_small', greedy)):
                    for i, m in enumerate(('plan_small', greedy)): a, b = map(F, r['runs'][m]['certificate']['interval']); s.setdefault((f, r['family']), [F(0), F(0)])[i] += b - a
        v = [log(a / b) for a, b in s.values()]; out[h] = [x - sum(v) / len(v) for x in v]
    return out


def power():
    """How often each hypothesis would pass if there were nothing to it, and if there were just enough to matter.
    H1 to H3 pass if none of the claims shows a failure that occurs at the given rate, claims taken as independent."""
    n = len(plan('heldout')); g = random.Random(17); s = spread(); fams = len(HELDOUT['families'])
    def rate(h, reduction, bound, least): return round(sum(sum((1 - reduction) * exp(g.choice(s[h])) < bound for _ in range(fams)) >= least for _ in range(DRAWS)) / DRAWS, 4)
    return dict(known_families=len(s['H5']), draws=DRAWS, universal=dict(failure_rate_excluded=.02, pass_at_that_rate=round(.98 ** n, 4), rate_that_matters_little=.001, pass_at_small_rate=round(.999 ** n, 4)),
                H4=dict(no_effect=rate('H4', 0, float(SAME), fams), at_the_threshold=rate('H4', 1 - float(SAME), float(SAME), fams), smallest_effect=SMALL['H4'], pass_at_smallest_effect=rate('H4', SMALL['H4'], float(SAME), fams)),
                H5=dict(no_effect=rate('H5', 0, 1, FAMILIES), smallest_effect=SMALL['H5'], pass_at_smallest_effect=rate('H5', SMALL['H5'], 1, FAMILIES)))


# ---- files ----------------------------------------------------------------------------------

def known_claims():
    """Digests of every claim in the stored rows of the earlier studies."""
    out = set()
    for f in [*sorted(ROOT.glob('A17g2*.jsonl*')), *(ROOT / f for f in STORED)]: out |= {sha(canonical(r['claim'])) for r in map(json.loads, O.lines(f)) if type(r.get('claim')) is dict}
    return out


def files(names): return [dict(file=f, sha256=sha((ROOT / f).read_bytes())) for f in names]


def registration(known):
    d = plain(design('heldout')); need(not known_claims() & {x['claim_sha256'] for x in d['plan']}, 'STUDY_CLAIM_KNOWN'); need(len({x['claim_sha256'] for x in d['plan']}) == len(d['plan']), 'STUDY_CLAIM_TWICE')
    return dict(schema=REGISTRATION, release='HOLD', status='REGISTERED_BEFORE_HELDOUT_RUNS', written_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), design=d, design_sha256=sha(canonical(d)), code_sha256=code(),
                round=5, known=files(known), boundary={f: sum(boundary(x) for x in plan('heldout') if x['family'] == f) for f in HELDOUT['families']}, hypotheses=list(HYPOTHESES), power=power(), descriptive=list(DESCRIPTIVE),
                consequence='Round 1 falsified H1 and H2, round 4 falsified H2. After the rounds 2, 3 and 4 the search was corrected for defects that no hypothesis had caught; those profiles are not recommended, whatever their rounds showed. If in this round H1 to H4 are not falsified, and R1 to R3 of A17g4_RANGE_PREREGISTRATION_2.json are not either, the stage recommends the planned profile for new projects; H5 decides whether one epoch of 33 probes is recommended instead of several. Any other outcome is reported and the recommendation is withheld. There is no sixth round in this stage.',
                rules=['No held-out claim was run through any search before this file was pushed. The families were chosen with the count `boundary`: in how many of its 20 claims the boundary passes through the domain, from the signs at 81 points.', 'Every row is reported; none is repeated.', 'A run without a result never helps the planned profile.', 'A deviation is recorded in a later file, never by editing this one.'])


def registered(path):
    r = json.loads(Path(path).read_text()); d = plain(design('heldout'))
    need(r.get('schema') == REGISTRATION and r.get('design') == d and r.get('design_sha256') == sha(canonical(d)), 'STUDY_REGISTRATION_DESIGN'); need(r.get('code_sha256') == code(), 'STUDY_REGISTRATION_CODE')
    return sha(Path(path).read_bytes())


def load_rows(files):
    """(headers, rows). Every header must name the running code. A torn last line is an error, not a row."""
    heads = []; rows = []
    for f in files:
        data = f.read_bytes(); data = gzip.decompress(data) if f.suffix == '.gz' else data; need(data.endswith(b'\n'), 'STUDY_TORN_FILE'); x = [json.loads(v) for v in data.splitlines()]
        h = [v for v in x if v.get('schema') == HEADER]; need(x[0].get('schema') == HEADER and all(v.get('code_sha256') == code() for v in h), 'STUDY_HEADER'); heads += h; rows += [v for v in x if v.get('schema') != HEADER]
    return heads, rows


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--part', required=True, choices=('explore', 'scaled', 'revisit', 'preregister', 'heldout', 'evaluate')); p.add_argument('--out', required=True, type=Path)
    p.add_argument('--registration', type=Path); p.add_argument('--shard', default='1/1'); p.add_argument('--rows', nargs='*', type=Path, default=[]); p.add_argument('--of', choices=('explore', 'scaled', 'heldout'), default='heldout')
    a = p.parse_args(argv); i, k = map(int, a.shard.split('/')); need(1 <= i <= k, 'STUDY_SHARD')
    if a.part == 'preregister': body = registration(BEFORE)
    elif a.part == 'revisit': body = revisit()
    elif a.part == 'evaluate':
        need(a.rows, 'STUDY_ROWS'); heads, rows = load_rows(a.rows); body = evaluate(rows, a.of); body['headers'] = heads
        body['files'] = [dict(file=f.name, sha256=sha(f.read_bytes())) for f in a.rows]; body['code_sha256'] = code()
    else:
        head = dict(schema=HEADER, part=a.part, shard=a.shard, started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), code_sha256=code(), registration_sha256=None,
                    host=dict(system=platform.system(), machine=platform.machine(), python=platform.python_version(), cpus=os.cpu_count()))
        if a.part == 'heldout': need(a.registration is not None, 'STUDY_REGISTRATION'); head['registration_sha256'] = registered(a.registration)
        with a.out.open('xb') as f:
            T.write(f, head)
            for x in plan(a.part)[i - 1::k]:
                row = measure(x); T.write(f, row); print(row['label'], *(f"{m}={v['certificate']['interval']}" if v['status'] == 'COMPLETE' else f"{m}={v['reason'][:120]}" for m, v in row['runs'].items()), flush=True)
        return
    with a.out.open('x') as f: f.write(json.dumps(body, indent=1, sort_keys=True) + '\n')


if __name__ == '__main__': main()
