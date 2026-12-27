"""Synthetic paired comparisons. No opponent or performance input goes into pair()."""

from itertools import combinations, permutations
from random import Random
from statistics import mean

from bpdraw import Team, advance, check, pair, pools


def local(state, seed):
    """Random eligible pull-ups and groups, then exact positions per quartet."""
    rng = Random(seed)
    ids = sorted(state)
    rng.shuffle(ids)
    ordered = {x: state[x] for x in ids}
    rooms = []
    for _, group in pools(ordered):
        rng.shuffle(group)
        for i in range(0, len(group), 4):

            def cost(room):
                return sum(state[x].uses[p] for p, x in enumerate(room))

            rooms.append(min(permutations(group[i : i + 4]), key=cost))
    return rooms


def experiment(size, seed):
    ids = list(range(size))
    rng = Random(seed)
    strength = [rng.gauss(0, 1) for _ in ids]
    tournaments = {method: {x: Team() for x in ids} for method in ("local", "joint")}
    seen = {method: set() for method in tournaments}
    repeats = dict.fromkeys(tournaments, 0)
    paired = []
    spread = {}
    for n in range(1, 10):
        performance = [s + rng.gauss(0, 1) for s in strength]
        for method, state in tournaments.items():
            if method == "local":
                rooms = local(state, seed + n)
                if n > 1:
                    # Both algorithms see precisely the same pre-round state.
                    _, optimum = pair(state, seed + n)
                    paired.append((check(state, rooms)[0], optimum))
            else:
                rooms, _ = pair(state, seed + n)
            if not check(state, rooms)[1]:
                raise AssertionError("baseline or solver violated pull priority")
            ranks = {}
            for room in rooms:
                for edge in combinations(sorted(room), 2):
                    repeats[method] += edge in seen[method]
                    seen[method].add(edge)
                order = sorted(room, key=performance.__getitem__, reverse=True)
                ranks.update(zip(order, range(1, 5)))
            advance(state, rooms, ranks)
            if n in (4, 9):
                spread[method, n] = sum(max(t.uses) - min(t.uses) > 1 for t in state.values())
    outcomes = {}
    for method, state in tournaments.items():
        outcomes[method] = (
            spread[method, 4],
            spread[method, 9],
            sum(t.pulls >= 2 for t in state.values()),
            max(t.pulls for t in state.values()),
            repeats[method],
        )
    return paired, outcomes


if __name__ == "__main__":
    print("teams local_cost joint_cost wins ties losses  (matched rounds 2-9)")
    for size in (20, 32, 64, 128):
        runs = [experiment(size, seed) for seed in (11, 37, 83)]
        pairs = [case for cases, _ in runs for case in cases]
        print(
            size,
            sum(a for a, b in pairs),
            sum(b for a, b in pairs),
            sum(a > b for a, b in pairs),
            sum(a == b for a, b in pairs),
            sum(a < b for a, b in pairs),
        )
        print("  closed loop: uneven4 uneven9 pulled2+ maxpull rematches")
        for method in ("local", "joint"):
            columns = zip(*(outcomes[method] for _, outcomes in runs))
            print(" ", method, *(f"{mean(c):.2f}" for c in columns))
