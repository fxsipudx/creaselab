import math, os, tempfile, unittest
from matchup import Matchups, bowling

NAMES = {"b1": "B One", "b2": "B Two", "b3": "B Three", "p1": "P One", "px": "P X", "py": "P Y"}
ONES = [1.0] * 9

def reg(*ids): return {NAMES[i]: i for i in ids}
def ball(b, p, runs): return {"batter": NAMES[b], "bowler": NAMES[p], "runs": {"total": runs}}
def over(n, balls): return {"over": n, "deliveries": [ball(*x) for x in balls]}
def match(dates, overs, ids):
    return {"info": {"dates": dates, "registry": {"people": reg(*ids)}}, "innings": [{"overs": overs}]}
def vec(v): return [float(x) for x in v]

class TestMatchups(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "styles.csv")
        with open(self.path, "w") as fh:
            fh.write("cricsheet_id,batting_style,bowling_style\n"
                     "b1,Right hand Bat,\nb2,Right hand Bat,\nb3,Right hand Bat,\n"
                     "p1,Right hand Bat,Right-arm offbreak\npx,Right hand Bat,\npy,Right hand Bat,\n")
        self.mx = Matchups(self.path)
    def f(self, *args): return vec(self.mx.factor(*args))
    def test_phase_isolation(self):
        balls = [("b1", "p1", 6)] * 3 + [("b2", "p1", 0)] * 3
        self.mx.update(match(["2024-01-01"], [over(n, balls) for n in range(4)], ("b1", "b2", "p1")))
        for mode in ("style", "pair"):
            got = self.f("2024-01-02", "b1", "p1", 0, mode)
            self.assertEqual(len(got), 9); self.assertNotEqual(got, ONES)
            for phase in (1, 2): self.assertEqual(self.f("2024-01-02", "b1", "p1", phase, mode), ONES)
    def test_same_day_and_overnight_rejected(self):
        self.mx.update(match(["2024-01-01", "2024-01-02"], [over(0, [("b1", "p1", 1)])], ("b1", "p1")))
        for day in ("2024-01-01", "2024-01-02"):
            with self.assertRaises(ValueError): self.mx.factor(day, "b1", "p1", 0, "style")
        self.mx.update(match(["2024-01-03"], [over(0, [("b1", "p1", 1)])], ("b1", "p1")))
        with self.assertRaises(ValueError): self.mx.factor("2024-01-03", "b1", "p1", 0, "style")
        self.assertEqual(len(self.f("2024-01-04", "b1", "p1", 0, "style")), 9)
    def test_pair_mode_exact_history_and_unseen_same_hand(self):
        for n in range(1, 7):
            overs = [over(6, [("b1", "p1", 6)] * 6), over(7, [("b2", "p1", 0)] * 6)]
            self.mx.update(match(["2024-01-0%d" % n], overs, ("b1", "b2", "b3", "p1")))
        day = "2024-01-07"
        self.assertNotEqual(self.f(day, "b1", "p1", 1, "pair"), self.f(day, "b1", "p1", 1, "style"))
        self.assertEqual(self.f(day, "b3", "p1", 1, "pair"), self.f(day, "b3", "p1", 1, "style"))
    def test_unknown_style_fallback(self):
        balls = [("b1", "px", 6)] * 3 + [("b2", "px", 0)] * 3
        self.mx.update(match(["2024-01-01"], [over(n, balls) for n in range(4)], ("b1", "b2", "px")))
        a = self.f("2024-01-02", "b1", "px", 0, "style")
        b = self.f("2024-01-02", "b1", "py", 0, "style")
        self.assertEqual(a, ONES)
        self.assertEqual(b, ONES)
        self.assertTrue(all(math.isfinite(x) for x in a))
    def test_bowling_text(self):
        self.assertIsNotNone(bowling("Legbreak Googly"))
        self.assertEqual(bowling("Legbreak Googly"), bowling("Legbreak"))
        self.assertIsNone(bowling("Right-arm fast, right-arm medium"))
        self.assertIsNone(bowling("")); self.assertIsNone(bowling("   "))
        a = bowling("Right-arm offbreak"); b = bowling("Right arm Offbreak")
        self.assertIsNotNone(a); self.assertEqual(a, b)

if __name__ == "__main__": unittest.main()
