"""Exhaustive model of the activation protocol proposed in docs/ADR-006. No engine code.

A ledger state is a tuple of activations (decision, destination, status); its head is the state itself
(a perfect hash). Clients interleave step by step and may crash before any step. An adversary, or an
operator restoring a backup, may put back any earlier copy of the ledger directory. Workspaces and the
anchor live elsewhere and are not rolled back.

check(...) visits every reachable state and returns the violated properties with a shortest trace:
  TWICE    one decision was granted for two destinations
  BUDGET   more activations were granted than the contract allows
  REWRITE  the anchored history lost or changed a charge
  STUCK    without a rollback, the anchored state can no longer be found on disk

The switches turn single design decisions off, to show that each of them is needed.
"""
from collections import deque

INTENT, ACTIVE, FORFEITED = 'INTENT', 'ACTIVE', 'FORFEITED'


def replace(ledger, i, status): return ledger[:i] + ((*ledger[i][:2], status),) + ledger[i + 1:]


def steps(s, limit, decisions, anchored, by_head, intent_first, rollback):
    """(label, next state) for every possible step. State: disk = (ledger, prepared), anchor, workspaces, granted, clients, copies."""
    (ledger, prepared), anchor, spaces, granted, clients, copies = s
    head = lambda: anchor if anchored else ledger

    def go(label, c, pc, disk=None, a=None, w=None, g=None):
        d = disk or (ledger, prepared); return label, (d, anchor if a is None else a, spaces if w is None else w, granted if g is None else g, clients[:c] + (pc,) + clients[c + 1:], copies | {d} if rollback else copies)

    for c, pc in enumerate(clients):
        if pc != ('idle',): yield go(f'client {c} crashes', c, ('idle',))
        if pc == ('idle',):
            if ledger != head():
                if head() in prepared: yield go(f'client {c} publishes the anchored state', c, pc, (head(), prepared))
                continue                                                             # otherwise STALE: refuse
            for d in decisions:
                if all(x[0] != d for x in ledger) and len(ledger) < limit:
                    if intent_first: yield go(f'client {c} prepares {d}', c, ('cas', ledger, ledger + ((d, c, INTENT),)), (ledger, prepared | {ledger + ((d, c, INTENT),)} if by_head else frozenset({ledger + ((d, c, INTENT),)})))
                    elif (d, c) not in spaces: yield go(f'client {c} creates {d} first', c, ('late', ledger, d), w=spaces | {(d, c)}, g=granted | {(d, c)})
            for i, (d, dest, status) in enumerate(ledger):
                if status != INTENT: continue
                if (d, dest) not in spaces: yield go(f'client {c} creates the workspace of {d}', c, pc, w=spaces | {(d, dest)})
                for new in (ACTIVE, FORFEITED):                                       # complete workspace, or a partial one given up
                    if (d, dest) in spaces: n = replace(ledger, i, new); yield go(f'client {c} prepares {d} {new}', c, ('cas', ledger, n), (ledger, prepared | {n} if by_head else frozenset({n})))
        elif pc[0] == 'late': n = pc[1] + ((pc[2], c, ACTIVE),); yield go(f'client {c} records {pc[2]}', c, ('cas', pc[1], n), (ledger, prepared | {n}))
        elif pc[0] == 'cas':
            _, old, new = pc; won = {(d, dest) for d, dest, status in new if status == ACTIVE}
            if not anchored: yield go(f'client {c} overwrites the ledger', c, ('idle',), (new, prepared), g=granted | won)
            elif anchor == old: yield go(f'client {c} advances the anchor', c, ('idle',), a=new, g=granted | won)
            else: yield go(f'client {c} loses the race', c, ('idle',))
    if rollback:
        for d in copies:
            if d != (ledger, prepared): yield 'an earlier copy of the ledger directory is restored', (d, anchor, spaces, granted, clients, copies)


def violations(before, after, limit, anchored, rollback):
    (ledger, prepared), anchor, _, granted, _, _ = after; out = []
    if len({d for d, _ in granted}) < len(granted): out.append('TWICE')
    if len(granted) > limit: out.append('BUDGET')
    if anchored:
        old = before[1]
        if len(anchor) < len(old) or any(x[:2] != y[:2] or (x[2] != INTENT and x != y) for x, y in zip(old, anchor)): out.append('REWRITE')
        if not rollback and anchor != ledger and anchor not in prepared: out.append('STUCK')
    return out


def check(limit=1, decisions=('A', 'B'), clients=2, anchored=True, by_head=True, intent_first=True, rollback=True, cap=2_000_000):
    """(number of states, {property: shortest trace})."""
    empty = ((), frozenset()); start = (empty, (), frozenset(), frozenset(), (('idle',),) * clients, frozenset({empty}) if rollback else frozenset()); parent = {start: None}; todo = deque([start]); found = {}
    while todo:
        s = todo.popleft()
        for label, n in steps(s, limit, decisions, anchored, by_head, intent_first, rollback):
            bad = [v for v in violations(s, n, limit, anchored, rollback) if v not in found]
            if n not in parent:
                parent[n] = (s, label); todo.append(n)
                if len(parent) > cap: raise RuntimeError('MODEL_CAP')
            for v in bad:
                t = [label]; k = s
                while parent[k] is not None: k, l = parent[k]; t.append(l)
                found[v] = t[::-1]
        if found: return len(parent), found
    return len(parent), found


if __name__ == '__main__':
    for name, kw in (('proposal, no rollback, limit 1', dict(rollback=False)), ('proposal, no rollback, one client, limit 2 of 3', dict(rollback=False, limit=2, clients=1, decisions=('A', 'B', 'C'))), ('proposal with rollback, one decision', dict(decisions=('A',))),
                     ('without anchor, no rollback', dict(anchored=False, rollback=False)), ('without anchor, one client, rollback', dict(anchored=False, clients=1)),
                     ('one prepared file for all', dict(by_head=False, rollback=False)), ('workspace before intent', dict(intent_first=False, rollback=False))):
        n, f = check(**kw); print(f'{name}: {n} states', 'no violation' if not f else ''); [print('  ', k, *('\n      ' + x for x in t)) for k, t in f.items()]
