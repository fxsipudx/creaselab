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
        out, missed = warned.tally(self.root)
        self.assertEqual((sum(v[0] for v in out.values()), sum(v[1] for v in out.values()), missed), (3, 2, 15))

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
