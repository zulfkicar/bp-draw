"""A different process and empty directory: no import of source-tree modules."""

import csv
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from bundle import MODULES, build


class Transport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.d = Path(tmp.name)
        cls.engine = cls.d / "bpdraw.pyz"
        build(cls.engine)

    def call(self, *args, data="", expected=0):
        out = subprocess.run(
            [sys.executable, "-I", str(self.engine), *args],
            cwd=self.d,
            input=data,
            encoding="utf8",
            capture_output=True,
            timeout=20,
        )
        self.assertEqual(out.returncode, expected, out.stderr)
        self.assertEqual(bool(out.stderr), expected != 0)
        return out.stdout

    def test_interface(self):
        with ZipFile(self.engine) as z:
            self.assertEqual(z.namelist(), [*MODULES, "__main__.py"])
        for solver in ("hungarian", "compact"):
            flags = ["--solver", solver, "--seed", "422"]
            data = self.call("fixture", "--teams", "32", "--rounds", "7", *flags)
            draft = self.call("pair", *flags, data="\ufeff" + data)
            report = list(
                csv.DictReader(
                    io.StringIO(self.call("check", "--strict", *flags, data=draft))
                )
            )
            self.assertEqual(len(report), 8)
            self.assertTrue(all(r["SeedMatch"] == "True" for r in report))
            alt = self.call("check", "--strict", "--seed", "731", data=draft)
            self.assertIn("True,True,False", alt)
            self.assertEqual(self.call("pair", data=draft, expected=1), "")
            rows = list(
                csv.DictReader(
                    io.StringIO(self.call("check", "--details", *flags, data=draft))
                )
            )
            self.assertEqual(len(rows), 32 * 8)
            for row in report:
                actual = sum(int(t["Cost"]) for t in rows if t["Round"] == row["Round"])
                self.assertEqual(actual, int(row["Cost"]))

    def test_lottery_in_standalone_engine(self):
        sample = Path(__file__).with_name("example.csv").read_text(encoding="utf8")
        for method in ("tight", "subset", "profile"):
            args = ["sample", "--seed", "7", "--method", method]
            result = json.loads(self.call(*args, "--format", "json", data=sample))
            self.assertEqual((result["canonical"], result["objective"]), (64, 0))
            draw = self.call(*args, data="\ufeff" + sample)
            self.assertEqual(draw, self.call(*args, data=sample))
            rows = list(csv.DictReader(io.StringIO(draw)))
            self.assertEqual([t for room in result["rooms"] for t in room],
                             [r["Team"] for r in rows if r["Round"]=="2"])
            rounds = list(csv.DictReader(io.StringIO(self.call("check", "--strict", data=draw))))
            self.assertEqual(rounds[-1]["PolicyOptimal"], "True")
            self.assertEqual(self.call(*args, data=draw, expected=1), "")

    def test_odds_in_zipapp(self):
        history = Path(__file__).with_name("tie.csv").read_text(encoding="utf8")
        data = json.loads(self.call("odds", data=history))
        self.assertEqual(data["draws"], 10)
        self.assertEqual(data["teams"]["T00"]["promoted"], 4)
        self.assertEqual(data["teams"]["T02"]["promoted"], 6)

    def test_no_partial_csv_on_refusal(self):
        roster = self.call("fixture", "--teams", "20", "--rounds", "0")
        self.assertEqual(self.call("sample", data=roster, expected=2), "")
        small = self.call("fixture", "--teams", "8", "--rounds", "1")
        self.assertEqual(self.call("sample", "--limit", "2", data=small, expected=2), "")
        done = self.call("fixture", "--teams", "8", "--rounds", "9")
        self.assertEqual(self.call("sample", data=done, expected=1), "")

    def test_round_one_and_non_ascii_teams(self):
        teams = ["ٹیم " + str(i) for i in range(8)]
        roster = "Team,Round,Room,Position,Rank\n" + "".join(t + ",0,,,\n" for t in teams)
        output = self.call("sample", "--method", "profile", "--format", "json", data=roster)
        result = json.loads(output)
        self.assertEqual((result["labelled"], result["canonical"]), (40320, 20160))
        self.assertEqual(sorted(t for room in result["rooms"] for t in room), sorted(teams))

    def test_errors(self):
        bad = "Team,Round,Room,Position,Rank\nABC,0,,,\n"
        self.assertEqual(self.call("check", data=bad, expected=2), "")
        valid = "Team,Round,Room,Position,Rank\n"
        for i, p in enumerate(["OG", "OO", "CG", "CO"], 1):
            valid += f"ٹیم{i},0,,,\nٹیم{i},1,1,{p},{i}\nٹیم{i},2,8,{p},\n"
        first = self.call("check", data=valid)
        self.assertIn("2,4,0,True,False", first)
        self.assertEqual(first, self.call("check", "--strict", data=valid, expected=1))
        self.assertEqual(
            self.call("check", data=valid.replace(",8,OG", ",8,OO"), expected=1), ""
        )


if __name__ == "__main__":
    unittest.main()
