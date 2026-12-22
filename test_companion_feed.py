import copy
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from companion import record
from companion.feed import balls, checkpoint, clean_end, snapshot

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

    def test_a_wide_after_the_over_is_not_part_of_it(self):
        def ball(legal, runs, wickets=1, period=1):
            return dict(period=period, sequence=period * 100000 + legal * 100 + runs, innings=dict(balls=legal, runs=runs, wickets=wickets))

        over = [ball(35, 43), ball(36, 44)]
        clean, late = snapshot(event(one=at(44, 1, 6))), snapshot(event(one=at(45, 1, 6)))
        self.assertTrue(clean_end(clean, over))
        self.assertFalse(clean_end(late, over + [ball(36, 45)]))
        self.assertFalse(clean_end(late, over))  # the ball list has not caught up
        self.assertFalse(clean_end(clean, over[:1]))
        self.assertFalse(clean_end(clean, []))
        self.assertFalse(clean_end(clean, [ball(35, 43, period=2), ball(36, 44, period=2)]))

    def test_a_score_that_catches_up_is_tried_again(self):
        # Seen live on 1545506: 6.0 overs showed 95/1, then 100/1 once the four was added.
        early, right = snapshot(event(one=at(95, 1, 6))), snapshot(event(one=at(100, 1, 6)))
        over = [dict(period=1, sequence=n, innings=dict(balls=n, runs=r, wickets=1)) for n, r in ((35, 96), (36, 100))]
        self.assertFalse(clean_end(early, over))
        self.assertEqual(checkpoint(early, right), "first6")
        self.assertTrue(clean_end(right, over))

    def test_the_order_of_the_ball_list_does_not_matter(self):
        def ball(q, legal, runs):
            return dict(period=1, sequence=q, innings=dict(balls=legal, runs=runs, wickets=1))

        over = [ball(1, 35, 43), ball(2, 36, 44), ball(3, 36, 45)]  # the last is a wide in the seventh
        clean, late = snapshot(event(one=at(44, 1, 6))), snapshot(event(one=at(45, 1, 6)))
        for items in (over, over[::-1], [over[1], over[2], over[0]]):
            self.assertTrue(clean_end(clean, items))
            self.assertFalse(clean_end(late, items))
        self.assertFalse(clean_end(late, over[2:]))  # the over's last ball was never seen

    def test_the_target_at_the_break_is_checked(self):
        def ball(q, legal, runs, wickets=1, period=1):
            return dict(period=period, sequence=q, innings=dict(balls=legal, runs=runs, wickets=wickets))

        early, right = snapshot(event(one=at(175, 1, 20))), snapshot(event(one=at(179, 1, 20)))
        self.assertEqual((early.target, right.target), (176, 180))
        done = [ball(1, 119, 175), ball(2, 120, 179)]
        self.assertTrue(clean_end(right, done))
        self.assertFalse(clean_end(early, done))
        self.assertFalse(clean_end(early, done[:1]))  # both are waiting for the last ball
        self.assertFalse(clean_end(right, done + [ball(3, 1, 4, 0, 2)]))  # the chase has begun
        self.assertTrue(clean_end(snapshot(event(one=at(149, 10, 19.5))), [ball(1, 119, 149, 10)]))
        with mock.patch.object(record, "ball_list", return_value=done), mock.patch.object(record.time, "sleep"):
            self.assertFalse(record.confirmed("bbl", "1", early))
            self.assertTrue(record.confirmed("bbl", "1", right))

    def replay(self, polls, lists):
        """Run polls through the recorder with the ball list seen at each one."""
        fake = mock.Mock(archive_hash="x", through="2026-01-01", artifact_hash="pin")
        fake.predict.return_value = 0.4
        with tempfile.TemporaryDirectory() as d, mock.patch.object(record, "scoreboard_v1", return_value=("artifact", "pin")), mock.patch(
            "ledger.load_artifact", return_value=fake
        ), mock.patch.object(record, "say"), mock.patch.object(record.lite, "load", return_value=dict(REAL, year=NOW.year)), mock.patch.object(record.time, "sleep"):
            root, before = Path(d), None
            for e, items in zip(polls, lists):
                with mock.patch.object(record, "ball_list", return_value=items):
                    before = record.step("bbl", "1", before, dict(events=[copy.deepcopy(e)]), b"x", datetime.now(timezone.utc), root)
            missed = root / "live/bbl/1/missed.jsonl"
            files = {p.stem: json.loads(p.read_text())["input"]["state"] for p in (root / "bbl/1").glob("*.jsonl")}
            return files, [json.loads(x)["point"] for x in missed.read_text().splitlines()] if missed.exists() else []

    def test_a_late_ball_list_is_asked_again(self):
        def ball(legal, runs, period=1):
            return dict(period=period, sequence=period * 1000 + legal, innings=dict(balls=legal, runs=runs, wickets=2))

        over, more = [ball(35, 57)], [ball(35, 57), ball(36, 58)]
        polls = [event(one=at(57, 2, 5.5)), event(one=at(58, 2, 6)), event(one=at(58, 2, 6)), event(one=at(60, 2, 6.2))]
        self.assertEqual(self.replay(polls, [over, over, more, more])[0]["first6"]["score"], 58)
        files, missed = self.replay(polls, [over] * 4)  # it never catches up: say so
        self.assertEqual((files, missed), ({}, ["first6"]))
        end = [ball(119, 175), ball(120, 179)]
        polls = [event(one=at(175, 2, 19.5)), event(one=at(175, 2, 20)), event(one=at(179, 2, 20))]
        self.assertEqual(self.replay(polls, [end[:1], end, end])[0]["break"]["target"], 180)

    def test_an_unclear_checkpoint_is_not_recorded(self):
        before = snapshot(event(one=at(43, 1, 5.5)))
        with tempfile.TemporaryDirectory() as d, mock.patch.object(record.ledger, "issue") as issue:
            record.step("bbl", "1", before, dict(events=[event(one=at(45, 1, 6))]), b"x", NOW, Path(d), lambda *a: False)
        issue.assert_not_called()

    def test_losing_the_last_wicket_never_helps(self):
        for n in range(6, 120, 6):
            for score in range(n // 2, 2 * n + 20, 7):
                p = [record.lite.first_win(REAL, (0, n, score, w, None)) for w in range(11)]
                self.assertEqual(p, sorted(p, reverse=True), (n, score))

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
                before = record.step("bbl", "1", before, dict(events=[copy.deepcopy(e)]), b"x", datetime.now(timezone.utc), root, lambda *a: True)
            files = {p.stem: json.loads(p.read_text()) for p in (root / "bbl" / "1").glob("*.jsonl")}
            log = root / "live/bbl/1/missed.jsonl"
            missed = [json.loads(x)["point"] for x in log.read_text().splitlines()]
            log.unlink()
            live = {p.stem: json.loads(p.read_text()) for p in (root / "live/bbl/1").glob("*.jsonl")}
        self.assertEqual(missed, ["first10", "first15"])  # these polls jump from over 6 to over 19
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
