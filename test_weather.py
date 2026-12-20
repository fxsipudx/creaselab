import importlib.util
import unittest
from datetime import datetime, timedelta, timezone

from weather_data import prior, sunset_offset

if importlib.util.find_spec("catboost"):
    from weather_study import DESIGNS, features


class WeatherTest(unittest.TestCase):
    def test_cutoff_and_stale_reports(self):
        start = datetime(2024, 4, 1, 14, tzinfo=timezone.utc)
        series = [
            (start - timedelta(minutes=n), (30, 20, 5, 19, 73))
            for n in (121, 120, 30, 29, -60)
        ]
        self.assertEqual(prior(series, start)["time"], series[2][0].isoformat())
        self.assertEqual(prior(series[:2], start)["spread"], 10)
        self.assertIsNone(prior(series[:1], start))
        self.assertIsNone(prior(series[3:], start))

    def test_solar_offset_utc(self):
        day = datetime(2024, 4, 1, 10, tzinfo=timezone.utc)
        self.assertLess(sunset_offset(day, 19, 73), -2)
        self.assertGreater(sunset_offset(day + timedelta(hours=4), 19, 73), 0)

    @unittest.skipUnless(
        importlib.util.find_spec("catboost"), "optional CatBoost study"
    )
    def test_actual_weather_not_in_control(self):
        row = ("m", 2024, {"bowler_X": 1, "innings_over_2_9": 1}, "bat", 4, 3, 7, 2)
        obs = dict(temp=30, spread=4, wind=5)
        match = dict(obs=obs, fake=dict(obs), sunset=1)
        before, chase, style = features(row, match, {"X": "spin"})
        self.assertTrue(chase)
        self.assertEqual(style, "spin")
        obs["spread"] = 11
        after = features(row[:-1] + (3,), match, {"X": "spin"})[0]
        changes = {k for k in before if before[k] != after[k]}
        self.assertTrue(changes)
        groups = {k.partition(":")[0] for k in changes}
        self.assertEqual(groups, {"thermal", "wind"})
        for name in ("base", "style", "time", "control"):
            self.assertFalse(groups & DESIGNS[name])
        self.assertTrue(groups <= DESIGNS["weather"])
