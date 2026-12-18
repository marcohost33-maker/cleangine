"""A17g2d calibrated arithmetic cost model: pooled fit, leave-one-family-out envelope.

A17g2c fitted log calls = a + b log n + c log probes on three families and took the largest
training residual as envelope. Its calibration hypothesis H4 was rejected (verify 56 of 60):
an in-sample residual says how well the fit describes the families it has seen, not how far a
new family can lie above it.

This module keeps form, prediction point (probes = work), margin and rule of A17g2c, all through
a17g2c_cost (nothing is copied), and changes two things:

  rows      every family measured so far (A17g2c training and held-out demand rows)
  envelope  per role the largest residual a family shows against a fit that has not seen it
            (leave one family out), never below the largest in-sample residual            (CG-F69)

The envelope is an empirical upper deviation across families, not a guarantee. If families were
exchangeable draws and the scores came from one fixed fit, the largest of k family scores would
be exceeded by a new family with probability at most 1/(k+1); with refits per left-out family
(jackknife style) and hand-picked families neither premise holds. k = 7 here.

Floats are used for the descriptive fit only, as in a17g2c_cost.
"""
from math import log
import a17g2c_cost as K
from cg_contract import need, sha, canonical

ROLES = K.ROLES
MARGIN = K.MARGIN                # unchanged; fixed before the A17g2d held-out runs as well
MIN_FAMILIES = 4


def complete(rows):
    return [r for r in rows if r.get('error') is None and set(r['roles']) == set(ROLES)]


def residual(model, role, row):
    """log(measured calls) - central log prediction at the reported probe count of the row."""
    a, b, c = (float(v) for v in model['roles'][role]['coefficients'])
    return log(row['roles'][role]['calls']) - (a + b * log(row['n']) + c * log(row['probes_reported']))


def lofo(rows):
    """Per role and family: largest residual of the family's rows against the fit on all other
    families. K.fit checks every sub-design (FIT_DESIGN) itself."""
    rows = complete(rows); fams = sorted({r.get('family') for r in rows}, key=str)
    need(all(type(f) is str and f for f in fams) and len(fams) >= MIN_FAMILIES, 'LOFO_FAMILIES')
    out = {x: {} for x in ROLES}
    for f in fams:
        m = K.fit([r for r in rows if r['family'] != f])
        for x in ROLES: out[x][f] = max(residual(m, x, r) for r in rows if r['family'] == f)
    return out


def fit(rows):
    """Model in the a17g2c_cost schema (so K.predict, K.feasible and K.rule read it unchanged):
    pooled coefficients, max_residual = max(in-sample, leave-one-family-out, 0)."""
    rows = complete(rows); model = K.fit(rows); by = lofo(rows)
    for x in ROLES:
        r = model['roles'][x]; q = max(float(r['max_residual']), max(by[x].values()), 0.0)
        r.update(in_sample_max_residual=r['max_residual'], lofo_max_residual={f: repr(v) for f, v in by[x].items()},
                 max_residual=repr(q))
    model.update(envelope='MAX_OF_IN_SAMPLE_AND_LEAVE_ONE_FAMILY_OUT_RESIDUAL', families=sorted(by[ROLES[0]]))
    return model


def model_digest(model):
    return sha(b'CG-A17G2D-MODEL-V1\0' + canonical(model))


def binding(row):
    """Role with the largest measured call count of a complete demand row."""
    return max(ROLES, key=lambda x: row['roles'][x]['calls'])
