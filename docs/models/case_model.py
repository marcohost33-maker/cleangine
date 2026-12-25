"""Exhaustive model of step 6 of docs/ADR-006: the start of each case is an entry of the ledger. No engine code.

Companion of activation_model.py, which covers destinations and the budget. Here a decision has one
destination and a workspace with cases that run in order, as in a17d_workspace. A ledger is a tuple of
entries, (decision, status) for an activation and (decision, case number) for the start of a case; its head
is the state itself (a perfect hash). The ledger holds only the start of a case, the workspace its outcome (the
ADR counts one anchor step per case). Clients interleave step by step, may crash before any step and may lose
the answer of the anchor. An adversary, or an operator restoring a backup, may put back any earlier copy of the
ledger directory, of a workspace (also: no workspace yet), or of both. The anchor is not rolled back.

check(...) visits every reachable state and returns their number, the violated properties and the facts,
the last two with a shortest trace. Properties:
  TWICE     work on one case began twice
  INACTIVE  work on a case began while the activation was not ACTIVE
  REFUND    the anchored history lost or changed a charge or a start
  STUCK     without a rollback, the anchored state can no longer be found on disk
  HANG      no sequence of ordinary client steps leads to a settled state: every activation final and every
            case DONE or FORFEITED, or (only with a rollback) an explicit refusal: ledger stale, workspace gone
Facts, reachable but no violation:
  COMPLETE  every case ran and is DONE
  DISPUTED  a case is FORFEITED in the workspace while an earlier copy of it says DONE

The switches turn single rules off, to show that each of them is needed and that each property can fail.
"""
from collections import deque
from types import SimpleNamespace

INTENT, ACTIVE, FORFEITED, STARTED, DONE = 'INTENT', 'ACTIVE', 'FORFEITED', 'STARTED', 'DONE'
IDLE = ('idle',)
PROPOSAL = dict(
    decisions=('A',), cases=1, clients=2, rollback=True,
    active=False,         # start with the activations already ACTIVE, to spend the states on the cases
    anchored=True,        # False: the current file decides, there is no anchor
    anchor_first=True,    # False: work begins before the anchor step
    in_ledger=True,       # False: the start of a case is recorded in the workspace only
    forfeit=True,         # False: an interrupted case is run again
    need_active=True,     # False: cases may start while the activation is INTENT
    keep_charge=True,     # False: forfeiting a case takes its entry out of the ledger
    reuse_file=True,      # False: a prepared file that exists already is an error, even with the same content
    resume=False,         # True: after a lost answer, finding the own head in the anchor counts as having won
    name_attempt=False,   # True: the entry of a case also names the client that starts it
)


def status(ledger, d): return next((x[1] for x in ledger if x[0] == d and isinstance(x[1], str)), None)


def started(ledger, d, k): return any(x[:2] == (d, k) for x in ledger)


