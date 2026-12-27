"""Sample a checked CSV history or reproduce the local distribution study."""
from collections import Counter,defaultdict
from itertools import combinations,chain
from math import sqrt
from pathlib import Path
from random import Random
from time import perf_counter
import argparse
import csv
import gc
import json
import sys
import tracemalloc

import bpdraw
import cases
import compact
import engine
import oracle
import sampler

OUT = Path('results')


def save(path,data):
    path.write_text(json.dumps(data,separators=(',',':'),sort_keys=True)+'\n',encoding='utf8')


def table(path,rows):
    with path.open('w',newline='') as out:
        writer = csv.DictWriter(out,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def wilson(k,n):
    z = 1.95996398454
    center = (k+z*z/2)/(n+z*z)
    half = z*sqrt(k*(1-k/n)+z*z/4)/(n+z*z)
    return max(0,center-half),min(1,center+half)


def measure(key,state,history,plan,method,n,rename=False):
    names = sorted(state)
    first = names[0]
    pair = tuple(names[:2])
    if history:
        pair = next((tuple(sorted(r[:2])) for r in history[-1][0]
                     if set(r[:2])<=state.keys()),pair)
    variable = first
    if plan:
        pulls = plan.marginals()[1]
        variable = next((x for x in names if 0<pulls[x]<plan.count),first)
    token = f'bp-study/{key}/{method}/{rename}'
    rng,control = Random(token),Random('shuffle/'+token)
    remap = dict(zip(names,reversed(names))) if rename else dict(zip(names,names))
    working = {remap[x]:state[x] for x in reversed(state)} if rename else state
    solver = {'hungarian':bpdraw.pair,'compact':compact.pair}.get(method)
    events = Counter(dict(OG=0,promoted=0,variable=0,reunite=0,shuffled=0))
    seats,promotions,partners,after,whole = [Counter() for _ in range(5)]
    expected = 0
    cost = None
    start = perf_counter()
    for _ in range(n):
        if solver:
            rooms,value = solver(working,rng.getrandbits(128))
        else:
            rooms,value = plan.draw(rng),plan.minimum
        if rename:
            rooms = [tuple(remap[x] for x in r) for r in rooms]
        if cost is None:
            cost = value
        if cost!=value or bpdraw.check(state,rooms)!=(cost,True):
            raise ArithmeticError(key)
        public = sampler.canonical(state,rooms)
        if plan:
            whole['/'.join(','.join(r) for h,group in public for r in group)] += 1
        locations = {}
        for h,group in public:
            for i,r in enumerate(group):
                for p,x in enumerate(r):
                    seats[x,p] += 1
                    promotions[x] += h>state[x].points
                    locations[x] = h,p,i,len(group)
                partners.update(combinations(sorted(r),2))
            if len(group)>1:
                cols = list(map(list,zip(*group)))
                for col in cols:
                    control.shuffle(col)
                group = zip(*cols)
            for r in group:
                after.update(combinations(sorted(r),2))
        a,b = map(locations.get,pair)
        if a[0]==b[0] and a[1]!=b[1]:
            expected += 1/a[3]
        if key=='four':
            events['swaps'] += oracle.swapped(rooms[0])
    events.update(OG=seats[first,0],promoted=promotions[first],variable=promotions[variable],
                  reunite=partners[pair],shuffled=after[pair])
    seconds = perf_counter()-start
    summary = dict(method=method,n=n,cost=cost,seconds=seconds,first=first,variable=variable,
                   pair=pair,conditional=expected/n,events={k:[v,*wilson(v,n)] for k,v in events.items()},
                   seat_hhi=sum(v*v for v in seats.values())/(n*n*len(names)),
                   partner_hhi=2*sum(v*v for v in partners.values())/(9*n*n*len(names)))
    if plan:
        summary.update(whole=dict(whole),masses=encode(names,seats,promotions,partners),
                       shuffled={f'{x}/{y}':after[x,y] for x,y in combinations(names,2)})
    return summary


def encode(names,seats,promotions,partners):
    return dict(seat={x:[seats[x,p] for p in range(4)] for x in names},
                promotion={x:promotions[x] for x in names},
                partner={f'{x}/{y}':partners[x,y] for x,y in combinations(names,2)})


def exact(key,state):
    f = sampler.Field(state)
    stats = []
    for method,build in [('profile',sampler.Profiles),('subset',sampler.Subsets),
                         ('tight',lambda f:sampler.Subsets(f,True))]:
        gc.collect()
        tracemalloc.start()
        start = perf_counter()
        plan = build(f)
        elapsed = perf_counter()-start
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
        if method=='profile':
            count,price,groups = plan.count,plan.minimum,len(plan.groups)
        assert (plan.count,plan.minimum)==(count,price)
        stats.append(dict(case=key,teams=len(state),profiles=groups,method=method,
                          states=len(plan.memo),seconds=elapsed,peak_bytes=peak))
    assert bpdraw.pair(state)[1]==compact.pair(state)[1]==price
    result = dict(labelled=count,canonical=count//f.factor,objective=price,stats=stats,
                  masses=encode(sorted(state),*plan.marginals()))
    if len(state)<=8:
        hist,draws = oracle.brute(state)
        assert min(hist)==price and hist[price]==count and len(draws)==count//f.factor
        result.update(histogram=hist,whole={'/'.join(','.join(r) for h,g in public for r in g):v
                                           for public,v in draws.items()})
    return result,plan


def study(large,archive=None):
    OUT.mkdir(exist_ok=True)
    series = cases.large(archive) if large else chain(cases.small(),cases.supplement())
    for key,state,history in series:
        start = perf_counter()
        data = dict(teams=len(state),state={x:vars(t) for x,t in state.items()},runs={})
        methods = ['hungarian','compact']
        plan = None
        if large:
            data['exact'] = sampler.sample(state,0)
            assert data['exact']['status']=='refused'
        else:
            data['history'] = history
            data['exact'],plan = exact(key,state)
            methods += ['uniform1','uniform2']
        for method in methods:
            for rename in ([False,True] if method in methods[:2] and
                           key in ('801','1201','1601','1602','tie72') else [False]):
                if perf_counter()-start>59:
                    raise TimeoutError(key)
                run = measure(key,state,history,plan,method,8 if large else 10000,rename)
                data['runs'][method+('_reversed' if rename else '')] = run
        assert len({r['cost'] for r in data['runs'].values()})==1
        data['seconds'] = perf_counter()-start
        save(OUT/(key+'.json'),data)
        print(key,run['cost'],round(data['seconds'],3),flush=True)
        if data['seconds']>60:
            raise TimeoutError(key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['sample','small','large'])
    parser.add_argument('--seed',type=int,default=0)
    parser.add_argument('--method',choices=['subset','tight','profile'],default='subset')
    parser.add_argument('--limit',type=int,default=65536)
    parser.add_argument('--archive',type=Path,help='pinned local WUDC JSON for large replay')
    args = parser.parse_args()
    if args.archive and args.action!='large':
        parser.error('--archive applies only to large')
    if args.action!='sample':
        try:
            study(args.action=='large',args.archive)
        except ValueError as exc:
            parser.error(str(exc))
        return
    sys.stdin.reconfigure(encoding="utf-8-sig", newline="")
    _, _, result = engine.sample_history(sys.stdin, args.seed, args.method, args.limit)
    print(json.dumps(result))
    return 0 if result['status']=='exact' else 2


if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,csv.Error) as exc:
        print(exc,file=sys.stderr)
        sys.exit(2)
