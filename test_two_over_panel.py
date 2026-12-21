import unittest

from over_scenarios import History, Prefix
from test_over import delivery
from two_over_panel import label, window


def start(need=None, left=10):
    h = History()
    h.bat["X"][0] = h.bat["Y"][0] = h.bowl["A"][0] = 60
    s = Prefix(need)
    s.n, s.w, s.pair = 18, 10 - left, ["X", "Y"]
    s.last = {"B"}
    s.used.update({"B": 2, "C": 4})
    return s, h


def observed(w, *overs):
    return label(w, [dict(deliveries=o) for o in overs], {p: p for p in "ABCD"})


class WindowTests(unittest.TestCase):
    def test_only_opening_support_matters(self):
        s, h = start()
        w = window(("m", 1), s, "A", h)
        self.assertTrue(w.supported)
        y = observed(w, [delivery("A")] * 6, [delivery("D")] * 6)
        self.assertEqual(y.second, "D")
        self.assertEqual(y.legal, 12)
        self.assertNotIn(y.second, w.used)
        h.bowl["D"][0] = 1000
        self.assertEqual(window(("m", 1), s, "A", h), w)
        h.bat["Y"][0] = 59
        self.assertFalse(window(("m", 1), s, "A", h).supported)
        for p in ("B", "C"):
            self.assertIsNone(window(("m", 1), s, p, h))
        s.n = 19
        self.assertIsNone(window(("m", 1), s, "A", h))

    def test_absorb_before_next_over(self):
        s, h = start(need=2)
        w = window(("m", 2), s, "A", h)
        y = observed(w, [delivery("A", 6)], [delivery("B")])
        self.assertEqual((y.runs, y.stop, y.second), (6, "target", None))
        wide = dict(delivery("A", 0), extras={"wides": 2}, runs=dict(total=2, batter=0))
        y = observed(w, [wide])
        self.assertEqual((y.legal, y.stop), (0, "target"))
        s, h = start(left=1)
        out = dict(wide, wickets=[dict(kind="run out", player_out="X")])
        y = observed(window(("m", 1), s, "A", h), [out], [delivery("B")])
        self.assertEqual(
            (y.legal, y.wickets, y.stop, y.second), (0, 1, "all_out", None)
        )

    def test_terminal_delivery_and_illegals(self):
        s, h = start()
        w = window(("m", 1), s, "A", h)
        nb = dict(delivery("B", 0), extras={"noballs": 1}, runs=dict(total=1, batter=0))
        hurt = dict(delivery("A", 0), wickets=[dict(kind="retired hurt")])
        y = observed(
            w,
            [hurt] + [delivery("A")] * 5,
            [nb] + [delivery("B")] * 6,
            [delivery("C", 6)],
        )
        self.assertEqual((y.legal, y.runs, y.wickets, y.stop), (12, 12, 0, "horizon"))