def steps(s, o):
    """(label, next state, fault) for every possible step. State: disk = (ledger, prepared), anchor, workspaces, runs, clients, copies."""
    (ledger, prepared), anchor, spaces, runs, clients, copies = s
    head = anchor if o.anchored else ledger

    def go(label, c, pc, disk=None, a=None, w=None, r=None, fault=False):
        d = disk or (ledger, prepared); w = spaces if w is None else w
        kept = copies | {('ledger', d)} | set(enumerate(w)) if o.rollback else copies
        return f'client {c} {label}', (d, anchor if a is None else a, w, runs if r is None else r, clients[:c] + (pc,) + clients[c + 1:], kept), fault

    def prepare(label, c, new, job=None):
        if new in prepared and not o.reuse_file: return
        pc = ('cas', ledger, new, job)
        yield go(f'prepares {label}', c, pc if o.anchor_first or job is None else ('work', job, pc), (ledger, prepared | {new}))

    def put(i, outcomes): return spaces[:i] + (outcomes,) + spaces[i + 1:]

    for c, pc in enumerate(clients):
        if pc != IDLE: yield go('crashes', c, IDLE, fault=True)
        if pc == IDLE:
            if ledger != head:
                if head in prepared: yield go('publishes the anchored state', c, IDLE, (head, prepared))
                continue                                                             # otherwise STALE: refuse
            for i, d in enumerate(o.decisions):
                at, w = status(ledger, d), spaces[i]
                if at is None: yield from prepare(f'{d} INTENT', c, ledger + ((d, INTENT),))
                if at == INTENT and w is None: yield go(f'creates the workspace of {d}', c, IDLE, w=put(i, ()))
                if at == INTENT and w is not None:                                   # complete workspace, or a partial one given up
                    for new in (ACTIVE, FORFEITED): yield from prepare(f'{d} {new}', c, tuple((d, new) if x == (d, INTENT) else x for x in ledger))
                if w is None or not (at == ACTIVE or at == INTENT and not o.need_active): continue
                k = len(w) - (STARTED in w); job = (i, k); case = f'case {k} of {d}'
                if k == o.cases: continue
                if not o.in_ledger:
                    if STARTED in w: yield go(f'forfeits {case}', c, IDLE, w=put(i, w[:k] + (FORFEITED,)))
                    else: yield go(f'records the start of {case} in the workspace', c, ('work', job, ('finish', job)), w=put(i, w + (STARTED,)))
                elif not started(ledger, d, k): yield from prepare(f'the start of {case}', c, ledger + ((d, k, c) if o.name_attempt else (d, k),), job)
                elif not o.forfeit: yield go(f'takes up the interrupted {case}', c, ('work', job, ('finish', job)))
                elif not o.keep_charge: yield from prepare(f'the refund of {case}', c, tuple(x for x in ledger if x[:2] != (d, k)))
                else: yield go(f'forfeits {case}', c, IDLE, w=put(i, w + (FORFEITED,)))
        elif pc[0] == 'cas':
            _, old, new, job = pc
            won = IDLE if job is None else ('work', job, ('finish', job)) if o.anchor_first else ('finish', job)
            unsure = ('unsure', new, job) if o.resume and job is not None else IDLE  # the proposal treats a lost answer as an interruption
            if not o.anchored: yield go('overwrites the ledger', c, won, (new, prepared)); continue
            if anchor == old:
                yield go('advances the anchor', c, won, a=new)
                yield go('advances the anchor, the answer is lost', c, unsure, a=new, fault=True)
            else: yield go('loses the race', c, IDLE)
            if unsure != IDLE: yield go('gets no answer, the anchor did not move', c, unsure, fault=True)
        elif pc[0] == 'unsure': yield go('finds its head in the anchor', c, ('work', pc[2], ('finish', pc[2]))) if anchor == pc[1] else go('does not find its head in the anchor', c, IDLE)
        elif pc[0] == 'work': yield go(f'begins work on case {pc[1][1]} of {o.decisions[pc[1][0]]}', c, pc[2], r=tuple(sorted(runs + (pc[1],))))
        elif pc[0] == 'finish':
            i, k = pc[1]; w = spaces[i]
            if w is not None and w[k:] == (() if o.in_ledger else (STARTED,)) and len(w[:k]) == k: yield go(f'records case {k} of {o.decisions[i]} DONE', c, IDLE, w=put(i, w[:k] + (DONE,)))
            else: yield go(f'cannot record case {k} of {o.decisions[i]}, the workspace moved on', c, IDLE)
    if o.rollback:
        for where, old in copies:
            if where == 'ledger' and old != (ledger, prepared): yield 'an earlier copy of the ledger directory is restored', (old, anchor, spaces, runs, clients, copies), True
            if where != 'ledger' and old != spaces[where]: yield f'an earlier copy of the workspace of {o.decisions[where]} is restored', ((ledger, prepared), anchor, put(where, old), runs, clients, copies), True


def violations(before, after, o):
    (ledger, prepared), anchor, _, runs, _, _ = after; out = []; new = [x for x in set(runs) if runs.count(x) > before[3].count(x)]
    if len(set(runs)) < len(runs): out.append('TWICE')
    if any(status(anchor if o.anchored else ledger, o.decisions[i]) != ACTIVE for i, _ in new): out.append('INACTIVE')
    if o.anchored:
        if len(anchor) < len(before[1]) or any(x != y and (x[1] != INTENT or x[0] != y[0]) for x, y in zip(before[1], anchor)): out.append('REFUND')
        if not o.rollback and anchor != ledger and anchor not in prepared: out.append('STUCK')
    return out


