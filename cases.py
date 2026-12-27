"""Matched pre-round histories. Never advance on an evaluated draw."""
from random import Random
from pathlib import Path
import json

import bpdraw
import compact
import engine
import oracle


def generated(n,seed,rounds):
    state = {f'T{i:02}':bpdraw.Team() for i in range(n)}
    rng = Random(f'results:{seed}')
    history = []
    for r in range(1,rounds+1):
        rooms,cost = compact.pair(state,seed+r)
        assert bpdraw.check(state,rooms)==(cost,True)
        ranks = {x:k for room in rooms for x,k in zip(room,rng.sample(range(1,5),4))}
        history.append((rooms,ranks))
        bpdraw.advance(state,rooms,ranks)
    return state,history


def small():
    yield 'four',oracle.four(),[([tuple('ABCD')],dict(zip('ABCD',range(1,5))))]
    yield 'blank',{x:bpdraw.Team() for x in 'ABCDEFGH'},[]
    with Path(__file__).with_name('example.csv').open(encoding='utf-8-sig') as f:
        state,rounds = engine.read(f)
    rooms,ranks = engine.unpack(rounds[1])
    bpdraw.advance(state,rooms,ranks)
    yield 'example',state,[(rooms,ranks)]
    yield '1699',*generated(16,1699,1)
    for n in (8,12,16):
        for i in range(1,5):
            seed = 100*n+i
            yield str(seed),*generated(n,seed,3)


def exhibit():
    state = {x:bpdraw.Team() for x in 'ABCDEFGH'}
    history = []
    for ordered,places in [('ABCDEFGH','12341234'),('BAFECDHG','12343412')]:
        rooms = [tuple(ordered[:4]),tuple(ordered[4:])]
        ranks = dict(zip(ordered,map(int,places)))
        assert bpdraw.check(state,rooms)==(0,True)
        history.append((rooms,ranks))
        bpdraw.advance(state,rooms,ranks)
    return state,history


def supplement():
    from sampler import Subsets,Field
    yield 'exhibit',*exhibit()
    yield 'tie72',*generated(8,72,4)
    found = 0
    for seed in range(2001,2101):
        state,history = generated(16,seed,3)
        if len(list(bpdraw.pools(state)))==4:
            continue
        plan = Subsets(Field(state),True)
        if any(0<w<plan.count for w in plan.marginals()[2].values()):
            yield str(seed),state,history
            found += 1
            if found==2:
                return
    raise AssertionError('insufficient multiroom cases')


ARCHIVE_HASH = '58b9c415018e3cc877609aa60a3df1345ff49396b6c56a90af60c454f59ed44e'


def archive_data(path=None):
    from hashlib import sha256
    target = Path(path) if path else Path(__file__).with_name('wudc2026.json')
    if not target.is_file():
        raise ValueError('provide the local wudc2026.json with --archive PATH')
    raw = target.read_bytes()
    if sha256(raw).hexdigest()!=ARCHIVE_HASH:
        raise ValueError('archive digest mismatch')
    return json.loads(raw)


def large(path=None):
    draws = archive_data(path)
    yield '6401',*generated(64,6401,4)
    ledger = {}
    history = []
    for i,rows in enumerate(draws,1):
        rooms = [tuple(x for x,_ in row) for row in rows]
        ranks = dict(pair for row in rows for pair in row)
        state = {x:ledger.setdefault(x,bpdraw.Team()) for x in sorted(ranks)}
        yield f'W{i}',state,history
        history.append((rooms,ranks))
        for room in rooms:
            high = max(state[x].points for x in room)
            for p,x in enumerate(room):
                t = state[x]
                t.pulls += int(t.points<high)
                t.points += 4-ranks[x]
                t.uses[p] += 1
