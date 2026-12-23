import json
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from companion import sixes
from companion.feed import Snapshot
from test_companion_warned import at, innings


def chase(first, n, wickets=()):
    """`first`, then a chase of n balls, a run a ball."""
    start = datetime.now(timezone.utc) + timedelta(hours=3)
    target = first[-1]["innings"]["runs"] + 1
    two = [dict(i, period=2, sequence=1000 + i["sequence"], team=dict(displayName="B"), innings=dict(i["innings"], target=target)) for i in innings(n, wickets, start)]
    return first + two


class Sixes(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.file = self.root / "live/bbl/1/six.jsonl"
        if not (sixes.ROOT / sixes.BOARD).exists():
            p = patch.object(sixes, "BOARD", "website/js/six.js")  # any file will do for its hash
            p.start()
            self.addCleanup(p.stop)

    def look(self, snap, items):
        return sixes.look(self.root, "bbl", "1", snap, items)

    def test_one_line_a_ball_each_tied_to_the_last(self):
        items = innings(50)
        for n in (48, 49, 49, 50):
            self.look(at(n, items), items[:n])
        rows = [json.loads(x) for x in sixes.lines(self.file)]
        self.assertEqual([r["legal"] for r in rows], [48, 49, 50])
        self.assertIsNone(rows[0]["before"])
        self.assertEqual(rows[2]["before"], sixes.digest(sixes.lines(self.file)[1].encode()))
        for r in rows:
            self.assertAlmostEqual(sum(r["six"]), 1, places=3)
            self.assertAlmostEqual(sum(r["ball"]), 1, places=3)

    def test_silent_when_the_list_is_behind_or_has_a_gap(self):
        items = innings(50)
        self.assertIsNone(self.look(at(50, items), items[:49]))
        self.assertIsNone(self.look(at(50, items), items[:20] + items[21:]))
        self.assertFalse(self.file.exists())

    def test_an_old_list_again_is_not_a_new_forecast(self):
        items = innings(50)
        for n in (48, 50, 49, 50):  # ESPN serves an older list, then the new one again
            self.look(at(n, items), items[:n])
        self.assertEqual([json.loads(x)["legal"] for x in sixes.lines(self.file)], [48, 50])

    def test_runs_and_wickets_are_checked_one_by_one(self):
        items, snap = innings(50), at(49, innings(50))
        self.assertIsNone(self.look(replace(snap, wickets=1), items))  # a ball ahead, and yet a wicket behind
        self.assertIsNone(self.look(replace(snap, score=snap.score + 5), items))
        self.assertIsNotNone(self.look(snap, items))

    def test_a_revised_target_or_a_short_game_is_not_forecast(self):
        items = chase(innings(120), 20)
        snap = Snapshot("1", ("A", "B"), "2026-12-23T08:15Z", "live", 2, "B", "A", 20, 0, 20, 121)
        self.assertIsNone(self.look(replace(snap, target=101), items))
        self.assertIsNone(self.look(snap, [dict(i, innings=dict(i["innings"], ballLimit=90)) for i in items]))
        self.assertIsNotNone(self.look(snap, items))

    def test_a_changed_log_or_a_revised_match_is_left_out(self):
        one = innings(120)
        for n in (48, 49, 50):
            self.look(at(n, one), one[:n])
        good, both = self.file.read_text(), chase(one, 120)
        self.file.write_text("".join(x + "\n" for k, x in enumerate(good.splitlines()) if k != 1))
        row = sixes.settle(self.root, "bbl", "1", both)
        self.assertEqual((row["left_out"], row["forecasts"]), ("the log has been changed or has lost a line", []))
        (self.file.parent / "six-result.jsonl").unlink()
        self.file.write_text(good)
        cut = [dict(i, innings=dict(i["innings"], target=100)) if i["period"] == 2 else i for i in both]
        self.assertIn("revised", sixes.settle(self.root, "bbl", "1", cut)["left_out"])

    @unittest.skipUnless((sixes.ROOT / sixes.BOARD).exists(), "the frozen model is kept off GitHub")
    def test_the_scoreboard_model_reads_only_the_scoreboard(self):
        row = self.look(at(48, innings(50)), innings(50)[:48])
        a, b, c = sixes.scoreboard([dict(row, x=dict(row["x"], **k)) for k in ({}, dict(str_bat_runs=2.0, bowl_out=0.1, str_faced=60), dict(wickets=6))])
        self.assertAlmostEqual(sum(a), 1, places=3)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        early = dict(row, x=dict(row["x"], legal_bowled=6, legal_left=114, over_balls=0))
        big = lambda t: sum(sixes.scoreboard([dict(early, tilt=[[[t, 0], [0, 0]]] * 2)])[0][b] for b in (3, 4, 8, 9))
        self.assertTrue(big(-0.2) < big(0) < big(0.2))

    def test_the_chase_starts_at_the_break(self):
        items = innings(120)
        snap = Snapshot("1", ("A", "B"), "2026-12-23T08:15Z", "break", 2, "B", "A", 0, 0, 0, 121)
        row = self.look(snap, items)
        self.assertEqual((row["innings"], row["legal"], row["x"]["runs_needed"], row["after"]), (2, 0, 121, [2, 0]))

    def test_marked_with_what_came_and_late_ones_do_not_count(self):
        one = innings(120, wickets=(50,))
        self.look(at(48, one), one[:48])
        self.look(at(116, one), one[:116])
        lines = sixes.lines(self.file)
        late = dict(json.loads(lines[1]), issued=(datetime.now(timezone.utc) + timedelta(days=1)).isoformat())
        self.file.write_text(lines[0] + "\n" + json.dumps(late) + "\n")
        self.assertIsNone(sixes.settle(self.root, "bbl", "1", one))  # no chase yet
        self.assertIsNone(sixes.settle(self.root, "bbl", "1", chase(one, 80)))  # the chase is not over
        with patch.object(sixes, "scoreboard", lambda xs: [[0.1] * 10 for _ in xs]):
            row = sixes.settle(self.root, "bbl", "1", chase(one, 120))
        self.assertEqual([(f["came"], f["came_over"], f["in_time"]) for f in row["forecasts"]], [([6, 1], [6, 1], True), ([4, 0], [4, 0], False)])
        self.assertEqual(row["balls"], 240)
        self.assertTrue(all(f["board"] == [0.1] * 10 and f["frozen"] for f in row["forecasts"]))
        self.assertIsNone(sixes.settle(self.root, "bbl", "1", chase(one, 120)))  # written once

    def test_verdict_waits_and_can_go_either_way(self):
        good, flat = [0.02, 0.02, 0.8, 0.02, 0.02, 0.02, 0.04, 0.02, 0.02, 0.02], [0.1] * 10
        match = lambda k, six, board, frozen=True: dict(id=str(k), league="bbl", forecasts=[dict(in_time=True, brain="b", six=six, usual=flat, board=board, frozen=frozen, came=[8, 0])] * 20)
        self.assertIsNone(sixes.verdict([match(k, good, flat) for k in range(99)], "b"))
        won, lost = (sixes.verdict([match(k, *pair) for k in range(105)], "b") for pair in ((good, flat), (flat, good)))
        self.assertTrue(won["high"] < 0 and won["matches"] == 100 and won["against_usual"] < 0)
        self.assertTrue(lost["low"] > 0 and not lost["passed"])
        self.assertIsNone(sixes.verdict([match(k, good, flat) for k in range(105)], "another brain"))
        self.assertIsNone(sixes.verdict([match(k, good, flat, frozen=False) for k in range(105)], "b"))


if __name__ == "__main__":
    unittest.main()
