import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from companion import record
from companion.feed import balls, checkpoint, snapshot

NOW = datetime.now(timezone.utc)
REAL = json.loads(record.lite.DATA.read_text().removeprefix("var LIVE=").rstrip().rstrip(";"))["bbl"]


def event(state="in", one=None, two=None, score="", summary="", winner=None, start=None):
    def line(period, x):
        return dict(period=period, isBatting=True, description="", **x)

    a = dict(team=dict(displayName="A"), score="", linescores=[], winner=winner == "A")
    b = dict(team=dict(displayName="B"), score=score, linescores=[], winner=winner == "B")
    if one:
        a["linescores"].append(line(1, one))
        b["linescores"].append(dict(period=1, isBatting=False, runs=0, wickets=0, overs=0))
    if two:
        b["linescores"].append(line(2, two))
    return dict(
        id="1",
        date=(start or NOW - timedelta(hours=1)).isoformat(),
        competitions=[
            dict(competitors=[a, b], status=dict(summary=summary, type=dict(state=state)))
        ],
    )


def at(runs, wickets, overs):
    return dict(runs=runs, wickets=wickets, overs=overs)


class Feed(unittest.TestCase):
    def test_overs(self):
        self.assertEqual([balls(x) for x in (0, 6, 5.5, "19.5", 6.0, 20)], [0, 36, 35, 119, 36, 120])
        with self.assertRaises(ValueError):
            balls("6.7")

    def test_states(self):
        s = snapshot(event(one=at(40, 1, 5.4)))
        self.assertEqual((s.phase, s.innings, s.batting, s.legal, s.target), ("live", 1, "A", 34, None))
        s = snapshot(event(one=at(149, 10, 19.5)))
        self.assertEqual((s.phase, s.batting, s.target, s.legal), ("break", "B", 150, 0))
        s = snapshot(event(one=at(149, 10, 19.5), two=at(61, 2, 6), score="61/2 (6/20 ov, target 150)"))
        self.assertEqual((s.phase, s.innings, s.batting, s.first, s.legal, s.target), ("live", 2, "B", "A", 36, 150))

    def test_shortened_or_revised_is_unsupported(self):
        for kw in (
            dict(two=at(10, 0, 2), score="10/0 (2/12 ov, target 150)"),
            dict(two=at(10, 0, 2), score="10/0 (2/20 ov, target 131)"),
            dict(two=at(10, 0, 2), summary="B need 90 runs (DLS method)"),
        ):
            self.assertEqual(snapshot(event(one=at(149, 6, 20), **kw)).phase, "unsupported")

    def test_checkpoint_needs_the_over_seen_in_progress(self):
        before, now = snapshot(event(one=at(40, 1, 5.4))), snapshot(event(one=at(44, 1, 6)))
        self.assertEqual(checkpoint(before, now), "first6")
        self.assertIsNone(checkpoint(None, now))
        self.assertIsNone(checkpoint(now, now))
        self.assertIsNone(checkpoint(snapshot(event(one=at(9, 1, 1.4))), now))
        self.assertIsNone(checkpoint(before, snapshot(event(one=at(44, 1, 6.1)))))
        rest = snapshot(event(one=at(149, 10, 19.5)))
        self.assertEqual(checkpoint(before, rest), "break")
        self.assertIsNone(checkpoint(rest, rest))

    def test_whole_match_reaches_the_ledger_once_each(self):
        polls = [
            event(one=at(40, 1, 5.4)), event(one=at(44, 1, 6)), event(one=at(46, 1, 6)),
            event(one=at(150, 5, 19.5)), event(one=at(151, 5, 20)),
            event(one=at(151, 5, 20), two=at(20, 0, 5.5), score="(5.5/20 ov, target 152)"),
            event(one=at(151, 5, 20), two=at(21, 0, 6), score="(6/20 ov, target 152)"),
            event("post", one=at(151, 5, 20), two=at(152, 0, 18), winner="B"),
        ]
        pin = ("artifact", "pin")
        fake = mock.Mock(archive_hash="x", through="2026-01-01", artifact_hash="pin")
        fake.predict.return_value = 0.4
        with tempfile.TemporaryDirectory() as d, mock.patch.object(
            record, "scoreboard_v1", return_value=pin
        ), mock.patch("ledger.load_artifact", return_value=fake), mock.patch.object(record, "say"), mock.patch.object(
            record.lite, "load", return_value=dict(REAL, year=NOW.year)
        ):
            root, before = Path(d), None
            for e in polls:
                before = record.step("bbl", "1", before, dict(events=[copy.deepcopy(e)]), b"x", datetime.now(timezone.utc), root)
            files = {p.stem: json.loads(p.read_text()) for p in (root / "bbl" / "1").glob("*.jsonl")}
            live = {p.stem: json.loads(p.read_text()) for p in (root / "live/bbl/1").glob("*.jsonl")}
        self.assertEqual(set(live), {"first6", "break", "chase6"})
        for x in live.values():
            self.assertTrue(0 < x["curve_v3"] < 1 and 0 < x["run_rate"] < 1)
        self.assertEqual(set(files), {"first6", "break", "chase6", "result"})
        self.assertEqual(files["first6"]["input"]["state"]["score"], 44)
        self.assertEqual(files["break"]["input"]["state"]["target"], 152)
        self.assertEqual(files["result"]["winner"], "B")

    def test_ledger_refuses_shortened_innings(self):
        state = dict(first="A", point="chase6", score=75, wickets=1, target=90, limit=48)
        now = datetime.now(timezone.utc)
        row = dict(teams=["A", "B"], start=(now - timedelta(hours=1)).isoformat(), cutoff=now.isoformat(), source="x", state=state)
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(ValueError, "120-ball"):
            record.ledger.issue(Path(d), "bbl", "1", row)


if __name__ == "__main__":
    unittest.main()
