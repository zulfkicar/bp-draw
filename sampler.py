"""Optional exact lotteries over the existing BP policy."""
from collections import Counter, defaultdict
from copy import deepcopy
from math import factorial, prod, inf
from random import Random
from time import monotonic

import bpdraw

RULE = "Sort room tuples only within descending score pools. Preserve OG OO CG CO."
MAX_TEAMS = 16


class Refusal(Exception):
    def __init__(self, reason, states=0):
        super().__init__(reason)
        self.states = states


class Budget:
    def __init__(self, limit=65536, seconds=60):
        self.limit = min(limit,65536)
        self.end = monotonic()+min(seconds,60)
        self.states = 0

    def tick(self):
        if self.states >= self.limit or monotonic() >= self.end:
            raise Refusal("state or time budget", self.states)
        self.states += 1


def canonical(state, rooms):
    by = defaultdict(list)
    for r in rooms:
        by[max(state[x].points for x in r)].append(tuple(r))
    return tuple((h,tuple(sorted(by[h]))) for h in sorted(by,reverse=True))


class Field:
    def __init__(self, state):
        if len(state)>MAX_TEAMS:
            raise Refusal("over 16 teams")
        if not state or len(state)%4:
            raise ValueError("need a positive multiple of four")
        if any(type(t) is not bpdraw.Team or set(vars(t))!={'points','pulls','uses'}
               or len(t.uses)!=4 or any(type(x) is not int or not 0<=x<=27
                                       for x in (t.points,t.pulls,*t.uses))
               for t in state.values()):
            raise Refusal("unsupported history or constraints")
        self.state = deepcopy(state)
        allowed = defaultdict(set)
        self.slots = []
        self.factor = 1
        for h,names in bpdraw.pools(state):
            b = len(names)//4
            self.factor *= factorial(b)
            self.slots.extend([(h,p) for p in range(4)]*b)
            for x in names:
                allowed[bpdraw.tier(state[x])].add(h)
        self.names = sorted(state, key=lambda x:(bpdraw.tier(state[x]),x))
        self.cost = [[t.uses[p] if h in allowed[bpdraw.tier(t)] else None
                      for h,p in self.slots] for t in map(state.get,self.names)]

    def rooms(self, seats):
        return [tuple(seats[j:j+4]) for j in range(0,len(seats),4)]