def settled(s, o):
    (ledger, prepared), anchor, spaces, _, clients, _ = s
    if any(pc != IDLE for pc in clients): return False
    if o.anchored and ledger != anchor: return o.rollback and anchor not in prepared   # STALE is refused
    return all(status(ledger, d) == FORFEITED or status(ledger, d) == ACTIVE and (o.rollback if w is None else len(w) == o.cases and STARTED not in w) for d, w in zip(o.decisions, spaces))


def facts(s, o):
    spaces, copies = s[2], s[5]
    if all(w is not None and w == (DONE,) * o.cases for w in spaces): yield 'COMPLETE'
    if any(where != 'ledger' and old and spaces[where] and any(x == DONE and y == FORFEITED for x, y in zip(old, spaces[where])) for where, old in copies): yield 'DISPUTED'


def check(cap=400_000, **switches):
    """(number of states, {property: shortest trace}, {fact: shortest trace}). Stops at the first violation; HANG needs all states."""
    unknown = set(switches) - set(PROPOSAL)
    if unknown: raise TypeError(f'unknown switches: {sorted(unknown)}')
    o = SimpleNamespace(**{**PROPOSAL, **switches}); n = len(o.decisions)
    ledger = tuple((d, ACTIVE) for d in o.decisions) if o.active else (); disk = (ledger, frozenset()); spaces = ((() if o.active else None),) * n
    start = (disk, ledger, spaces, (), (IDLE,) * o.clients, frozenset({('ledger', disk), *enumerate(spaces)}) if o.rollback else frozenset())
    states = [start]; number = {start: 0}; parent = [None]; before = [[]]; found = {}; seen = {}

    def trace(i, last=()):
        t = list(last)
        while parent[i] is not None: i, label = parent[i]; t.append(label)
        return t[::-1]

    for i, s in enumerate(states):                                                     # states grows while it is read: breadth first
        for label, t, fault in steps(s, o):
            for v in violations(s, t, o): found.setdefault(v, trace(i, (label,)))
            if t not in number:
                number[t] = len(states); states.append(t); parent.append((i, label)); before.append([])
                for f in facts(t, o):
                    if f not in seen: seen[f] = trace(number[t])
                if len(states) > cap: raise RuntimeError('MODEL_CAP')
            if not fault: before[number[t]].append(i)
        if found: return len(states), found, seen
    good = {i for i, s in enumerate(states) if settled(s, o)}; todo = deque(good)
    while todo:
        for i in before[todo.popleft()]:
            if i not in good: good.add(i); todo.append(i)
    if len(good) < len(states): found['HANG'] = trace(next(i for i in range(len(states)) if i not in good))
    return len(states), found, seen


CASES = (
    ('proposal, two clients, one case, rollback', dict()),
    ('proposal, one client, two cases, rollback', dict(clients=1, cases=2)),
    ('proposal, two clients, two cases, activation done, rollback', dict(cases=2, active=True)),
    ('proposal, one client, two workspaces with one case, activation done, rollback', dict(clients=1, decisions=('A', 'B'), active=True)),
    ('proposal, three clients, two cases, no rollback', dict(clients=3, cases=2, rollback=False)),
    ('work before the anchor step', dict(anchor_first=False, rollback=False)),
    ('start recorded in the workspace only', dict(in_ledger=False)),
    ('interrupted case run again', dict(forfeit=False, rollback=False)),
    ('no anchor, one client, activation done, rollback', dict(anchored=False, clients=1, active=True)),
    ('cases may start before ACTIVE', dict(need_active=False, rollback=False)),
    ('refund of a forfeited case', dict(keep_charge=False, rollback=False)),
    ('existing prepared file refused', dict(reuse_file=False, rollback=False)),
    ('lost answer, own head counts as won', dict(resume=True, rollback=False)),
    ('the same with one client', dict(resume=True, rollback=False, clients=1)),
    ('the same, the entry names the client', dict(resume=True, name_attempt=True, rollback=False)),
    ('the same, three clients, two cases', dict(resume=True, name_attempt=True, rollback=False, clients=3, cases=2)),
    ('the same, two clients, one case, rollback (40 s)', dict(resume=True, name_attempt=True, cap=1_500_000)),
)

if __name__ == '__main__':
    for name, kw in CASES:
        n, bad, seen = check(**kw); print(f'{name}: {n} states', 'no violation' if not bad else '', 'facts: ' + ', '.join(sorted(seen)) if not bad else '')
        for k, t in bad.items(): print('  ', k, *('\n      ' + x for x in t))
