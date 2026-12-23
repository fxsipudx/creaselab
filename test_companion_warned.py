import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from companion import record, warned
from companion.feed import Snapshot

SOON = datetime.now(timezone.utc) + timedelta(hours=1)


def innings(n, wickets=(), start=SOON):
    """A made-up ESPN ball list: a run a ball, `wickets` the balls on which one fell."""
    out, lost, two = [], 0, 3
    man = lambda p, faced: dict(athlete=dict(id=str(p), displayName=f"Man {p}"), totalRuns=faced, faced=faced, runs=1)
    a = b = 1
    on, faced = 1, 0
    for i in range(1, n + 1):
        faced += 1
        fell = i in wickets
        lost += fell
        out.append(dict(sequence=i, period=1, scoreValue=1, bbbTimestamp=int((start + timedelta(seconds=40 * i)).timestamp() * 1000), team=dict(displayName="A"), playType=dict(description="run"), text="", shortText="",
                        innings=dict(balls=i, runs=i, wickets=lost, ballLimit=120), over=dict(number=(i - 1) // 6 + 1), batsman=man(on, faced), otherBatsman=man(2, i // 6), dismissal=dict(dismissal=fell, type="bowled", batsman=man(on, faced))))
        if fell:
            on, faced, two = two, 0, two + 1
    return out


def at(n, items, phase="live"):
    one = items[n - 1]["innings"]
    return Snapshot("1", ("A", "B"), "2026-12-23T08:15Z", phase, 1, "A", "A", one["runs"], one["wickets"], n)


class Warned(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.folder = self.root / "live/bbl/1"
        for name in ("say",):
            p = mock.patch.object(record, name)
            p.start()
            self.addCleanup(p.stop)

    def look(self, snap, items, about=None):
        with mock.patch.object(warned, "ball_list", return_value=items), mock.patch.object(warned, "summary", return_value=about or {}):
            return warned.look(self.root, "bbl", "1", snap)

    def test_saved_once_with_the_words_on_the_page(self):
        items = innings(48)
        row = self.look(at(48, items), items)
        self.assertEqual((row["over"], row["moment"]["n"], row["moment"]["score"]), (9, 8, 48))
        self.assertIn(row["word"], ("higher", "lower", "usual"))
        self.assertTrue(0.1 < row["usual"] < 0.5)
        self.assertIsNone(self.look(at(48, items), items))

    def test_nothing_once_the_over_has_begun_or_the_list_is_behind(self):
        items = innings(49)
        self.assertIsNone(self.look(at(48, items), items))
        self.assertIsNone(self.look(at(48, items), items[:47]))
        self.assertIsNone(self.look(at(47, items), items[:47]))
        self.assertFalse(self.folder.exists())

    def test_chases_and_the_last_over_are_left_alone(self):
        items = innings(114)
        self.assertIsNone(self.look(at(114, items), items))
        self.assertIsNone(self.look(at(48, items, "break"), items[:48]))

    def test_marked_against_what_happened(self):
        items = innings(120, wickets=(50, 51, 70))
        for n in (48, 54, 66):
            self.look(at(n, items), items[:n])
        self.assertIsNone(warned.settle(self.root, "bbl", "1", items[:80]))
        got = {o["over"]: o for o in warned.settle(self.root, "bbl", "1", items)["overs"]}
        self.assertEqual([n for n, o in got.items() if o["wicket"]], [9, 12])
        self.assertEqual([n for n, o in got.items() if o["in_time"]], [9, 10, 12])
        self.assertEqual(sorted(got), list(range(2, 20)))
        rows, trial = warned.results(self.root), warned.mark(warned.TRIAL)
        out, missed, other = warned.tally(rows, trial)
        self.assertEqual((sum(v[0] for v in out.values()), sum(v[1] for v in out.values()), missed, other), (3, 2, 15, 0))
        out, missed, other = warned.tally(rows, "another version")
        self.assertEqual((out, missed, other), ({}, 15, 3))

    def test_a_lost_ball_marks_nothing_until_it_is_back(self):
        items = innings(120, wickets=(54,))
        for n in (48, 54):
            self.look(at(n, items), items[:n])
        for cut in (items[:53] + items[54:], items[:48] + items[54:], items[-10:], items[:119], items[1:], [], [dict(i, over=dict(number=i["over"]["number"] + (i["sequence"] == 54))) for i in items]):
            self.assertIsNone(warned.settle(self.root, "bbl", "1", cut))
        self.assertFalse((self.folder / "warn-result.jsonl").exists())
        got = warned.settle(self.root, "bbl", "1", items[::-1])
        self.assertEqual([o["over"] for o in got["overs"] if o["wicket"]], [9])

    def test_a_missing_last_wicket_is_not_hidden_by_a_target_that_agrees(self):
        items = innings(112, wickets=(10, 20, 30, 40, 50, 60, 70, 80, 90, 112))
        items[-1]["innings"]["runs"], items[-1]["scoreValue"] = 111, 0
        chase = dict(sequence=500, period=2, innings=dict(balls=1, runs=0, wickets=0, target=112))
        self.assertIsNone(warned.settle(self.root, "bbl", "1", items[:-1] + [chase]))
        got = warned.settle(self.root, "bbl", "1", items + [chase])
        self.assertTrue(got["overs"][-1]["wicket"])

    def test_matches_count_in_the_order_they_were_played(self):
        late, early = innings(120), innings(120, start=SOON - timedelta(days=1))
        warned.settle(self.root, "bbl", "late", late)
        warned.settle(self.root, "bbl", "early", early)
        self.assertEqual([r["id"] for r in warned.results(self.root)], ["early", "late"])

    def test_no_verdict_while_a_recent_match_is_unmarked(self):
        items = innings(48)
        self.look(at(48, items), items)
        for age, calls in ((0, 0), (8, 1)):
            file = self.folder / "warn09.jsonl"
            row = json.loads(file.read_text())
            file.write_text(json.dumps(dict(row, issued=(datetime.now(timezone.utc) - timedelta(days=age)).isoformat())))
            with mock.patch.object(warned, "ball_list", return_value=items), mock.patch.object(warned, "verdict", return_value={}) as v, mock.patch("builtins.print"):
                warned.main(self.root)
            self.assertEqual(v.call_count, calls)

    def test_a_full_innings_is_marked_when_rain_changes_the_target(self):
        items = innings(120)
        chase = dict(sequence=500, period=2, innings=dict(balls=1, runs=0, wickets=0, target=90))
        self.assertIsNotNone(warned.settle(self.root, "bbl", "1", items + [chase, items[5]]))

    def test_a_reply_cut_off_half_way_does_not_end_the_watch(self):
        items = innings(36)
        cut = record.http.client.IncompleteRead(b"")
        with mock.patch.object(record, "ball_list", side_effect=cut):
            self.assertFalse(record.confirmed("bbl", "1", at(36, items), tries=1))
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(record, "ROOT", Path(d)),
            mock.patch.object(record, "fetch", side_effect=[cut, (dict(events=[dict(id="1")]), b"", SOON)]),
            mock.patch.object(record, "snapshot", return_value=at(36, items, "done")),
            mock.patch.object(record, "step"),
            mock.patch.object(record, "warnings"),
            mock.patch.object(record.time, "sleep"),
        ):
            self.assertIsNotNone(record.watch("bbl", "1", self.root))

    def test_no_warning_from_a_list_with_a_ball_missing(self):
        items = innings(48)
        for cut in (items[-1:], items[:20] + items[21:], items[1:], items[:42] + items[47:]):
            self.assertIsNone(self.look(at(48, items), cut))
        self.assertFalse(self.folder.exists())

    def test_a_match_with_nothing_saved_counts_as_missed(self):
        warned.settle(self.root, "bbl", "1", innings(120))
        self.assertEqual(warned.tally(warned.results(self.root), "x"), ({}, 18, 0))

    def test_the_verdict_waits_and_then_stays(self):
        def match(k, wicket):
            over = lambda n, word, w: dict(over=n, word=word, wicket=w, usual=0.27, trial="t", in_time=True)
            return dict(league="bbl", id=str(k), settled=f"{k:04}", overs=[over(2, "higher", wicket), over(3, "higher", wicket), over(4, "usual", False)])

        rows = [match(k, k % 2 == 0) for k in range(200)]
        self.assertIsNone(warned.verdict(rows[:199], "t"))
        self.assertIsNone(warned.verdict(rows, "another version"))
        v = warned.verdict(rows, "t")
        self.assertEqual((v["warnings"], v["matches"], v["passed"]), (400, 200, True))
        self.assertAlmostEqual(v["gap"], 0.23)
        self.assertAlmostEqual(v["gap_beyond_these_matches"], 0.23 - (1 / 3 - 0.27))
        self.assertEqual(warned.verdict(rows + [match(k, False) for k in range(200, 300)], "t"), v)
        self.assertFalse(warned.verdict([match(k, k % 4 == 0) for k in range(200)], "t")["passed"])

    def test_a_verdict_once_given_is_kept(self):
        with mock.patch.object(warned, "verdict", return_value=dict(passed=True)) as v, mock.patch("builtins.print") as out:
            warned.main(self.root)
            v.return_value = dict(passed=False)
            warned.main(self.root)
        self.assertEqual(v.call_count, 1)
        self.assertTrue(out.call_args.args[0]["passed"])

    def test_a_missing_v1_model_does_not_stop_the_warnings(self):
        items = innings(36)
        live, done = at(36, items), at(36, items, "done")
        body = dict(events=[dict(id="1")])
        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(record, "ROOT", Path(d)),
            mock.patch.object(record, "fetch", return_value=(body, b"", SOON)),
            mock.patch.object(record, "snapshot", side_effect=[live, live, done]),
            mock.patch.object(record, "step", side_effect=[LookupError("no v1"), None, None]) as step,
            mock.patch.object(record, "warnings") as warn,
            mock.patch.object(record.time, "sleep"),
        ):
            self.assertEqual(record.watch("bbl", "1", self.root), done)
        self.assertEqual([c.args[2] for c in warn.call_args_list], [live, live, done])
        self.assertEqual([c.args[2] for c in step.call_args_list], [None, None, live])

    def test_a_late_save_counts_as_missed(self):
        items = innings(120, start=SOON - timedelta(hours=5))
        self.look(at(48, items), items[:48])
        self.assertFalse(any(o["in_time"] for o in warned.settle(self.root, "bbl", "1", items)["overs"]))

    def test_a_fault_never_reaches_the_recorder(self):
        items = innings(48)
        with mock.patch.object(warned, "ball_list", side_effect=KeyError("x")):
            record.warnings("bbl", "1", at(48, items), self.root)
        with mock.patch.object(warned, "ball_list", return_value=items), mock.patch.object(warned, "summary", side_effect=OSError), mock.patch.object(warned, "page_says", side_effect=FileNotFoundError("node")):
            record.warnings("bbl", "1", at(48, items), self.root)
        self.assertFalse(self.folder.exists())


if __name__ == "__main__":
    unittest.main()
