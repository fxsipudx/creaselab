import itertools
import os
import tempfile
import unittest
from pathlib import Path

from squad_value import select
from squads import Squads

BOWLING = {"Bowler", "All-rounder"}


def valid_xi(xi, meta):
    if len(xi) != 11:
        return False
    overseas = sum(meta[p]["overseas"] for p in xi)
    keepers = sum(meta[p]["role"] == "Wicketkeeper" for p in xi)
    bowling = sum(meta[p]["role"] in BOWLING for p in xi)
    return overseas <= 4 and keepers >= 1 and bowling >= 5


class TestSelect(unittest.TestCase):
    def test_matches_brute_force(self):
        meta, scores = {}, {}
        for i in range(1, 7):  # oversubscribed high-scoring foreigners, max 4 allowed
            pid = "o%d" % i
            meta[pid] = {
                "role": ["Batter", "All-rounder", "Bowler"][i % 3],
                "overseas": True,
                "name": pid,
            }
            scores[pid] = 100.0 - i
        roles = [
            "Wicketkeeper",
            "Batter",
            "Batter",
            "Bowler",
            "Bowler",
            "All-rounder",
            "Batter",
            "Bowler",
        ]
        for i, role in enumerate(roles, 1):  # d1 is the scarce low-scoring only keeper
            pid = "d%d" % i
            meta[pid] = {"role": role, "overseas": False, "name": pid}
            scores[pid] = 50.0 if role == "Wicketkeeper" else 60.0 + 3 * i
        players = set(meta)
        best = max(
            sum(scores[p] for p in c)
            for c in itertools.combinations(players, 11)
            if valid_xi(c, meta)
        )
        xi = set(select(players, meta, scores))
        self.assertEqual(len(xi), 11)
        self.assertTrue(valid_xi(xi, meta))
        self.assertIn("d1", xi)
        self.assertAlmostEqual(sum(scores[p] for p in xi), best, places=5)


class TestSquads(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.players_path = os.path.join(tmp.name, "players.csv")
        self.contracts_path = os.path.join(tmp.name, "contracts.csv")
        Path(self.players_path).write_text(
            "player_id,name,cricsheet_id,role,country\n"
            + "".join("p%d,N%d,cs%d,Bowler,India\n" % (i, i, i) for i in range(1, 17))
        )
        hows = ["auction", "retained", "rtm", "draft", "traded", "carried"]
        rows = ["2024,MI,p%d,%s,0,0\n" % (i, hows[i % 6]) for i in range(1, 12)]
        rows += [
            "2024,MI,p12,,0,0\n",
            "2024,MI,p13,replacement,0,0\n",
            "2024,MI,p14,replacement:p1,0,0\n",
            "2024,CSK,p15,auction,0,0\n",
            "2025,MI,p16,auction,0,0\n",
        ]
        Path(self.contracts_path).write_text(
            "season,team_name,player_id,how,matches,runs\n" + "".join(rows)
        )

    def test_candidates_update_and_no_mutation(self):
        s = Squads(self.players_path, self.contracts_path)
        day1, day2 = "2024-04-10", "2024-04-12"
        want = {"cs%d" % i for i in range(1, 12)}
        self.assertEqual(s.candidates(day1, "MI"), want)
        s.candidates(day1, "MI").add("junk")
        self.assertEqual(s.candidates(day1, "MI"), want)
        xi = {"MI": ["cs%d" % i for i in range(1, 11)] + ["cs13"]}
        s.update(day1, xi)
        xi["MI"].clear()
        with self.assertRaises(ValueError):
            s.candidates(day1, "MI")
        self.assertEqual(s.candidates(day2, "MI"), want | {"cs13"})


if __name__ == "__main__":
    unittest.main()
