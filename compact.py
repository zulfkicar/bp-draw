"""An exact transportation solver for BP Draw.

One supplier per interchangeable team profile, one destination per
(pool, position). Each flow unit is a real team. No penalty constants.
"""

from collections import defaultdict
from heapq import heappop, heappush
from random import Random

from bpdraw import check, pools, tier


class Edge:
    __slots__ = "to", "capacity", "price", "back"

    def __init__(self, to, capacity, price):
        self.to, self.capacity, self.price = to, capacity, price


def connect(graph, start, end, capacity, price):
    edge = Edge(end, capacity, price)
    edge.back = Edge(start, 0, -price)
    edge.back.back = edge
    graph[start].append(edge)
    graph[end].append(edge.back)
    return edge


def transport(graph, amount):
    """Min-cost integral flow from 0 to last vertex; check a residual certificate."""
    sink = len(graph) - 1
    potentials = [0] * len(graph)
    cost = paths = 0
    while amount:
        distance = [float("inf")] * len(graph)
        distance[0] = 0
        previous = [None] * len(graph)
        queue = [(0, 0)]
        while queue:
            d, i = heappop(queue)
            if d != distance[i]:
                continue
            if i == sink:
                break
            for edge in graph[i]:
                if not edge.capacity:
                    continue
                j = edge.to
                alt = d + potentials[i] - potentials[j] + edge.price
                if alt < distance[j]:
                    distance[j] = alt
                    previous[j] = edge
                    heappush(queue, (alt, j))
        if previous[sink] is None:
            raise ValueError("no feasible flow")
        # Clamp unsettled distances at the shortest sink distance, including
        # unreachable vertices, so every residual edge stays nonnegative.
        for i in range(len(graph)):
            potentials[i] += min(distance[i], distance[sink])
        path, j, units = [], sink, amount
        while j:
            edge = previous[j]
            path.append(edge)
            units = min(units, edge.capacity)
            j = edge.back.to
        for edge in path:
            edge.capacity -= units
            edge.back.capacity += units
            cost += units * edge.price
        paths += 1
        amount -= units

    # No negative residual cycle can improve this fixed-volume flow.
    for i, edges in enumerate(graph):
        for edge in edges:
            if edge.capacity and edge.price + potentials[i] < potentials[edge.to]:
                raise ArithmeticError("negative reduced cost")
    return cost, paths


def pair(state, seed=0, stats=None):
    if not state or len(state) % 4:
        raise ValueError("need a positive multiple of four teams")
    rng = Random(seed)
    allowed = defaultdict(list)
    groups = list(pools(state))
    targets = {}
    for level, names in groups:
        for position in range(4):
            targets[level, position] = len(names) // 4
        for t in sorted({tier(state[name]) for name in names}):
            allowed[t].append(level)

    # Team names and standings within an eligible tier play no part in costs.
    profiles = defaultdict(list)
    for name in sorted(state):
        team = state[name]
        profiles[tuple(allowed[tier(team)]), tuple(team.uses)].append(name)
    supply, demand = list(profiles), list(targets)
    rng.shuffle(supply)
    rng.shuffle(demand)
    nodes = {d: 1 + len(supply) + j for j, d in enumerate(demand)}
    graph = [[] for _ in range(2 + len(supply) + len(demand))]
    routes = defaultdict(list)
    for i, profile in enumerate(supply, 1):
        levels, uses = profile
        count = len(profiles[profile])
        connect(graph, 0, i, count, 0)
        for level in levels:
            for p, price in enumerate(uses):
                key = (level, p)
                edge = connect(graph, i, nodes[key], count, price)
                routes[profile].append((key, edge))
    for dest in demand:
        connect(graph, nodes[dest], len(graph) - 1, targets[dest], 0)
    minimum, paths = transport(graph, len(state))

    assigned = defaultdict(list)
    for profile in supply:
        names = profiles[profile]
        rng.shuffle(names)
        for key, edge in routes[profile]:
            assigned[key].extend(names.pop() for _ in range(edge.back.capacity))
    rooms = []
    for level, _ in groups:
        positions = [assigned[level, p] for p in range(4)]
        for column in positions:
            rng.shuffle(column)
        rooms.extend(zip(*positions, strict=True))
    if check(state, rooms) != (minimum, True):
        raise ArithmeticError("failed reconstruction")
    if stats is not None:
        stats.update(
            profiles=len(supply),
            targets=len(demand),
            paths=paths,
            routes=sum(map(len, routes.values())),
        )
    return rooms, minimum
