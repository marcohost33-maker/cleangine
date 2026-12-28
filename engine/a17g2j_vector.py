"""A17g2j: a17g2h_vector.propose with a descent that ends.

`polish` of A17g2h improves a vector by steps along other vectors and halves the step only when no step helps. The
vector is not normalised, so it can grow without end along one direction while the value falls towards a limit it
never reaches (after 20 000 rounds still one unit in the eleventh digit per round). The search then runs until a time limit
stops it. Found with the matrix hanowa-8 of round 2 of the study; the delivered search of A17g2h has the same defect.
No certificate is affected: every leaf passes the exact test.

Here the number of rounds is bounded. On the claims seen before the longest descent took 146 rounds. A17g2h is delivered and
stays as it is (docs/ADR-002, ADR-003); `propose` is its code with this one function exchanged.
"""
from types import FunctionType
import a17g2h_vector as X

ROUNDS = 400


def polish(g, best, others):
    """Descent of the worst corner by steps along the other vectors; steps shrink when none helps. At most ROUNDS rounds."""
    value = g.worst(best); step = 0.25
    for _ in range(ROUNDS):
        if not (step > 1e-6 and value > g.e2 * (1 - 1e-6)): break
        found = None
        for o in others:
            for p, q in ((step, 0.0), (-step, 0.0), (0.0, step), (0.0, -step)):
                w = X.mix(best, o, p, q, 1.0); f = g.worst(w)
                if f < value: found, value = w, f
        if found is None: step /= 2
        else: best = found
    return best


propose = FunctionType(X.propose.__code__, {**vars(X), 'polish': polish}, 'propose', X.propose.__defaults__)
