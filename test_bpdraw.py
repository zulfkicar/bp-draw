import csv
import io
import subprocess
import sys
import unittest
from copy import deepcopy
from itertools import permutations
from pathlib import Path

from bpdraw import Team, advance, assignment, certify, check, pair


def cli(*args, data="", status=0):
    path = Path(__file__).with_name("engine.py")
    run = subprocess.run(
        [sys.executable, "-B", str(path), *args],
        input=data,
        capture_output=True,
        encoding="utf-8",
    )
    if run.returncode != status or (status and run.stdout):
        raise AssertionError((run.returncode, run.stdout, run.stderr))
    return run.stdout


class PairingTests(unittest.TestCase):
    def test_dual_and_forbidden_edges(self):
        cost = [[0, 2], [1, None]]
        owners, u, v = assignment(cost)
        self.assertEqual(owners, [1, 0])  # greedy row 0 must move
        self.assertEqual(certify(cost, owners, u, v), 3)
        u[0] += 1
        with self.assertRaises(ValueError):
            certify(cost, owners, u, v)
        with self.assertRaises(ValueError):
            assignment([[1, None], [2, None]])

    def test_exhaustive(self):
        # Top three need one of D,E,F. D has already been promoted.
        # Independently enumerate every seating with the top room first.
        state = {
            x: Team(p, int(x == "D"), list(map(int, h)))
            for x, p, h in zip(
                "ABCDEFGH",
                [7, 7, 7, 5, 5, 5, 3, 3],
                ["0111", "0111", "1011", "1101", "1110", "0111", "1011", "0111"],
            )
        }

        def value(order):
            return sum(state[x].uses[j % 4] for j, x in enumerate(order))

        legal = [
            order
            for order in permutations(state)
            if set(order[:4]) in (set("ABCE"), set("ABCF"))
        ]
        expected = min(map(value, legal))
        self.assertEqual(len(legal), 1152)
        self.assertEqual(expected, 2)
        for seed in range(5):
            rooms, bound = pair(state, seed)
            self.assertEqual(bound, expected)
            self.assertEqual(check(state, rooms), (expected, True))
            self.assertIn(tuple(rooms[0] + rooms[1]), legal)
        self.assertFalse(check(state, ["ABCD", "EFGH"])[1])
        with self.assertRaises(ValueError):
            check(state, ["ABCG", "DEFH"])

    def test_pull_priority_beats_rotation(self):
        # A/B/C each need one of the first three seats. D needs CO but
        # has a prior pull. E costs one extra use in the upper pool.
        history = ["0111", "1011", "1101", "1110", "0111", "1011", "1101", "1110"]
        state = {
            x: Team(p, int(x == "D"), list(map(int, h)))
            for x, p, h in zip("ABCDEFGH", [8, 8, 8, 6, 6, 4, 4, 4], history)
        }
        self.assertEqual(check(state, ["ABCD", "EFGH"]), (0, False))
        rooms, cost = pair(state)
        self.assertEqual(set(rooms[0]), set("ABCE"))
        self.assertEqual(cost, 2)

    def test_sparse_scores_and_room_order(self):
        state = {i: Team(p) for i, p in enumerate([9, 6, 4, 4, 4, 4, 0, 0])}
        self.assertEqual(check(state, [(4, 5, 6, 7), (0, 1, 2, 3)]), (0, True))
        with self.assertRaises(ValueError):
            check(state, [(0, 1, 2, 6), (3, 4, 5, 7)])
        rooms, _ = pair(state)
        self.assertEqual(sorted(state[x].points for x in rooms[0]), [4, 4, 6, 9])

    def test_points_are_applied_simultaneously(self):
        state = {x: Team(3) for x in "ABCD"}
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            advance(state, ["ABCD"], dict(zip(state, [1, 2, 2, 4])))
        self.assertEqual(state, before)
        advance(state, ["ABCD"], dict(zip(state, [1, 2, 3, 4])))
        self.assertEqual([t.points for t in state.values()], [6, 5, 4, 3])
        self.assertEqual(sum(t.pulls for t in state.values()), 0)

    def test_cli_replay_is_not_legality(self):
        fixture = cli("fixture", "--teams", "20", "--rounds", "4", "--seed", "15")
        pending = cli("pair", "--seed", "15", data=fixture)
        report = list(csv.DictReader(io.StringIO(cli("check", "--seed", "15", data=pending))))
        self.assertEqual(len(report), 5)
        self.assertTrue(all(r["SeedMatch"] == r["PolicyOptimal"] == "True" for r in report))
        other = cli("check", "--seed", "99", data=pending)
        self.assertIn("True,True,False", other)
        cli("pair", data=pending, status=1)
        cli("check", data="Team,Score\nA,0", status=2)

    def test_foreign_draw(self):
        # Round two repeats the seats. Every score tier has size one,
        # so the draw is pool-legal but four repeats are avoidable.
        text = "Team,Round,Room,Position,Rank\n"
        names = ['"A, West"', "B", "C", "D"]
        for i, (x, pos) in enumerate(zip(names, ["OG", "OO", "CG", "CO"]), 1):
            text += f"{x},0,,,\n{x},1,7,{pos},{i}\n{x},2,8,{pos},\n"
        self.assertIn("2,4,0,True,False,False", cli("check", data=text))
        cli("check", data=text.replace("8,OG", "8,OO"), status=1)
        cli("check", data=text.replace("8,OG,", "8,OG,2"), status=1)


if __name__ == "__main__":
    unittest.main()
