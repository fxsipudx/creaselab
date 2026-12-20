import unittest
from copy import deepcopy
from lineup_model import predict, _end_day

A = [f"a{i}" for i in range(11)]
B = [f"b{i}" for i in range(11)]
C = ["a0"] + [f"c{i}" for i in range(1, 11)]
D = [f"d{i}" for i in range(11)]
MODELS = ("franchise", "domestic", "linked", "shuffled")


def game(i, league, day, end, teams, xis, y, bat, toss):
    return {
        "id": i,
        "league": league,
        "date": day,
        "end": end,
        "teams": teams,
        "players": xis,
        "y": y,
        "bat": bat,
        "toss": toss,
    }


def make_history(include_bbl=True):
    rows, outcomes = [], [(1, 1, 1), (0, -1, -1), (1, -1, 1), (0, 1, -1)]
    for i, (y, bat, toss) in enumerate(outcomes):
        day = f"2024-01-0{i + 1}"
        rows.append(
            game(
                f"ipl{i}",
                "ipl",
                day,
                day + "T22:00:00",
                ("A", "B"),
                [A[:], B[:]],
                y,
                bat,
                toss,
            )
        )
    for i in range(4 if include_bbl else 0):
        day = f"2024-01-{10 + i}"
        rows.append(
            game(
                f"bbl{i}",
                "bbl",
                day,
                day + "T22:00:00",
                ("C", "D"),
                [C[:], D[:]],
                1,
                1 if i % 2 == 0 else -1,
                1 if i < 2 else -1,
            )
        )
    return rows


def test_game(y=1):
    return game(
        "test",
        "ipl",
        "2024-02-01",
        "2024-02-01T23:00:00",
        ("A", "B"),
        [A[:], B[:]],
        y,
        1,
        1,
    )


def swapped(row):
    return dict(
        row,
        teams=tuple(reversed(row["teams"])),
        bat=-row["bat"],
        toss=-row["toss"],
        players=[xi[:] for xi in reversed(row["players"])],
    )


class LineupModelTests(unittest.TestCase):
    def test_missing_end_raises_even_with_date(self):
        with self.assertRaises(KeyError):
            _end_day({"date": "2024-05-01"})

    def one(self, history, row):
        out = predict(deepcopy(history), [deepcopy(row)])
        self.assertIsInstance(out, list)
        self.assertEqual(len(out), 1)
        self.assertIsInstance(out[0], dict)
        self.assertEqual(set(out[0]), set(MODELS))
        return out[0]

    def test_linked_overlap_and_domestic_scope(self):
        ipl_only = self.one(make_history(False), test_game())
        both = self.one(make_history(True), test_game())
        self.assertAlmostEqual(ipl_only["domestic"], both["domestic"], places=6)
        self.assertGreater(both["linked"], ipl_only["linked"])
        self.assertGreater(both["linked"], both["domestic"])

    def test_reversed_orientation_complements(self):
        first = self.one(make_history(), test_game())
        reverse = self.one(make_history(), swapped(test_game()))
        for model in MODELS:
            self.assertAlmostEqual(first[model], 1 - reverse[model], places=6)

    def test_test_label_is_ignored(self):
        zero = self.one(make_history(), test_game(0))
        one = self.one(make_history(), test_game(1))
        for model in MODELS:
            self.assertAlmostEqual(zero[model], one[model], places=6)

    def test_rejects_not_strictly_prior_endings(self):
        base = make_history(False)[0]
        cases = [
            ("2024-01-31", "2024-02-01T01:00:00"),
            ("2024-02-01", "2024-02-01T00:00:00"),
            ("2024-02-01", "2024-02-01T12:00:00"),
            ("2024-02-02", "2024-02-02T12:00:00"),
        ]
        for i, (day, end) in enumerate(cases):
            bad = dict(base, id=f"bad{i}", date=day, end=end)
            with self.subTest(end=end), self.assertRaises(ValueError):
                predict(make_history(False) + [bad], [test_game()])
