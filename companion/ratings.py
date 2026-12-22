"""Player ratings: every batter and bowler rated against each other at once.

Runs and wickets per ball, by phase, from 14 competitions. A rating is the
difference from an average player facing the same opposition.
"""

import csv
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


KINDS = ("right pace", "left pace", "off spin", "leg spin", "left orthodox", "left wrist")


def kind(text):
    """Bowling style to one of six kinds, or None when not recorded."""
    t = (text or "").lower()
    if not t:
        return None
    left = "left-arm" in t or "slow left" in t
    if "wrist" in t or "chinaman" in t:
        return 5 if left else 3
    if "orthodox" in t:
        return 4
    if "legbreak" in t:
        return 3
    if "offbreak" in t or ("slow" in t and not left):
        return 2
    if any(w in t for w in ("fast", "medium", "seam")):
        return 1 if left else 0
    return 4 if left else None


def styles(path=ROOT / "player_meta.csv"):
    """player -> (left-handed bat, bowling kind)."""
    with open(path, newline="") as f:
        return {r["cricsheet_id"]: (int("left" in r["batting_style"].lower()), kind(r["bowling_style"])) for r in csv.DictReader(f)}


def style_arrays(balls, known):
    """Hand and kind by player number. Unknown: right-handed, right pace, marked."""
    hand, sort = np.zeros(len(balls.players), int), np.zeros(len(balls.players), int)
    for player, k in balls.players.items():
        h, b = known.get(player, (0, None))
        hand[k], sort[k] = h, 0 if b is None else b
    return hand, sort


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


def fit(balls, day, half=1000.0, general=250.0, special=600.0, style=None):
    """Ratings from balls bowled before `day` (YYYY-MM-DD). Shape: player x phase.

    With `style` (hand, kind) the fit also separates match-ups: kind by hand by
    phase, batter against pace or spin, and bowler against each hand.
    """
    cut = date.fromisoformat(day).toordinal()
    k = balls.day < cut
    n, players = int(k.sum()), len(balls.players)
    weight = 0.5 ** ((cut - balls.day[k]) / half)
    row, one = np.arange(n), np.ones(n)
    ph, bat, bowl = balls.phase[k], balls.bat[k], balls.bowl[k]
    fixed = balls.seasons * 6
    extra, extra_pen = [], []
    if style is not None:
        hand, sort = style[0][bat], style[1][bowl]
        spin = (sort >= 2).astype(int)
        extra = [sp.csr_matrix((one, (row, sort * 6 + hand * 3 + ph)), (n, 36)), sp.csr_matrix((one, (row, bat * 2 + spin)), (n, 2 * players)), sp.csr_matrix((one, (row, bowl * 2 + hand)), (n, 2 * players))]
        extra_pen = [np.full(36, 50.0), np.full(2 * players, 500.0), np.full(2 * players, 700.0)]
    x = sp.hstack([
        sp.csr_matrix((one, (row, balls.season[k] * 6 + ph * 2 + balls.innings[k])), (n, fixed)),
        sp.csr_matrix((one, (row, bat)), (n, players)),
        sp.csr_matrix((one, (row, bat * 3 + ph)), (n, 3 * players)),
        sp.csr_matrix((one, (row, bowl)), (n, players)),
        sp.csr_matrix((one, (row, bowl * 3 + ph)), (n, 3 * players)),
        *extra,
    ]).tocsr()
    pen = np.concatenate([np.ones(fixed), np.full(players, general), np.full(3 * players, special), np.full(players, general), np.full(3 * players, special), *extra_pen])
    xw = x.multiply(weight[:, None]).tocsr()
    h = (xw.T @ x + sp.diags(pen)).tocsr()
    pre = sp.diags(1 / h.diagonal())
    out = {}
    for name, y in (("runs", balls.runs[k]), ("out", balls.out[k])):
        b, _ = cg(h, xw.T @ y, M=pre, maxiter=80)
        b = b[fixed:]
        out["bat_" + name] = b[:players, None] + b[players : 4 * players].reshape(players, 3)
        out["bowl_" + name] = b[4 * players : 5 * players, None] + b[5 * players : 8 * players].reshape(players, 3)
        if style is not None:
            m = b[8 * players :]
            out["kind_" + name], out["batkind_" + name], out["bowlhand_" + name] = m[:36].reshape(6, 2, 3), m[36 : 36 + 2 * players].reshape(players, 2), m[36 + 2 * players :].reshape(players, 2)
    out["bat_balls"] = np.bincount(bat, minlength=players)
    out["bowl_balls"] = np.bincount(bowl, minlength=players)
    out["bowl_recent"] = np.bincount(bowl, weights=weight, minlength=players)
    out["players"] = balls.players
    return out
