import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from compile_tactics import annual, compile_day
from csk_2018 import align, summary
from scoreboard_artifact import canonical, sha
from tactical_artifact import evidence_from, load_bundle, probabilities
from tactical_choice import forecast
from tactical_stats import evidence
from test_over import match


def game(day):
    m = match(day)
    m["info"].update(
        event=dict(name="Indian Premier League"),
        teams=["A", "B"],
        season=day[:4],
        overs=20,
        balls_per_over=6,
        outcome=dict(winner="A"),
    )
    inn = m["innings"][0]
    inn.update(team="A", target=dict(runs=120, overs=20))
    for i, o in enumerate(inn["overs"]):
        o["over"] = i
    m["innings"] = [dict(team="B", overs=[]), inn]
    return m


class PortableTest(unittest.TestCase):
    def test_pinned_daily_bundle(self):
        day = "2018-04-12"
        games = [
            ("old", game("2017-04-15")),
            ("earlier", game("2018-04-11")),
            ("same", game(day)),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "ipl.zip"
            with zipfile.ZipFile(archive, "w") as z:
                for mid, m in games:
                    z.writestr(mid + ".json", json.dumps(m))
            path = Path(tmp) / "tactics.json"
            b = compile_day(
                games, "ipl", day, sha(archive.read_bytes()), annual(games, 2018)
            )
            raw = canonical(b)
            path.write_bytes(raw)
            loaded = load_bundle(path, sha(raw), "ipl", day)
            self.assertEqual(loaded["through"], "2018-04-11")
            self.assertEqual(loaded["training_through"], "2017-04-15")
            data = dict(
                league="ipl",
                date=day,
                score=36,
                wickets=0,
                target=120,
                completed=6,
                surge="none",
            )
            actual = evidence_from(loaded, data)
            self.assertEqual(actual, evidence(data, archive))
            self.assertEqual(actual["overall"]["matches"], 2)
            prefix = [o["deliveries"] for o in games[-1][1]["innings"][1]["overs"][:6]]
            expected = forecast("ipl", day, 36, 0, 120, prefix, archive=archive)[
                "probabilities"
            ]
            live = probabilities(loaded, 36, 0, prefix)
            for key in expected:
                self.assertAlmostEqual(expected[key], live[key], places=13)
            code = """import sys,json,tactical_artifact as t
b=t.load_bundle(*sys.argv[1:])
print(json.dumps(t.probabilities(b,36,0,json.load(sys.stdin))))"""
            out = subprocess.check_output(
                [sys.executable, "-S", "-c", code, path, sha(raw), "ipl", day],
                input=json.dumps(prefix).encode(),
            )
            self.assertEqual(json.loads(out), live)
            with self.assertRaises(ValueError):
                load_bundle(path, sha(raw), "ipl", "2018-04-13")
            with self.assertRaises(ValueError):
                probabilities(loaded, 37, 0, prefix)
            path.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                load_bundle(path, sha(raw), "ipl", day)
            for update in (
                dict(scale=[0] * 17),
                dict(through=day),
                dict(code={}),
                dict(beta=[True] * 17),
            ):
                bad = canonical(dict(b, **update))
                path.write_bytes(bad)
                with self.assertRaises(ValueError):
                    load_bundle(path, sha(bad), "ipl", day)

    def test_named_miss_and_new_bowler_are_distinct(self):
        rows = [
            dict(id="1", team=team, rotation_loss=1, **align(p, k))
            for team, p, k in [
                ("A", [0.6, 0.3, 0.1], 1),
                ("A", [0.5, 0.3, 0.2], 1),
                ("B", [0.4, 0.6], 1),
            ]
        ]
        result = summary(rows)
        self.assertEqual(result["hit"], 1)
        self.assertEqual(result["named"], 0)
        self.assertEqual(result["hit_avg"], 0.5)
