import math
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from ledger import issue, settle
from scoreboard import checkpoints, compare, replay, scores
from test_resource import ball, match


class ScoreboardTest(unittest.TestCase):
    def test_prefix_survives_reduction_and_abandonment(self):
        m = match()
        first, second = m["innings"]
        second["overs"] = [{"over": 0, "deliveries": [ball() for _ in range(36)]}]
        before = list(checkpoints(m))
        self.assertEqual((before[0]["score"], before[0]["wickets"]), (2, 1))
        self.assertEqual(before[-1]["point"], "chase6")
        second["target"] = {"runs": 1, "overs": 7}
        m["info"]["outcome"] = {"method": "D/L", "winner": "Y"}
        second["overs"][0]["deliveries"].append(ball(6))
        self.assertEqual(before, list(checkpoints(m)))
        m["innings"] = [first]
        first["overs"] = first["overs"][:6]
        self.assertEqual(list(checkpoints(m)), before[:1])

    def test_all_out_and_decided_chase(self):
        m = match()
        first, second = m["innings"]
        first["overs"] = [{"deliveries": [ball(kind="bowled") for _ in range(10)]}]
        second["overs"] = [{"deliveries": [ball() for _ in range(35)] + [ball(1)]}]
        self.assertEqual([r["point"] for r in checkpoints(m)], ["break"])

    def test_prior_year_only(self):
        matches = []
        for year, winner in [(2016, "X"), (2017, "Y"), (2018, "X"), (2018, "Y")]:
            m = match()
            m["info"].update(dates=[f"{year}-03-01"], outcome={"winner": winner})
            matches.append((str(len(matches)), m))
        before = replay(matches)[0]
        matches[2][1]["info"]["outcome"] = {"winner": "Y"}
        matches[2][1]["innings"][0]["overs"][-1]["deliveries"][-1] = ball(6)
        after = replay(matches)[0]
        self.assertEqual(
            [r["p"] for r in before if r["id"] == "3"],
            [r["p"] for r in after if r["id"] == "3"],
        )
        self.assertEqual({r["through"] for r in after}, {"2017-03-01"})

    def test_equal_match_weight_and_pairing(self):
        rows = [
            dict(
                year=2024,
                id=mid,
                state=dict(point=point),
                first="A",
                y=1,
                p=p,
                adjusted=False,
            )
            for mid, point, p in [
                ("a", "first6", 0.8),
                ("a", "break", 0.8),
                ("b", "first6", 0.2),
            ]
        ]
        self.assertAlmostEqual(scores(rows)["log_loss"], -math.log(0.4))
        self.assertFalse(compare(rows, rows)["meets_margin"])
        with self.assertRaises(ValueError):
            compare(rows, rows[1:])

    def test_ledger_refuses_duplicate_and_closed_entries(self):
        with tempfile.TemporaryDirectory() as d:
            key = (Path(d), "ipl", "fixture")
            now = datetime.now(timezone.utc)
            request = dict(
                teams=["X", "Y"],
                source="manual",
                start=(now + timedelta(hours=1)).isoformat(),
                cutoff=now.isoformat(),
                state=None,
            )
            issue(*key, request)
            path = Path(d) / "ipl/fixture/pre.jsonl"
            raw = path.read_bytes()
            with self.assertRaises(ValueError):
                issue(*key, request)
            with self.assertRaises(ValueError):
                settle(*key, "X", "result")
            with patch("ledger.datetime", wraps=datetime) as clock:
                clock.now.return_value = now + timedelta(hours=6)
                settle(*key, "X", "result")
                with self.assertRaises(ValueError):
                    issue(*key, request)
                with self.assertRaises(ValueError):
                    issue(Path(d), "ipl", "late", request)
            self.assertEqual(path.read_bytes(), raw)
