"""A17g2e: the stored A17g2b area verdicts, checked against the rectangle reference.

A17g2b stored 126 rows with an area verdict; 4 of them carry NOT_SUPPORTED because a disk crosses
more than one edge of the domain. The result here is a pure function of the two frozen files:

  * for the 122 rows with bounds, the new enclosure lies inside the outward-rounded bounds of the
    A17g2d erratum. Both routes use the same frozen pi and cap enclosures and return identical
    rationals on these rows; this checks the decomposition, not the primitives,
  * for the 4 rows without bounds, it gives bounds and the verdict on the stored engine interval.

The frozen files are not edited and no engine run is repeated (docs/ADR-003).

Usage (inside engine/):  python a17g2e_archive.py --out NEW_FILE
The output file must not exist yet; compare it byte for byte with A17g2e_RECTANGLES_A17g2b.json.
"""
import argparse
import json
import re
from fractions import Fraction as F
from pathlib import Path
from a17g2d_bounds import report, stored_rows
from a17g2e_rectangle import area_bounds
from cg_contract import need, rat, sha

ROOT = Path(__file__).resolve().parent
SCHEMA = 'cg-a17g2e-rectangles-v1'
SOURCES = {'A17g2b_MEASUREMENTS.json': '99ffb4ac0b9018dbd752f8150230d55d80315aa0d8cd22760b9efc10ebb91942',
           'A17g2d_ERRATUM_A17g2b.json': '92c14103e07a20566dc62a1944eb208d5b3e434605c7c363ed6d857afc9e4eb7'}


def load(root=ROOT):
    out = []
    for name, digest in SOURCES.items():
        b = (Path(root) / name).read_bytes(); need(sha(b) == digest, 'ARCHIVE_DIGEST'); out.append(json.loads(b))
    return out


def _bound(s):
    """A printed area bound: decimal string with 30 fractional digits, as a17g2d_bounds.report writes it."""
    need(type(s) is str and re.fullmatch(r'(0|[1-9][0-9]{0,99})\.[0-9]{30}', s) is not None, 'ARCHIVE_BOUND_SYNTAX')
    return F(s)


def _pair(v, number):
    need(type(v) is list and len(v) == 2, 'ARCHIVE_PAIR')
    return number(v[0]), number(v[1])


def evaluate(measurements, erratum):
    rows = dict(stored_rows(measurements)); prior = {r['path']: r for r in erratum['rows']}
    need(rows and len(prior) == len(erratum['rows']) and prior.keys() == rows.keys(), 'ARCHIVE_ROWS')
    cache = {}; confirmed = 0; added = []
    for path, row in rows.items():
        c = row['claim']; key = json.dumps([c[k] for k in ('matrix', 'domain', 'epsilon')])
        if key not in cache: cache[key] = area_bounds(c)
        need(cache[key] is not None, 'ARCHIVE_NOT_COVERED'); lo, hi = cache[key]
        a, b = _pair(row['oracle']['interval'], rat); need(a <= lo and hi <= b, 'ARCHIVE_INTERVAL')
        if prior[path]['bounds'] is None:
            added.append(dict(path=path, model=row.get('model'), epsilon=c['epsilon'], domain=c['domain'],
                              interval=row['oracle']['interval'], stored_verdict=prior[path]['verdict'],
                              verdict='CONTAINED', bounds=report(lo, hi)))
        else:
            a, b = _pair(prior[path]['bounds'], _bound); need(a <= lo and hi <= b, 'ARCHIVE_BOUNDS')
            confirmed += 1
    return dict(schema=SCHEMA, release='HOLD', status='ADDITIVE_REFERENCE_NO_MEASUREMENT_REPEATED',
                sources=SOURCES, rows=len(rows), distinct_geometries=len(cache), bounds_confirmed=confirmed,
                verdicts_added=len(added), added=added)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True); args = ap.parse_args(argv)
    text = json.dumps(evaluate(*load()), indent=1) + '\n'
    with open(args.out, 'x', encoding='ascii', newline='\n') as f: f.write(text)


if __name__ == '__main__': main()
