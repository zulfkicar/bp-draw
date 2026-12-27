import unittest
from collections import Counter
from itertools import permutations, product, combinations
from math import factorial
from random import Random

import bpdraw
import compact
import oracle
import cases
from sampler import Field,Subsets,Profiles,canonical,sample,rows


def expand(plan):
    """Enumerate the named reconstructions of each optimal flow independently."""
    cols = [[] for _ in plan.cap]
    def visit(i,cap):
        if i==len(plan.groups):
            for orders in product(*(permutations(c) for c in cols)):
                seats = [None]*len(plan.f.names)
                for js,names in zip(plan.columns,orders):
                    for j,x in zip(js,names,strict=True):
                        seats[j] = x
                yield plan.f.rooms(seats)
            return
        total = 0
        for row,rest,weight in plan.optimal(i,cap):
            destinations = [j for j,q in enumerate(row) for _ in range(q)]
            orders = set(permutations(destinations))
            assert weight == len(orders)*plan.memo[rest][1]
            total += weight
            for order in orders:
                for j,x in zip(order,plan.groups[i][1],strict=True):
                    cols[j].append(x)
                yield from visit(i+1,rest)
                for j in order:
                    cols[j].pop()
        assert total == plan.memo[cap][1]
    yield from visit(0,plan.cap)


def compare(state):
    hist,expected = oracle.brute(state)
    field = Field(state)
    for plan in (Subsets(field),Subsets(field,True),Profiles(field)):
        assert (plan.minimum,plan.count)==(min(hist),sum(expected.values()))
        draws = expand(plan) if isinstance(plan,Profiles) else (
            plan.unrank(i) for i in range(plan.count))
        actual = Counter(canonical(state,r) for r in draws)
        assert actual==expected and set(actual.values())=={field.factor}
        if isinstance(plan,Subsets):
            seats,pulls,pairs = Counter(),Counter(),Counter()
            for public,w in expected.items():
                for h,group in public:
                    for room in group:
                        for p,x in enumerate(room):
                            seats[x,p] += w
                            if state[x].points<h:
                                pulls[x] += w
                        for pair in combinations(sorted(room),2):
                            pairs[pair] += w
            assert plan.marginals()==(seats,pulls,pairs)
    return hist,expected


