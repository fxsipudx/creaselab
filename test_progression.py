import copy
import unittest
from progression_data import events


def ball(bat, non, runs=0, extras=None, wickets=None):
    xruns = sum(extras.values()) if extras else 0
    d = {
        "batter": bat,
        "non_striker": non,
        "bowler": "D",
        "runs": {"batter": runs, "extras": xruns, "total": runs + xruns},
    }
    if extras:
        d["extras"] = extras
    if wickets:
        d["wickets"] = wickets
    return d


def make_match(first, second=None, method=None, super_over=False):
    people = {"A": "a", "B": "b", "C": "c", "D": "d"}
    info = {
        "dates": ["2021-04-01"],
        "registry": {"people": people},
        "venue": "X",
        "outcome": {},
        "overs": 20,
    }
    innings = [{"team": "T1", "overs": [{"over": 0, "deliveries": first}]}]
    if second is not None:
        innings.append(
            {
                "team": "T2",
                "target": {
                    "overs": 20,
                    "runs": 1 + sum(b["runs"]["total"] for b in first),
                },
                "overs": [{"over": 0, "deliveries": second}],
            }
        )
    if method:
        info["outcome"]["method"] = method
    if super_over:
        innings.append(
            {
                "team": "T1",
                "super_over": True,
                "overs": [{"over": 0, "deliveries": [ball("C", "A", 6)]}],
            }
        )
    return {"info": info, "innings": innings}


def rows(m):
    return list(events("m", m))


class TestProgression(unittest.TestCase):
    def test_powerplay_uses_attempt_number(self):
        m = make_match([ball("A", "B", extras={"wides": 1}), ball("A", "B")])
        m["innings"][0]["powerplays"] = [{"from": 0.1, "to": 0.1}]
        self.assertEqual([r[2]["restricted"] for r in rows(m)], [1, 0])

    def test_watched_then_bats(self):
        m = make_match([ball("A", "B"), ball("A", "B", 1), ball("B", "A")])
        r = next(x for x in rows(m) if x[3] == "b")
        self.assertEqual((r[0], r[1], r[4], r[5], r[6]), ("m", 2021, 0, 2, 0))

    def test_current_runs_change_only_y(self):
        m1 = make_match([ball("A", "B", 1)])
        m2 = copy.deepcopy(m1)
        m2["innings"][0]["overs"][0]["deliveries"][0]["runs"].update(batter=4, total=4)
        a, b = rows(m1)[0], rows(m2)[0]
        self.assertEqual(a[:7], b[:7])
        self.assertNotEqual(a[7], b[7])

    def test_run_out_nonstriker_not_striker_dismissal(self):
        runout = [{"player_out": "B", "kind": "run out"}]
        bowled = [{"player_out": "A", "kind": "bowled"}]
        self.assertNotEqual(rows(make_match([ball("A", "B", wickets=runout)]))[0][7], 3)
        self.assertEqual(rows(make_match([ball("A", "B", wickets=bowled)]))[0][7], 3)

    def test_wide_noball_boundary_counters(self):
        seq = [
            ball("A", "B", extras={"wides": 1}),
            ball("A", "B", 1, extras={"noballs": 1}),
            ball("B", "A", 4),
            ball("B", "A", 1),
            ball("A", "B"),
        ]
        got = rows(make_match(seq))
        a = [x for x in got if x[3] == "a"][-1]
        b = [x for x in got if x[3] == "b"][-1]
        self.assertEqual((a[4], a[5], a[6]), (1, 2, 1))
        self.assertEqual((b[4], b[5], b[6]), (1, 0, 4))
        self.assertEqual(got[2][2]["freehit"], 1)
        self.assertEqual(got[3][2]["freehit"], 0)

    def test_chase_reset_target_no_super_over(self):
        got = rows(make_match([ball("A", "B", 4)], [ball("A", "B")], super_over=True))
        ids = {x[3] for x in got}
        self.assertEqual((len(got), "c" in ids), (2, False))
        self.assertEqual(got[1][4:7], (0, 0, 0))
        self.assertAlmostEqual(got[1][2]["chase_required_runs_per_ball"], 5 / 120)
        self.assertEqual(got[0][2]["chase_required_runs_per_ball"], 0)

    def test_revised_chase_skipped(self):
        m = make_match([ball("A", "B", 4)], [ball("C", "B")], method="D/L")
        self.assertFalse(any(x[3] == "c" for x in rows(m)))


if __name__ == "__main__":
    unittest.main()
