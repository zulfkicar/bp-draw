"""Agreement on objectives, not on the identities of tied teams."""

import random
import unittest

import bpdraw
import compact


class CompactTests(unittest.TestCase):
    def test_history(self):
        for n in [4, 8, 12, 16, 20, 32, 48, 64]:
            state = {f"T{i}": bpdraw.Team() for i in range(n)}
            rng = random.Random(n)
            for r in range(9):
                rooms, cost = compact.pair(state, r)
                self.assertEqual(bpdraw.check(state, rooms), (cost, True))
                self.assertEqual(cost, bpdraw.pair(state, r + 7)[1])
                self.assertEqual(
                    (rooms, cost), compact.pair(dict(reversed(list(state.items()))), r)
                )
                ranks = {
                    x: k for room in rooms for x, k in zip(room, rng.sample(range(1, 5), 4))
                }
                bpdraw.advance(state, rooms, ranks)

    def test_scarce_levels_and_ties(self):
        rng = random.Random(612)
        for i in range(120):
            state = {}
            for name in range(rng.choice([4, 8, 12, 16, 20, 24, 28, 32])):
                team = bpdraw.Team(rng.randrange(24), rng.randrange(4))
                for j in range(8):
                    team.uses[rng.randrange(4)] += 1
                state[name] = team
            rooms, cost = compact.pair(state, i)
            self.assertEqual(cost, bpdraw.pair(state, i)[1])
            self.assertEqual(bpdraw.check(state, rooms), (cost, True))

    def test_opening_reduces_to_four_arcs(self):
        stats = {}
        game = {str(i): bpdraw.Team() for i in range(4096)}
        rooms, cost = compact.pair(game, 71, stats)
        self.assertEqual((len(rooms), cost), (1024, 0))
        self.assertEqual(stats, dict(profiles=1, targets=4, paths=4, routes=4))
        self.assertNotEqual(rooms, compact.pair(game, 123)[0])

    def test_disallowed_partial_field(self):
        for n in (0, 3, 6, 9):
            with self.assertRaises(ValueError):
                compact.pair({str(i): bpdraw.Team() for i in range(n)})


if __name__ == "__main__":
    unittest.main()
