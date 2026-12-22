"""Player ratings: every batter and bowler rated against each other at once.

Runs and wickets per ball, by phase, from 14 competitions. A rating is the
difference from an average player facing the same opposition.
"""

import json
import zipfile
from datetime import date
from pathlib import Path

import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import cg

ROOT = Path(__file__).resolve().parent.parent
CREDIT = {"bowled", "caught", "caught and bowled", "hit wicket", "lbw", "stumped"}
MAIN = ("ipl", "bbl", "psl", "cpl", "sma", "t20s_male")


def phase(over):
    return 0 if over < 6 else 1 if over < 15 else 2


def archives():
    yield from ((k, ROOT / f"{k}_json.zip") for k in MAIN)
    yield from ((p.stem, p) for p in sorted((ROOT / "leap-results/leagues").glob("*.zip")))


class Balls:
    """All balls as arrays, with players and league seasons numbered."""

    def __init__(self):
        self.players, leagues, rows = {}, {}, []
        for league, path in archives():
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    if name.endswith(".json"):
                        rows += self.match(league, json.loads(z.read(name)), leagues)
        a = np.array(rows, dtype=float)
        self.day, self.season, self.phase, self.innings, self.bat, self.bowl = a[:, :6].astype(int).T
        self.runs, self.out = a[:, 6], a[:, 7]
        self.seasons = len(leagues)

    def match(self, league, m, leagues):
        info = m["info"]
        if info["gender"] != "male" or info.get("balls_per_over", 6) != 6:
            return []
        reg, day = info["registry"]["people"], info["dates"][0]
        when = date.fromisoformat(day).toordinal()
        season = leagues.setdefault(league + day[:4], len(leagues))
        number = lambda p: self.players.setdefault(reg[p], len(self.players))
        return [
            (when, season, phase(o["over"]), k, number(b["batter"]), number(b["bowler"]),
             b["runs"]["batter"] + b.get("extras", {}).get("wides", 0) + b.get("extras", {}).get("noballs", 0),
             any(w["kind"] in CREDIT for w in b.get("wickets", [])))
            for k, inn in enumerate(m["innings"][:2]) if not inn.get("super_over")
            for o in inn.get("overs", []) for b in o["deliveries"]
        ]


def fit(balls, day, half=1000.0, general=250.0, special=600.0):
    """Ratings from balls bowled before `day` (YYYY-MM-DD). Shape: player x phase."""
    cut = date.fromisoformat(day).toordinal()
    k = balls.day < cut
    n, players = int(k.sum()), len(balls.players)
    weight = 0.5 ** ((cut - balls.day[k]) / half)
    row, one = np.arange(n), np.ones(n)
    ph, bat, bowl = balls.phase[k], balls.bat[k], balls.bowl[k]
    fixed = balls.seasons * 6
    x = sp.hstack([
        sp.csr_matrix((one, (row, balls.season[k] * 6 + ph * 2 + balls.innings[k])), (n, fixed)),
        sp.csr_matrix((one, (row, bat)), (n, players)),
        sp.csr_matrix((one, (row, bat * 3 + ph)), (n, 3 * players)),
        sp.csr_matrix((one, (row, bowl)), (n, players)),
        sp.csr_matrix((one, (row, bowl * 3 + ph)), (n, 3 * players)),
    ]).tocsr()
    pen = np.concatenate([np.ones(fixed), np.full(players, general), np.full(3 * players, special), np.full(players, general), np.full(3 * players, special)])
    xw = x.multiply(weight[:, None]).tocsr()
    h = (xw.T @ x + sp.diags(pen)).tocsr()
    pre = sp.diags(1 / h.diagonal())
    out = {}
    for name, y in (("runs", balls.runs[k]), ("out", balls.out[k])):
        b, _ = cg(h, xw.T @ y, M=pre, maxiter=80)
        b = b[fixed:]
        out["bat_" + name] = b[:players, None] + b[players : 4 * players].reshape(players, 3)
        out["bowl_" + name] = b[4 * players : 5 * players, None] + b[5 * players :].reshape(players, 3)
    out["bat_balls"] = np.bincount(bat, minlength=players)
    out["bowl_balls"] = np.bincount(bowl, minlength=players)
    out["bowl_recent"] = np.bincount(bowl, weights=weight, minlength=players)
    out["players"] = balls.players
    return out
