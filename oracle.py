"""Small raw-rule audit. No engine pool or eligibility calls."""
from collections import Counter
from fractions import Fraction
from itertools import permutations, product
from unittest.mock import patch

import bpdraw
import compact


def four():
    state = {x: bpdraw.Team() for x in 'ABCD'}
    bpdraw.advance(state, [('A','B','C','D')], dict(zip(state, range(1,5))))
    return state


def swapped(room):
    return all(room[ord(x)-65] == chr(i+65) and x != chr(i+65)
               for i,x in enumerate(room))


def shuffles(module):
    state = four()
    counts = Counter()
    for orders in product(permutations(range(4)), repeat=2):
        pending = iter(orders)
        def shuffle(items):
            if len(items)>1:
                assert len(items)==4
                items[:] = [items[i] for i in next(pending)]
        with patch.object(module.Random, 'shuffle', staticmethod(shuffle)):
            (room,), cost = module.pair(state)
        assert cost == 0 and next(pending, None) is None
        counts[room] += 1
    assert len(counts)==9
    for i in range(4):
        assert Counter({x:sum(n for r,n in counts.items() if r[i]==x)
                        for x in state if x!=chr(65+i)}) == Counter(
                            {x:192 for x in state if x!=chr(65+i)})
    return counts


def brute(state):
    """Labelled rooms must have descending maxima. Compare selected vs remaining."""
    if len(state) not in (4,8):
        raise ValueError('oracle limited to four or eight')
    histogram = Counter()
    winners = Counter()
    best = float('inf')
    for seq in permutations(state):
        rooms = [seq[i:i+4] for i in range(0,len(seq),4)]
        levels = [max(state[x].points for x in room) for room in rooms]
        if levels != sorted(levels,reverse=True):
            continue
        left = set(state)
        public = []
        for high in dict.fromkeys(levels):
            group = sorted(r for r,h in zip(rooms,levels) if h==high)
            chosen = set().union(*group)
            if high != max(state[x].points for x in left):
                break
            if len(group) != (sum(state[x].points==high for x in left)+3)//4:
                break
            left -= chosen
            if any((state[x].points,-state[x].pulls)<(state[y].points,-state[y].pulls)
                   for x in chosen for y in left):
                break
            public.append((high,tuple(group)))
        else:
            cost = sum(state[x].uses[i%4] for i,x in enumerate(seq))
            histogram[cost] += 1
            if cost < best:
                winners.clear()
                best = cost
            if cost == best:
                winners[tuple(public)] += 1
    return histogram,winners


if __name__ == '__main__':
    import engine
    for module,p in [(bpdraw,Fraction(1,6)),(compact,Fraction(7,24))]:
        counts = shuffles(module)
        print(module.__name__,sorted((''.join(r),v) for r,v in counts.items()))
        assert Fraction(sum(n for r,n in counts.items() if swapped(r)),576)==p
    from math import comb
    assert [4*comb(2,k)**2 for k in range(3)] == [4,16,4]
    with open('example.csv') as f:
        example, rounds = engine.read(f)
    bpdraw.advance(example,*engine.unpack(rounds[1]))
    for state in [four(),dict.fromkeys('ABCDEFGH',bpdraw.Team()),example]:
        hist, counts = brute(state)
        print(hist,len(counts),Counter(counts.values()))
        assert min(hist)==bpdraw.pair(state)[1]==compact.pair(state)[1]
