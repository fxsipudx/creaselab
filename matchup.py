import csv
import re
from collections import defaultdict

import cricket
import eras
import numpy as np

def _get(obj, name, default=None):
    return obj.get(name, default) if isinstance(obj, dict) else getattr(obj, name, default)

def _clean(text):
    return " ".join(str(text or "").lower().replace("-", " ").split())

_norm = eras.normalize

def _hand(text):
    s = _clean(text)
    if not s or "," in s or "unknown" in s: return None
    return "right" if "right" in s else "left" if "left" in s else None

def bowling(text):
    s = _clean(text)
    if s in {"legbreak", "legbreak googly"}:
        return "right arm legbreak"
    if not s or "," in s or "unknown" in s: return None
    m = re.search(r"\b(right|left) arm\b", s)
    if not m: return None
    arm = m.group(1)
    if re.search(r"\b(fast|medium)\b", s): return arm + " arm pace"
    if arm == "right":
        if re.search(r"\boff\s*(break|spin)\b", s): return "right arm offbreak"
        if re.search(r"\bleg\s*(break|spin)\b|\bgoogly\b|\bwrist\s*spin\b", s):
            return "right arm legbreak"
    elif re.search(r"\borthodox\b", s):
        return "left arm orthodox"
    if arm == "left" and re.search(r"\bwrist\s*spin\b|\bchinaman\b|\bunorthodox\b|\bleg\s*(break|spin)\b", s):
        return "left arm wrist spin"
    return None

class Matchups:
    def __init__(self, path="player_meta.csv"):
        self.hands, self.styles = {}, {}
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                pid = (row.get("cricsheet_id") or "").strip()
                if not pid: continue
                self.hands[pid] = _hand(row.get("batting_style"))
                self.styles[pid] = bowling(row.get("bowling_style"))
        self.through = ""
        zero = lambda: np.zeros((3, 9))
        for name in ("style_joint", "style_bat", "style_bowl", "pair_joint", "pair_bat", "pair_bowl"):
            setattr(self, name, defaultdict(zero))
        self.style_pop, self.pair_pop = np.zeros((3, 9)), np.zeros((3, 9))

    def key(self, bat, bowl):
        hand, style = self.hands.get(bat), self.styles.get(bowl)
        return (hand, style) if hand and style else None

    def update(self, match):
        info = _get(match, "info", match)
        day = str(_get(info, "dates")[-1])[:10]
        if day < self.through: raise ValueError("out-of-order match")
        people = _get(_get(info, "registry", {}), "people", {})
        for _innings, over, ball in cricket.balls(match):
            phase = 0 if over < 6 else 1 if over < 15 else 2
            bat = people[_get(ball, "batter")]
            bowl = people[_get(ball, "bowler")]
            outcome = eras.outcome(ball)
            for table, member in ((self.pair_joint, (bat, bowl)), (self.pair_bat, bat), (self.pair_bowl, bowl)):
                table[member][phase, outcome] += 1
            self.pair_pop[phase, outcome] += 1
            key = self.key(bat, bowl)
            if key is None: continue
            hand, style = key
            for table, member in ((self.style_joint, key), (self.style_bat, hand), (self.style_bowl, style)):
                table[member][phase, outcome] += 1
            self.style_pop[phase, outcome] += 1
        self.through = day

    @staticmethod
    def _piece(joint, bats, bowls, pop, phase, bat, bowl, kk, extra=None):
        jj = joint.get((bat, bowl))
        if jj is None: return np.ones(9)
        bt, bw = bats.get(bat), bowls.get(bowl)
        if bt is None or bw is None: return np.ones(9)
        p = _norm(pop[phase] + eras.PRIOR)
        x = _norm(bt[phase] + 160.0 * p)
        y = _norm(bw[phase] + 160.0 * p)
        expected = _norm(x * y / p)
        if extra is not None: expected = _norm(expected * extra)
        n = jj[phase].sum()
        return (jj[phase] + kk * expected) / ((n + kk) * expected)

    def factor(self, day, bat, bowl, phase, mode):
        day = str(day)[:10]
        if self.through >= day: raise ValueError("day must be after training data")
        style = np.ones(9)
        key = self.key(bat, bowl)
        if key is not None:
            style = self._piece(self.style_joint, self.style_bat, self.style_bowl, self.style_pop, phase, key[0], key[1], 900.0)
        if mode == "style": return style
        if mode != "pair": raise ValueError("mode must be 'style' or 'pair'")
        pair = self._piece(self.pair_joint, self.pair_bat, self.pair_bowl, self.pair_pop, phase, bat, bowl, 160.0, style)
        return style * pair
