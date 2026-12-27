"""Validate saved evidence and export compact comparisons."""
from itertools import product
from statistics import mean
import argparse
import json
from pathlib import Path

from audit import OUT,table,wilson
import bpdraw
import cases
import compact
import oracle
import figures
import sampler

METHODS = ('hungarian','compact','uniform1','uniform2')


def read(key):
    return json.loads((OUT/f'{key}.json').read_text())


def events(key,run,exact):
    masses = exact.get('masses')
    first = run['first']
    pair = '/'.join(map(str,run['pair']))
    if not masses:
        return {}
    return dict(OG=masses['seat'][first][0],promoted=masses['promotion'][first],
                variable=masses['promotion'][run['variable']],swaps=3,
                reunite=masses['partner'][pair],shuffled=masses['partner'][pair])


def flatten(data,kind):
    if kind=='seat':
        return {(x,p):v for x,row in data[kind].items() for p,v in enumerate(row)}
    return data[kind]


def gap(run,reference,kind,total):
    actual = run['masses'] if kind!='shuffled' else dict(partner=run['shuffled'])
    target = 'partner' if kind=='shuffled' else kind
    a,b = flatten(actual,target),flatten(reference,target)
    assert a.keys()==b.keys()
    diff = {x:a[x]/run['n']-b[x]/total for x in a}
    worst = max(diff,key=lambda x:abs(diff[x]))
    return mean(map(abs,diff.values())),worst,diff[worst]


def check_mass(data,total):
    assert all(sum(v)==total for v in data['seat'].values())
    n = len(data['seat'])
    for p in range(4):
        assert sum(v[p] for v in data['seat'].values())==n*total//4
    for x in data['seat']:
        assert sum(v for pair,v in data['partner'].items() if x in pair.split('/'))==3*total
    assert all(0<=v<=total for v in data['promotion'].values())


def saved_large():
    yield '6401',*cases.generated(64,6401,4)
    for i in range(1,10):
        key = f'W{i}'
        state = {int(x):bpdraw.Team(**t) for x,t in read(key)['state'].items()}
        assert len(state)==(320 if i<3 else 324)
        yield key,state,None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,help='also reconstruct archived states')
    args = parser.parse_args()
    comparisons,stats,summary,gaps,aggregate = [],[],[],[],[]
    orderings = []
    for module in (bpdraw,compact):
        counts = oracle.shuffles(module)
        for r,n in sorted(counts.items()):
            assert n==((32 if oracle.swapped(r) else 80) if module==bpdraw else
                       (56 if oracle.swapped(r) else 68))
            orderings.append(dict(method=module.__name__,room=''.join(r),weight=n,uniform=64))
    table(OUT/'orders.csv',orderings)
    minima = {f'W{i}':v for i,v in enumerate((0,0,0,22,293,316,320,350,610),1)}
    large = cases.large(args.archive) if args.archive else saved_large()
    from itertools import chain
    for key,state,history in chain(cases.small(),cases.supplement(),large):
        data = read(key)
        assert data['state']=={str(x):vars(t) for x,t in state.items()}
        assert data['seconds']<=60
        exact = data['exact']
        total = exact.get('labelled')
        if total:
            assert data['history']==json.loads(json.dumps(history))
            assert len(data['runs'])>=4
            stats.extend(exact['stats'])
            check_mass(exact['masses'],total)
            if len(state)<=8:
                assert sum(exact['whole'].values())==total
                assert len(set(exact['whole'].values()))==1
            plan = sampler.Subsets(sampler.Field(state),True)
            assert plan.count==total and plan.minimum==exact['objective']
        else:
            assert exact['status']=='refused'
            assert set(data['runs'])=={'hungarian','compact'}
            assert compact.pair(state)[1]==minima.get(key,49)
        for method,run in data['runs'].items():
            n = run['n']
            assert n==(10000 if total else 8)
            assert run['cost']==exact.get('objective',minima.get(key,49))
            summary.append(dict(case=key,teams=len(state),method=method,n=n,cost=run['cost'],
                                labelled=total,canonical=exact.get('canonical'),
                                observed=len(run.get('whole',{})) if total else None,
                                seat_hhi=run['seat_hhi'],partner_hhi=run['partner_hhi'],
                                seconds=run['seconds'],state_seconds=data['seconds']))
            if total:
                check_mass(run['masses'],n)
                assert sum(run['whole'].values())==n
                if 'whole' in exact:
                    assert run['whole'].keys()<=exact['whole'].keys()
                for kind in ('seat','promotion','partner','shuffled'):
                    mae,worst,value = gap(run,exact['masses'],kind,total)
                    gaps.append(dict(case=key,method=method,kind=kind,mean_abs=mae,
                                     largest_at=worst,signed_gap=value))
            ref = events(key,run,exact)
            for event,(k,lo,hi) in run['events'].items():
                assert (lo,hi)==wilson(k,n)
                comparisons.append(dict(case=key,method=method,event=event,
                                        team=run['variable'] if event=='variable' else run['first'],
                                        pair='/'.join(map(str,run['pair'])),hits=k,n=n,rate=k/n,
                                        lo=lo,hi=hi,exact_hits=ref.get(event),labelled=total,
                                        conditional=run['conditional'] if event=='reunite' else None))
    for size,method,kind in product((8,12,16),METHODS,('seat','promotion','partner','shuffled')):
        values = [r['mean_abs'] for r in gaps if r['method']==method and r['kind']==kind
                  and r['case'] in {str(100*size+i) for i in range(1,5)}]
        assert len(values)==4
        boot = sorted(mean(row) for row in product(values,repeat=4))
        aggregate.append(dict(teams=size,method=method,kind=kind,mean_abs=mean(values),
                              p025=boot[6],p975=boot[249]))
    paired = []
    for size,method,event in product((8,12,16),METHODS,
                                     ('OG','promoted','variable','reunite','shuffled')):
        deltas = [r['rate']-r['exact_hits']/r['labelled'] for r in comparisons
                  if r['method']==method and r['event']==event
                  and r['case'] in {str(100*size+i) for i in range(1,5)}]
        assert len(deltas)==4
        boot = sorted(mean(row) for row in product(deltas,repeat=4))
        paired.append(dict(teams=size,method=method,event=event,mean_delta=mean(deltas),
                           p025=boot[6],p975=boot[249]))
    for file,rows in [('paired',paired),('events',comparisons),('resources',stats),('summary',summary),
                      ('gaps',gaps),('by_size',aggregate)]:
        table(OUT/(file+'.csv'),rows)
    figures.render(OUT)
    assert sum(p.stat().st_size for p in OUT.iterdir())<200*1024**2


if __name__=='__main__':
    main()
