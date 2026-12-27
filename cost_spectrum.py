"""Independent optimal draw counts using integer-encoded cost polynomials.

Expand the permanent by inclusion-exclusion over subsets of labelled columns.
Encode x^(prior seat uses) as B^uses for B > n!, so coefficients cannot carry.
The least occupied digit gives the optimum; that digit counts its attainments.
This oracle uses saved histories, not any of the libraries under test.
"""
from collections import Counter
import json, math, csv
from itertools import permutations
from pathlib import Path
from itertools import product

DIR=Path(__file__).resolve().parent/'results'
def tiers(s):
    return {t:(-a['points'],a['pulls']) for t,a in s.items()}

def raw(n,s):
    levels=tiers(s)
    order=sorted(levels.values())
    ix=0
    while ix<n:
        # Each untouched leader's score must be exhausted before starting a new pool.
        stop=ix
        while stop<n and order[stop][0]==order[ix][0]: stop+=1
        end=4*((stop+3)//4)
        yield order[ix:end]
        ix=end

def validate(d):
    hist=d['history']
    s={x:dict(points=0,pulls=0,uses=[0]*4) for x in d['state']}
    for rooms,ranks in hist:
        assert sorted(t for room in rooms for t in room)==sorted(s)
        levels=tiers(s)
        observed=sorted(rooms,key=lambda room:min(levels[t][0] for t in room))
        for slab in raw(len(s),s):
            take=len(slab)//4
            assert sorted(levels[t] for room in observed[:take] for t in room)==slab
            observed=observed[take:]
        assert not observed
        for room in rooms:
            assert sorted(ranks[t] for t in room)==[1,2,3,4]
            top=max(s[t]['points'] for t in room)
            for j,t in enumerate(room):
                a=s[t]
                a['uses'][j]+=1
                a['pulls']+=int(a['points']<top)
                a['points']+=4-ranks[t]
    assert s==d['state']
    return s

def distribution(d):
    s=validate(d)
    n=len(s)
    assert n in (4,8,12,16)
    w=math.factorial(n).bit_length()
    basis=tiers(s)
    cols=Counter()
    roomfactor=1
    for p in raw(n,s):
        b=len(p)//4
        roomfactor*=math.factorial(b)
        for j in range(4):
            cols[tuple((1<<(w*s[t]['uses'][j])) if basis[t] in p else 0 for t in s)]+=b
    answer=0
    # Collapse identical columns, restoring binomial weights.
    data=[[(r,(-1)**r*math.comb(m,r),tuple(r*val for val in col)) for r in range(m+1)] for col,m in cols.items()]
    for sub in product(*data):
        if sum(x[0] for x in sub)==0:continue
        v=math.prod(x[1] for x in sub)
        for row in zip(*(x[2] for x in sub)):
            v*=sum(row)
            if not v:break
        answer+=v
    # All n are even, so the inclusion-exclusion sign is (-1)^size.
    assert answer>0
    optimum=((answer&-answer).bit_length()-1)//w
    coeff=(answer>>(w*optimum))% (1<<w)
    assert coeff%roomfactor==0
    a=d['exact']
    assert (optimum,coeff,coeff//roomfactor)==(a['objective'],a['labelled'],a['canonical'])
    if 'histogram' in a:
        assert sum(v<<(w*int(k)) for k,v in a['histogram'].items())==answer
    spectrum=[]
    remaining=answer
    while remaining:
        remaining,k=divmod(remaining,1<<w)
        assert not k%roomfactor
        spectrum.append(k//roomfactor)
    # An independent total without position costs: choose the names in each
    # slice of a split tier, then assign each pool to its labelled seats.
    ways=math.prod(math.factorial(v) for v in Counter(basis.values()).values())
    for p in raw(n,s):
        ways*=math.factorial(len(p))
        ways//=math.prod(math.factorial(v) for v in Counter(p).values())
    assert sum(spectrum)*roomfactor==ways
    return spectrum

def promotion_costs(d, team='T00'):
    """Enumerate all seat orders in the eight-team worked example, by cost."""
    state=validate(d)
    order=tiers(state)
    slabs=list(raw(8,state))
    assert len(state)==8 and [len(s) for s in slabs]==[4,4]
    counts=Counter()
    for p in permutations(order):
        if sorted(order[n] for n in p[:4])!=slabs[0]:
            continue
        value=sum(state[n]['uses'][i%4] for i,n in enumerate(p))
        lifted=any(state[x]['points']>state[team]['points']
                   for x in (p[:4] if team in p[:4] else p[4:]))
        counts[value,lifted]+=1
    return counts

def verify():
    summary=[]
    cells=[]
    for f in sorted(DIR.glob('*.json')):
        d=json.loads(f.read_text(encoding='utf8'))
        if not isinstance(d,dict) or not d.get('exact'):continue
        if d['exact'].get('status')=='refused':
            assert d['teams']>16 and 'labelled' not in d['exact']
            continue
        s=distribution(d)
        low=next(i for i,t in enumerate(s) if t>0)
        if f.stem=='tie72':
            counts=promotion_costs(d)
            assert all(counts[k,True]+counts[k,False]==v for k,v in enumerate(s))
            assert sum(counts.values())==sum(s)==1152
            assert (counts[4,True],counts[4,False])==(4,6)
            assert (counts[5,True],counts[5,False])==(24,24)
        nxt=s[low+1] if low+1<len(s) else 0
        summary.append([f.stem,len(d['state']),low,s[low],nxt,s[low]+nxt,sum(s)])
        cells.extend((f.stem,k,v) for k,v in enumerate(s))
    if not summary:raise ValueError('No exact histories found')
    return summary,cells

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run without -O: the verification uses assertions.')
    summary,cells=verify()
    for name,header,rows in [
        ('cost_budget','case teams minimum optimal one_more within_one all_legal',summary),
        ('cost_spectrum','case cost canonical',cells),
    ]:
        with (DIR/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(header.split())
            w.writerows(rows)
    print('Verified and tabulated',len(summary),'histories.')
