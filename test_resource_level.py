import unittest
from datetime import date, timedelta

from resource_level import levels, rmse
from test_resource import match


def fixture(start, score, end=None):
    m = match()
    m["info"].update(dates=[start, end or start], outcome={"winner": "X"})
    m["innings"][1]["target"]["runs"] = score + 1
    return m


class LevelTest(unittest.TestCase):
    def test_end_of_day_cutoff_and_exclusions(self):
        games = [
            fixture("2017-01-01", 200, "2017-01-03"),
            fixture("2017-01-02", 180),
            fixture("2017-01-02", 140),
            fixture("2017-01-03", 250),
            fixture("2017-01-03", 120),
            fixture("2017-01-04", 90),
        ]
        games[2]["info"]["outcome"] = {}
        games[3]["info"]["outcome"]["method"] = "D/L"
        games[4]["innings"][1]["target"]["overs"] = 15
        values = dict(levels(enumerate(games)))
        self.assertEqual(values[2], (160, None))
        self.assertEqual(values[3], (180, "2017-01-02"))
        self.assertEqual(values[5], (190, "2017-01-03"))

    def test_window_drops_oldest_completed_score(self):
        games = [
            (i, fixture((date(2017, 1, 1) + timedelta(days=i)).isoformat(), 100 + i))
            for i in range(102)
        ]
        self.assertEqual(dict(levels(games))[101][0], 150.5)

    def test_equal_match_weight_not_checkpoint_weight(self):
        rows = [dict(id=i, actual=0, base=i, scaled=0) for i in (0, 0, 0, 2)]
        self.assertAlmostEqual(rmse(rows)["base"], 2**0.5)
