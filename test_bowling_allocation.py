import unittest
from itertools import product

from bowling_allocation import report
from tactical_rotation import allocations
from test_tactics import fixture


class AllocationTests(unittest.TestCase):
    def test_matches_named_enumeration(self):
        names = "ABC"
        for slots in product(range(4), repeat=3):
            used = {p: 4 - q for p, q in zip(names, slots)}
            for reserve in ({}, {18: "B"}, {17: "C", 19: "C"}, {19: "A", 20: "A"}):
                paths = [
                    path
                    for path in product(names, repeat=5)
                    if path[0] != "B"
                    and all(a != b for a, b in zip(path, path[1:]))
                    and all(path.count(p) <= q for p, q in zip(names, slots))
                    and all(path[i - 16] == p for i, p in reserve.items())
                ]
                r = allocations(used, {"B"}, 15, {"A", "C"}, reserve)
                self.assertEqual(r["completions"], len(paths))
                self.assertEqual(r["feasible_next"], sorted({v[0] for v in paths}))
                for p, choice in r["choices"].items():
                    eligible = [v for v in paths if v[0] == p]
                    self.assertEqual(choice["completions"], len(eligible))
                    if not eligible:
                        self.assertIsNone(choice["sequence"])
                        continue
                    self.assertIn(tuple(choice["sequence"]), eligible)
                    for group in ("A", "B", "C", "AC"):
                        actual = (
                            choice["strike_death_options_after"]
                            if group == "AC"
                            else choice["death_options_after"][group]
                        )
                        expected = {
                            tuple(i for i, b in enumerate(path[1:], 17) if b in group)
                            for path in eligible
                        }
                        self.assertEqual(set(map(tuple, actual)), expected)

    def test_dead_end_and_last_over(self):
        r = allocations({"A": 2, "B": 3, "C": 4}, {"C"}, 17, set())
        self.assertEqual(r["feasible_next"], ["A"])
        self.assertEqual(r["choices"]["B"]["completions"], 0)
        self.assertEqual(r["choices"]["A"]["sequence"], list("ABA"))
        self.assertEqual(r["exhausted"], ["C"])
        r = allocations({"A": 2, "B": 3, "C": 0}, {"B", "C"}, 19, set())
        self.assertEqual(r["completions"], 1)
        self.assertEqual(r["choices"]["A"]["death_options_after"]["A"], [[]])

    def test_cutoff_and_invalid_inputs(self):
        data = fixture()
        r = report(data)
        self.assertEqual(r, report(dict(data, future=["Z"])))
        for change in (
            dict(overs=data["overs"][:-1] + [["A", "A"]]),
            dict(adjusted=True),
            dict(reserve={"15": "A"}),
            dict(reserve={"16": "X"}),
            dict(date="2029-01-01"),
            dict(cannot_bowl=["A"]),
            dict(limit=90),
        ):
            with self.assertRaises(ValueError):
                report(dict(data, **change))

    def test_split_consumes_both_quotas(self):
        data = fixture()
        r = report(dict(data, overs=data["overs"][:-1] + [["A", "B"]]))
        self.assertEqual(r["blocked_last"], ["A", "B"])
        self.assertEqual(r["remaining"]["B"], 1)
        self.assertNotIn("A", r["choices"])
        self.assertNotIn("B", r["choices"])