class Exact(unittest.TestCase):
    def test_archive_refusal(self):
        with self.assertRaisesRegex(ValueError,'digest mismatch'):
            next(cases.large('example.csv'))
        with self.assertRaisesRegex(ValueError,'archive'):
            next(cases.large('missing-archive.json'))

    def test_walkthrough(self):
        from pathlib import Path
        text = Path('FINDINGS.md').read_text(encoding='utf8')
        _,history = cases.generated(8,72,4)
        for i,(rooms,ranks) in enumerate(history,1):
            cells = [str(i)]
            for room in rooms:
                cells.extend([''.join(x[-1] for x in room),''.join(str(ranks[x]) for x in room)])
            self.assertIn('| '+' | '.join(cells)+' |',text)

    def test_report_801(self):
        state,_ = cases.generated(8,801,3)
        plan = Subsets(Field(state))
        self.assertEqual((plan.minimum,plan.count),(2,12))
        seat,pull,pair = plan.marginals()
        for name in ('T02','T04','T06'):
            self.assertEqual(pull[name],4)
            self.assertEqual(pair['T00',name],4)
        self.assertEqual(seat['T05',1],8)

    def test_shuffles(self):
        for module,a,b in [(bpdraw,32,80),(compact,56,68)]:
            rates = oracle.shuffles(module)
            self.assertEqual(sum(rates.values()),576)
            for room,count in rates.items():
                self.assertEqual(count,a if oracle.swapped(room) else b)

    def test_cli(self):
        import subprocess
        import sys
        import json
        from pathlib import Path
        for method in ('subset','tight','profile'):
            for limit in (2,65536):
                out = subprocess.run([sys.executable,'audit.py','sample','--method',method,
                                      '--limit',str(limit)],input=Path('example.csv').read_text(),
                                     capture_output=True,text=True)
                self.assertEqual(out.returncode,2 if limit==2 else 0)
                result = json.loads(out.stdout)
                if limit==2:
                    self.assertNotIn('rooms',result)
                    self.assertEqual(result['states'],2)
                else:
                    self.assertEqual(result['labelled'],64)
                    self.assertEqual(result['canonical'],64)

    def test_uniform_blank(self):
        state = {x:bpdraw.Team() for x in range(16)}
        a = sample(state,42)
        self.assertEqual(a['states'],65536)
        self.assertEqual(a['labelled'],factorial(16))
        self.assertEqual(a['canonical'],factorial(16)//factorial(4))
        self.assertEqual(sample(state,42,'profile')['labelled'],factorial(16))
        self.assertEqual(sample(state,42,'tight',limit=65535)['status'],'refused')

    def test_supplement(self):
        for key,state,_ in cases.supplement():
            if len(state)==8:
                continue
            plan = Subsets(Field(state),True)
            self.assertEqual(plan.f.factor,2)
            self.assertEqual(plan.count,Profiles(plan.f).count)
            pairs = Counter()
            for rank in range(plan.count):
                for room in plan.unrank(rank):
                    pairs.update(combinations(sorted(room),2))
            self.assertEqual(plan.marginals()[2],pairs)

    def test_exhibit(self):
        state,_ = cases.exhibit()
        self.assertEqual([t.points for t in state.values()],[5,5,2,0,3,3,3,3])
        hist,draws = compare(state)
        self.assertEqual(hist[0],4)
        self.assertEqual(Subsets(Field(state)).marginals()[1],dict(E=4,G=4,C=4,D=4))
        for t in state.values():
            t.pulls = 0
        hist,draws = compare(state)
        self.assertEqual(hist[0],28)
        choices = Counter(''.join(sorted(set(d[0][1][0]) - set('AB'))) for d in draws)
        self.assertEqual(choices,dict(EF=4,EG=4,EH=4,FG=4,FH=4,GH=8))
        self.assertEqual(Subsets(Field(state)).marginals()[1],
                         dict(E=12,F=12,G=16,H=16,C=28,D=28))

    def test_real_tie(self):
        state,_ = cases.generated(8,72,4)
        hist,draws = compare(state)
        self.assertEqual(len(draws),10)
        self.assertEqual(bpdraw.tier(state['T00']),bpdraw.tier(state['T02']))
        p = Subsets(Field(state)).marginals()[1]
        self.assertEqual((p['T00'],p['T02']),(4,6))

    def test_full_maps(self):
        for key,state,_ in cases.small():
            if len(state)<=8:
                with self.subTest(key=key):
                    compare(state)

    def test_scarce(self):
        for points in ([9,7,5,5,5,5,5,0],[8,7,6,5,5,5,5,5],[6,6,6,5,5,5,4,2]):
            state = {i:bpdraw.Team(s,i%2,[int(j==i%4) for j in range(4)])
                     for i,s in enumerate(points)}
            compare(state)

    def test_relabelling(self):
        state,_ = cases.generated(8,12,3)
        names = dict(zip(state,reversed(sorted(state))))
        other = {names[x]:state[x] for x in reversed(state)}
        _,expected = compare(state)
        plan = Subsets(Field(other),True)
        actual = Counter(canonical(state,[tuple(names[x] for x in r)
                                for r in reversed(plan.unrank(i))]) for i in range(plan.count))
        self.assertEqual(expected,actual)

    def test_singleton_dead_end(self):
        state = {i:bpdraw.Team(uses=[int(i!=p) for p in range(4)]) for i in range(4)}
        self.assertEqual(sample(state,1)['labelled'],1)
        field = Field(state)
        field.cost[1] = [0,None,None,None]
        plan = Subsets(field)
        self.assertEqual(plan.memo[1][1],0)
        self.assertGreater(plan.count,0)
        field.cost[0] = [0,None,None,None]
        self.assertEqual(Subsets(field).count,0)

    def test_limits(self):
        state = oracle.four()
        for kwargs in (dict(limit=2),dict(seconds=0),dict(constraints=['streamed'])):
            result = sample(state,10,**kwargs)
            self.assertEqual(result['status'],'refused')
            self.assertNotIn('labelled',result)
            self.assertNotIn('rooms',result)
        self.assertEqual(sample(state,10,limit=2)['states'],2)
        self.assertEqual(sample(dict.fromkeys(range(20),bpdraw.Team()),1)['status'],'refused')

    def test_flow(self):
        self.assertEqual([4*w*w for _,w in rows((2,2),[0,1],2)],[4,16,4])
        field = Field({i:bpdraw.Team() for i in range(8)})
        plan = Profiles(field)
        self.assertEqual(plan.partitions,2520)
        self.assertEqual(plan.count,factorial(8))

    def test_histories(self):
        for n in (4,8,12,16):
            for seed in range(1,7):
                state,_ = cases.generated(n,seed,seed)
                a,b,c = [sample(state,seed,m) for m in ('subset','tight','profile')]
                self.assertEqual(a['objective'],bpdraw.pair(state)[1])
                self.assertEqual(a['objective'],compact.pair(state)[1])
                for row in (a,b,c):
                    self.assertEqual(row['labelled'],a['labelled'])
                    self.assertEqual(bpdraw.check(state,row['rooms']),(a['objective'],True))
