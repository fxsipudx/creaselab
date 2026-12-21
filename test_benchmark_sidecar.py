import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import benchmark_sidecar as pilot
import ledger


class PilotTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.key = (root / "ledger", "bbl", "synthetic")
        self.directory = ledger.folder(*self.key)
        self.side = root / "quotes/bbl/synthetic"
        self.args = (self.directory, self.side, "break")
        self.now = datetime.now(timezone.utc) - timedelta(seconds=10)
        self.t = lambda s: (self.now + timedelta(seconds=s)).isoformat()
        issue = dict(
            id="synthetic",
            league="bbl",
            point="break",
            model="scoreboard-v1",
            issued=self.t(-2),
            team="A",
            p=0.6,
            input=dict(
                teams=["A", "B"],
                start=self.t(-100),
                cutoff=self.t(-3),
                state=dict(first="A", point="break"),
            ),
        )
        ledger.append(self.directory / "break.jsonl", issue)
        self.book = dict(
            team="B",
            provider="test",
            market_id="1",
            rules=pilot.RULES,
            source="test",
            ball_settled_utc=self.t(-4),
            quote_utc=self.t(-1),
            bid=0.3,
            ask=0.4,
            bid_size=10,
            ask_size=5,
        )

    def capture(self):
        with patch("benchmark_sidecar.datetime", wraps=datetime) as clock:
            clock.now.return_value = self.now
            return pilot.capture(*self.args, self.book)

    def test_window_and_settlement(self):
        row = self.capture()
        self.assertAlmostEqual(row["p_first"], 0.65)
        with self.assertRaises(FileExistsError):
            self.capture()
        pilot.confirm(*self.args, self.t(1), "feed")
        ledger.settle(*self.key, "A", "result")
        audit = pilot.audit(self.directory, self.side)
        self.assertEqual(audit["paired"], 1)
        self.assertGreater(audit["model_minus_market"], 0)
        path = self.side / "break.jsonl"
        path.write_bytes(path.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            pilot.audit(self.directory, self.side)

    def test_late_capture_cannot_be_replaced(self):
        self.capture()
        self.assertFalse(pilot.confirm(*self.args, self.t(0), "feed")["in_window"])
        with self.assertRaises(FileExistsError):
            pilot.confirm(*self.args, self.t(2), "feed")
        ledger.settle(*self.key, "B", "result")
        self.assertEqual(
            pilot.audit(self.directory, self.side)["points"]["break"], "outside_window"
        )

    def test_bad_rules_prices_and_times(self):
        for change in [
            dict(rules=dict(pilot.RULES, dls=1)),
            dict(bid=True),
            dict(ask_size=0),
            dict(ask=0.2),
            dict(quote_utc=self.t(-2)),
            dict(quote_utc=self.t(10)),
            dict(quote_utc="2026-01-01"),
            dict(team="C"),
        ]:
            with self.assertRaises(ValueError):
                pilot.validate(
                    json.loads((self.directory / "break.jsonl").read_bytes()),
                    dict(self.book, **change),
                    self.now,
                )

    def test_void_and_missing(self):
        ledger.settle(*self.key, "void", "result")
        report = pilot.audit(self.directory, self.side)
        self.assertEqual(report["points"]["break"], "missing")
        self.assertIsNone(report["model_minus_market"])
        with self.assertRaises(ValueError):
            self.capture()

    def test_new_year(self):
        self.assertEqual(ledger.stamp("2027-01-01T18:15:00+11:00").year, 2027)
        self.assertEqual(ledger.stamp("2027-01-01T09:00:00+11:00").year, 2026)
