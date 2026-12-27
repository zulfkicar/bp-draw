"""British Parliamentary preliminary rounds. Rooms are tuples in POS order."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from random import Random

POS = ("OG", "OO", "CG", "CO")


@dataclass
class Team:
    points: int = 0
    pulls: int = 0
    uses: list[int] = field(default_factory=lambda: [0] * 4)


def tier(team):
    return -team.points, team.pulls


def pools(state):
    """Descending score slices; split only ties at a promotion boundary."""
    order = sorted(state, key=lambda name: tier(state[name]))
    start = 0
    while start < len(order):
        level = state[order[start]].points
        end = start
        while end < len(order) and state[order[end]].points == level:
            end += 1
        end += (-end) % 4
        yield level, order[start:end]
        start = end


def assignment(cost):
    """Shortest augmenting paths for square integer costs; None forbids an edge.

    Matched edges stay tight under row/column potentials u,v. Column 0
    temporarily holds the new row. slack[j] is the least reduced cost
    from the alternating tree to an unreached column j.
    """
    n = len(cost)
    u, v = [0] * (n + 1), [0] * (n + 1)
    owner = [0] * (n + 1)
    for row in range(1, n + 1):
        owner[0] = row
        j = 0
        parent = [0] * (n + 1)
        slack = [float("inf")] * (n + 1)
        reached = set()
        while owner[j]:
            reached.add(j)
            i = owner[j]
            delta = float("inf")
            for k, c in enumerate(cost[i - 1], 1):
                if k in reached:
                    continue
                if c is not None and c - u[i] - v[k] < slack[k]:
                    slack[k], parent[k] = c - u[i] - v[k], j
                if slack[k] < delta:
                    delta, next_j = slack[k], k
            if delta == float("inf"):
                raise ValueError("no complete matching")
            for k in range(n + 1):
                if k in reached:
                    u[owner[k]] += delta
                    v[k] -= delta
                else:
                    slack[k] -= delta
            j = next_j
        while j:
            owner[j] = owner[parent[j]]
            j = parent[j]
    return [i - 1 for i in owner[1:]], u[1:], v[1:]


def certify(cost, owners, u, v):
    """Check the witness, without invoking the optimiser. Return a tight bound."""
    n = len(cost)
    if sorted(owners) != list(range(n)) or len(u) != n or len(v) != n:
        raise ValueError("invalid matching or potentials")
    for i, row in enumerate(cost):
        for j, c in enumerate(row):
            if c is not None and u[i] + v[j] > c:
                raise ValueError("dual bound violated")
    for j, i in enumerate(owners):
        if cost[i][j] != u[i] + v[j]:
            raise ValueError("forbidden or non-tight edge")
    return sum(u) + sum(v)


def pair(state, seed=0):
    """Return (rooms, certified minimum position cost) for the current state."""
    if not state or len(state) % 4:
        raise ValueError("need a positive multiple of four teams")
    rng = Random(seed)
    names = sorted(state)
    rng.shuffle(names)
    # A tier can straddle a pool boundary. Allow either side; the number
    # of seats forces the correct split. No opponent data enters the cost.
    eligible = defaultdict(set)
    slots = []
    for level, members in pools(state):
        for name in members:
            eligible[tier(state[name])].add(level)
        for _ in range(len(members) // 4):
            slots.extend((level, p) for p in range(4))
    columns = list(enumerate(slots))
    rng.shuffle(columns)
    cost = []
    for name in names:
        t = state[name]
        allowed = eligible[tier(t)]
        cost.append([t.uses[p] if level in allowed else None for _, (level, p) in columns])
    owners, u, v = assignment(cost)
    minimum = certify(cost, owners, u, v)
    seats = [None] * len(names)
    for (j, _), i in zip(columns, owners):
        seats[j] = names[i]
    return [tuple(seats[i : i + 4]) for i in range(0, len(seats), 4)], minimum


def check(state, rooms):
    """Independent score-cut audit. Return cost and least-promotion policy flag."""
    flat = [name for room in rooms for name in room]
    if any(len(r) != 4 for r in rooms) or sorted(flat) != sorted(state):
        raise ValueError("each team must sit exactly once in complete rooms")
    # Every adjusted pool has at most three promoted teams, so even its
    # weakest room must contain a team on the original pool score.
    actual = defaultdict(list)
    total = 0
    for room in rooms:
        level = max(state[name].points for name in room)
        actual[level].extend(room)
        total += sum(state[name].uses[p] for p, name in enumerate(room))
    remaining = Counter(t.points for t in state.values())
    priority = True
    for level in sorted(actual, reverse=True):
        members = actual[level]
        if level != max(remaining) or len(members) != 4 * ((remaining[level] + 3) // 4):
            raise ValueError(f"wrong pool size or level at {level} points")
        chosen = set(members)
        for name in members:
            t = state[name]
            remaining[t.points] -= 1
            if not remaining[t.points]:
                del remaining[t.points]
        if remaining and min(state[x].points for x in members) < max(remaining):
            raise ValueError(f"skipped a higher score when filling pool {level}")
        if remaining:
            cutoff = max(remaining)
            promoted = [state[x].pulls for x in chosen if state[x].points == cutoff]
            left = [
                t.pulls for x, t in state.items() if t.points == cutoff and x not in chosen
            ]
            if promoted and max(promoted) > min(left):
                priority = False
    return total, priority


def advance(state, rooms, ranks):
    """Validate first, then apply a complete round. ranks maps team to place."""
    check(state, rooms)
    if set(ranks) != set(state) or any(
        sorted(ranks[x] for x in r) != [1, 2, 3, 4] for r in rooms
    ):
        raise ValueError("each room needs ranks 1, 2, 3, 4 exactly once")
    for room in rooms:
        level = max(state[x].points for x in room)
        for p, name in enumerate(room):
            t = state[name]
            t.pulls += t.points < level
            t.uses[p] += 1
            t.points += 4 - ranks[name]
