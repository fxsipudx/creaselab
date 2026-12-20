import unittest
from math import log

from metrics import evaluate


class ScoreTests(unittest.TestCase):
    def test_known_forecasts(self):
        rows = [dict(date=f"202{i}-04-01", y=i,
                     probs=dict(team=.5, coin=.5, elo=.25+.5*i)) for i in range(2)]
        scores = evaluate(rows)["models"]
        self.assertAlmostEqual(scores["elo"]["log_loss"], -log(.75))
        self.assertEqual(scores["elo"]["brier"], .0625)
        self.assertEqual(scores["coin"]["accuracy"], .5)
        key = "log_loss_difference_vs_coin"
        self.assertLess(scores["elo"][key]["ci95"][1], 0)
        self.assertIsNone(evaluate(rows[:1])["models"]["elo"][key]["ci95"])
