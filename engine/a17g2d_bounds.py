"""A17g2d: decimal reports that enclose, and the erratum for the area bounds printed by A17g2b.

Defect (review finding on a17g2b_oracle.py, line 130): a17g2b_oracle.containment decides its
verdict with exact rationals alo <= area <= ahi, but prints both ends with _dec, which truncates
toward zero to 30 digits. For a positive transcendental area the printed upper end is therefore
below the area: the printed pair is not an enclosure. Example: diagonal-1 at eps 1/2 has area
pi/4 = 0.785398163397448309615660845819875..., printed [0.785398163397448309615660845819,
0.785398163397448309615660845819]. The verdict is not affected; the printed numbers are.

a17g2b_oracle.py is frozen (ADR-002) and its hash is part of A17g2b_MEASUREMENTS.json, so the
file is not edited. This module is the additive correction:

  dec_down, dec_up   largest decimal <= x and smallest decimal >= x with a fixed digit count
  report             [dec_down(lo), dec_up(hi)], checked to enclose [lo, hi] before it is returned
  containment        the verdict of a17g2b_oracle.containment with outward-rounded bounds
  erratum            for every stored A17g2b row: recompute the exact enclosure, show that the
                     stored strings are exactly the truncations (so the defect is reproduced, not
                     assumed), that the stored verdict is unchanged, and give corrected bounds

Exact rationals only; no floating point.
"""
from fractions import Fraction as F
from pathlib import Path
import a17g2b_oracle as O
from cg_contract import need, sha

ROOT = Path(__file__).resolve().parent
DIGITS = 30
SCHEMA = 'cg-a17g2d-erratum-v1'
TARGET = 'A17g2b_MEASUREMENTS.json'


def _fmt(k, digits):
    s = '-' if k < 0 else ''; k = abs(k); q = 10 ** digits
    return f'{s}{k // q}.{k % q:0{digits}d}'


def _digits(digits):
    need(type(digits) is int and 1 <= digits <= 200, 'BOUNDS_DIGITS')


def dec_down(x, digits=DIGITS):
    """Largest decimal with `digits` fractional digits that is <= x (floor, also for x < 0)."""
    need(type(x) is F, 'BOUNDS_ARGUMENT'); _digits(digits)
    return _fmt((x.numerator * 10 ** digits) // x.denominator, digits)


def dec_up(x, digits=DIGITS):
    """Smallest decimal with `digits` fractional digits that is >= x (ceiling)."""
    need(type(x) is F, 'BOUNDS_ARGUMENT'); _digits(digits)
    return _fmt(-((-x.numerator * 10 ** digits) // x.denominator), digits)


def report(lo, hi, digits=DIGITS):
    """Decimal strings [a, b] with a <= lo <= hi <= b. The enclosure is checked on the strings
    that are returned, not on the numbers they were made from (CG-F67)."""
    need(type(lo) is F and type(hi) is F and lo <= hi, 'BOUNDS_ARGUMENT')
    a, b = dec_down(lo, digits), dec_up(hi, digits)
    need(F(a) <= lo and hi <= F(b), 'BOUNDS_NOT_ENCLOSING')
    return [a, b]


def containment(claim, lo, hi, precision=O.PRECISION, digits=DIGITS):
    """Verdict of a17g2b_oracle.containment (one source of truth for the decision) with bounds
    that enclose the exact area."""
    v = O.containment(claim, lo, hi, precision)['verdict']; b = O.area_bounds(claim, precision)
    if b is None: return dict(verdict=v, bounds=None, rounding=None)
    return dict(verdict=v, bounds=report(b[0], b[1], digits), rounding='OUTWARD_DECIMAL', digits=digits)


# ---- erratum over the stored A17g2b rows ----------------------------------------------------

def stored_rows(obj, path=''):
    """Every stored object that carries a claim and an oracle audit with an area verdict."""
    if isinstance(obj, dict):
        o = obj.get('oracle')
        if 'claim' in obj and isinstance(o, dict) and isinstance(o.get('area'), dict): yield path, obj
        for k in sorted(obj): yield from stored_rows(obj[k], f'{path}/{k}')
    elif isinstance(obj, list):
        for i, v in enumerate(obj): yield from stored_rows(v, f'{path}/{i}')


def erratum_row(path, row):
    """Recompute one row. `reproduced` says that the stored strings are the truncations of the
    exact ends; `proven_not_enclosing` that the stored upper end is below the exact lower end,
    hence below the area."""
    o = row['oracle']; lo, hi = (F(v) for v in o['interval']); stored = o['area']
    out = dict(path=path, model=row.get('model'), epsilon=row['claim']['epsilon'], interval=o['interval'],
               stored_verdict=stored['verdict'], stored_bounds=stored['bounds'])
    new = containment(row['claim'], lo, hi); b = O.area_bounds(row['claim'])
    out.update(verdict=new['verdict'], verdict_unchanged=new['verdict'] == stored['verdict'], bounds=new['bounds'])
    if b is None:
        out.update(reproduced=stored['bounds'] is None, stored_encloses=None, proven_not_enclosing=None)
    else:
        need(type(stored['bounds']) is list and len(stored['bounds']) == 2, 'ERRATUM_STORED_BOUNDS')
        slo, shi = (F(v) for v in stored['bounds'])
        out.update(reproduced=stored['bounds'] == [O._dec(b[0]), O._dec(b[1])],
                   stored_encloses=slo <= b[0] and b[1] <= shi, proven_not_enclosing=shi < b[0])
    return out


def erratum(measurements, measurements_sha256):
    """The erratum as a pure function of the stored measurements and the frozen oracle."""
    code = sha((ROOT / 'a17g2b_oracle.py').read_bytes())
    need(measurements['code_sha256']['a17g2b_oracle.py'] == code, 'ERRATUM_ORACLE_HASH')
    rows = [erratum_row(p, r) for p, r in stored_rows(measurements)]; need(rows, 'ERRATUM_NO_ROWS')
    with_bounds = [r for r in rows if r['bounds'] is not None]
    return dict(
        schema=SCHEMA, release='HOLD', status='ADDITIVE_CORRECTION_NO_MEASUREMENT_REPEATED',
        target=dict(file=TARGET, sha256=measurements_sha256, oracle_sha256=code),
        defect=('a17g2b_oracle.containment prints both area bounds truncated toward zero to 30 digits; the printed upper '
                'end is below the exact area whenever the area is not a 30-digit decimal. Verdicts were computed with '
                'exact rationals and are not affected.'),
        correction='bounds below are dec_down(lower) and dec_up(upper) of the same exact enclosure (a17g2d_bounds.report)',
        digits=DIGITS, precision_bits=O.PRECISION, rows=rows,
        summary=dict(rows=len(rows), with_bounds=len(with_bounds), not_supported=len(rows) - len(with_bounds),
                     reproduced=sum(r['reproduced'] for r in rows),
                     verdict_unchanged=sum(r['verdict_unchanged'] for r in rows),
                     stored_encloses=sum(r['stored_encloses'] is True for r in rows),
                     stored_not_enclosing=sum(r['stored_encloses'] is False for r in rows),
                     proven_not_enclosing=sum(r['proven_not_enclosing'] is True for r in rows),
                     corrected_enclose=sum(F(r['bounds'][0]) <= F(r['bounds'][1]) for r in with_bounds)))