class Subsets:
    """Cost/count DP or independent tight-edge permanent."""
    def __init__(self, field, tight=False, budget=None):
        self.f = field
        self.budget = budget or Budget()
        self.memo = {}
        self.edges = []
        if tight:
            owners,u,v = bpdraw.assignment(field.cost)
            bound = bpdraw.certify(field.cost,owners,u,v)
        for i,row in enumerate(field.cost):
            self.edges.append([(j,1<<j,0 if tight else c) for j,c in enumerate(row)
                               if c is not None and (not tight or c==u[i]+v[j])])
        price,self.count = self.solve(0)
        self.minimum = bound if tight else price

    def solve(self, mask):
        if mask in self.memo:
            return self.memo[mask]
        self.budget.tick()
        i = mask.bit_count()
        best,n = (0,1) if i==len(self.edges) else (inf,0)
        if i<len(self.edges):
            for _,bit,c in self.edges[i]:
                if mask & bit:
                    continue
                value,k = self.solve(mask|bit)
                if value+c<best:
                    best,n = value+c,0
                if value+c==best:
                    n += k
        self.memo[mask] = best,n
        return best,n

    def options(self,mask):
        for j,bit,c in self.edges[mask.bit_count()]:
            if not bit & mask:
                price,n = self.memo[mask|bit]
                if n and price+c==self.memo[mask][0]:
                    yield j,mask|bit,n

    def unrank(self,rank):
        if not 0<=rank<self.count:
            raise ValueError("invalid rank")
        seats = [None]*len(self.edges)
        mask = 0
        for x in self.f.names:
            for j,child,n in self.options(mask):
                if rank<n:
                    seats[j],mask = x,child
                    break
                rank -= n
        return self.f.rooms(seats)

    def draw(self,rng):
        return self.unrank(rng.randrange(self.count))

    def marginals(self):
        """Prefix counts and prior occupants by room, packed in disjoint integer lanes."""
        n = len(self.edges)
        width = factorial(n).bit_length()
        lane = (1<<width)-1
        positions,pulls,pairs = Counter(),Counter(),Counter()
        layer = {0:[1]+[0]*(n//4)}
        for i,x in enumerate(self.f.names):
            nxt = {}
            for mask,record in layer.items():
                for j,child,k in self.options(mask):
                    room = 1+j//4
                    h,p = self.f.slots[j]
                    positions[x,p] += k*record[0]
                    if self.f.state[x].points<h:
                        pulls[x] += k*record[0]
                    prior = record[room]
                    while prior:
                        a = ((prior & -prior).bit_length()-1)//width
                        pairs[tuple(sorted((x,self.f.names[a])))] += k*((prior>>(width*a))&lane)
                        prior &= ~(lane<<(width*a))
                    target = nxt.setdefault(child,[0]*len(record))
                    for b,val in enumerate(record):
                        target[b] += val
                    target[room] += record[0]<<(width*i)
            layer = nxt
        assert next(iter(layer.values()))[0]==self.count
        return positions,pulls,pairs


def rows(cap, indices, amount):
    """Bounded compositions and their multinomial coefficients."""
    from math import comb
    def visit(i,left,weight):
        if not left:
            yield tuple(row),weight
        elif i<len(indices) and left<=suffix[i]:
            j = indices[i]
            for q in range(max(0,left-suffix[i+1]),min(left,cap[j])+1):
                row[j] = q
                yield from visit(i+1,left-q,weight*comb(left,q))
            row[j] = 0
    row = [0]*len(cap)
    suffix = [0]*(len(indices)+1)
    for i in reversed(range(len(indices))):
        suffix[i] = suffix[i+1]+cap[indices[i]]
    yield from visit(0,amount,1)


class Profiles:
    def __init__(self,field,budget=None):
        self.f = field
        self.budget = budget or Budget()
        targets = Counter(field.slots)
        self.cap = tuple(targets.values())
        self.columns = [[i for i,s in enumerate(field.slots) if s==d] for d in targets]
        groups = defaultdict(list)
        for x,cost in zip(field.names,field.cost):
            groups[tuple(cost[col[0]] for col in self.columns)].append(x)
        self.groups = list(groups.items())
        self.memo = {}
        self.minimum,self.partitions = self.solve(0,self.cap)
        self.count = self.partitions*prod(map(factorial,self.cap))

    def choices(self,i,cap):
        prices,names = self.groups[i]
        indices = [j for j,c in enumerate(prices) if c is not None and cap[j]]
        for row,w in rows(cap,indices,len(names)):
            rest = tuple(b-q for b,q in zip(cap,row))
            yield row,rest,w,sum(row[j]*prices[j] for j in indices)

    def solve(self,i,cap):
        if cap in self.memo:
            return self.memo[cap]
        self.budget.tick()
        best,n = (0,1) if i==len(self.groups) else (inf,0)
        if i<len(self.groups):
            for _,rest,w,c in self.choices(i,cap):
                price,k = self.solve(i+1,rest)
                if price+c<best:
                    best,n = price+c,0
                if price+c==best:
                    n += w*k
        self.memo[cap] = best,n
        return best,n

    def optimal(self,i,cap):
        for row,rest,w,c in self.choices(i,cap):
            price,k = self.memo[rest]
            if k and price+c==self.memo[cap][0]:
                yield row,rest,w*k

    def draw(self,rng):
        cap = self.cap
        columns = [[] for _ in cap]
        for i,(_,group) in enumerate(self.groups):
            r = rng.randrange(self.memo[cap][1])
            for row,rest,w in self.optimal(i,cap):
                if r<w:
                    cap = rest
                    names = group.copy()
                    rng.shuffle(names)
                    for col,q in zip(columns,row):
                        col.extend(names.pop() for _ in range(q))
                    break
                r -= w
        seats = [None]*len(self.f.names)
        for indices,col in zip(self.columns,columns):
            rng.shuffle(col)
            for j,x in zip(indices,col,strict=True):
                seats[j] = x
        return self.f.rooms(seats)


def sample(state,seed,method='subset',*,constraints=None,limit=65536,seconds=60):
    try:
        if constraints is not None:
            raise Refusal("room restrictions unsupported")
        budget = Budget(limit,seconds)
        field = Field(state)
        if method=='profile':
            plan = Profiles(field,budget)
        elif method in ('subset','tight'):
            plan = Subsets(field,method=='tight',budget)
        else:
            raise ValueError("unknown method")
        rooms = plan.draw(Random(seed))
        if bpdraw.check(state,rooms)!=(plan.minimum,True):
            raise ArithmeticError("invalid reconstruction")
        if monotonic()>=budget.end:
            raise Refusal("time budget",budget.states)
        return dict(status='exact',method=method,rooms=rooms,objective=plan.minimum,
                    labelled=plan.count,canonical=plan.count//field.factor,
                    equivalence=RULE,states=budget.states)
    except Refusal as e:
        return dict(status='refused',reason=str(e),states=e.states)


def odds(state, *, limit=65536, seconds=60):
    """Exact event counts for one uniformly chosen optimal draw, ignoring room labels."""
    try:
        budget = Budget(limit, seconds)
        field = Field(state)
        plan = Subsets(field, tight=True, budget=budget)
        seats, promotions, partners = plan.marginals()
        if monotonic() >= budget.end:
            raise Refusal("time budget", budget.states)

        def canonical_count(mass):
            n, remainder = divmod(mass, field.factor)
            if remainder:
                raise ArithmeticError("Event depends on room numbering")
            return n

        total = canonical_count(plan.count)
        teams = {}
        for x in sorted(state):
            positions = {role: canonical_count(seats[x, i])
                         for i, role in enumerate(bpdraw.POS)}
            same_room = {y: canonical_count(partners[tuple(sorted((x, y)))])
                         for y in sorted(state) if y != x}
            if sum(positions.values()) != total or sum(same_room.values()) != 3 * total:
                raise ArithmeticError("Incorrect seat or room count")
            teams[x] = {"promoted": canonical_count(promotions[x]),
                        "positions": positions, "same_room": same_room}
        return {"status": "exact", "draws": total, "objective": plan.minimum, "teams": teams}
    except Refusal as err:
        return {"status": "refused", "reason": str(err), "states": err.states}
