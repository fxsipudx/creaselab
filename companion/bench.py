"""Which of the five named at the toss a captain brings on. See docs/research/judge.md, part 10.

    python -m companion.bench

Needs leap-results/fun/impact-options.json, made by judge/impact1.py and judge/impact3.js.
"""

import json
import re
import unicodedata
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from batting_brain import side_now
from cricket import load
from over_study import fit_choice

NAMES = ("bowler, bats first", "bowler, bowls first", "usual overs", "bats early, bowls first", "bats early, bats first", "played lately", "came on lately", "first on the list", "bowlers in the side", "not known")


def plain(s):
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r" +", " ", re.sub(r"[^a-z ]", " ", s)).strip()


def match_name(name, men):
    """The one man this name fits. `men` is (id, name); initials are fine."""
    w = plain(name).split()
    if not w:
        return None
    for test in (lambda q: q == w, lambda q: q[-1] == w[-1] and q[0][0] == w[0][0], lambda q: q[-1] == w[-1], lambda q: any(len(x) > 3 and x in q for x in w)):
        hit = {i for i, n in men if test(plain(n).split())}
        if hit:
            return hit.pop() if len(hit) == 1 else None
    return None


class History:
    """IPL matches in order, with what was known before any day."""

    def __init__(self, matches):
        self.match, self.log = {}, []
        for mid, m in matches:
            self.match[str(mid).replace(".json", "").split("/")[-1]] = m
            info, on, count = m["info"], set(), Counter()
            g = info["registry"]["people"]
            for inn in m["innings"][:2]:
                seen = []
                for o in inn.get("overs", []):
                    if o["deliveries"]:
                        count[g[o["deliveries"][0]["bowler"]]] += 1
                    for b in o["deliveries"]:
                        for p in (b["batter"], b["non_striker"]):
                            if p not in seen:
                                seen.append(p)
                        on |= {g[r["in"]] for r in b.get("replacements", {}).get("match", []) if r.get("reason") == "impact_player"}
                for i, p in enumerate(seen):
                    count["pos", g[p]] = i + 1
            sides = {t: {g[p]: p for p in v} for t, v in info["players"].items()}
            self.log.append((info["dates"][0], sides, on, count))
        self.log.sort(key=lambda r: r[0])
        self.days, self.views = [r[0] for r in self.log], {}

    def sheet(self, m):
        return {p for v in side_now(m).values() for p in v}

    def eleven(self, m, team):
        return side_now(m)[team]

    def first(self, m):
        return m["innings"][0]["team"]

    def before(self, day):
        k = bisect_left(self.days, day)
        if k not in self.views:
            self.views[k] = View(self.log[:k])
        return self.views[k]


class View:
    def __init__(self, log):
        self.name, self.team, self.overs, self.pos, self.came, self.sides = {}, {}, defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
        for day, sides, on, count in log[-300:]:  # about four seasons
            for t, v in sides.items():
                self.sides[t].append((set(v), on & set(v)))
                for p, n in v.items():
                    self.name[p], self.team[p] = n, t
                    self.overs[p].append(count[p])
                    self.came[p].append(p in on)
                    if ("pos", p) in count:
                        self.pos[p].append(count["pos", p])

    def find(self, name, team, sheet):
        """Look in his last team first, then everywhere, never among the men playing."""
        men = [(p, n) for p, n in self.name.items() if p not in sheet]
        return match_name(name, [x for x in men if self.team[x[0]] == team]) or match_name(name, men)

    def man(self, p, team):
        """Usual overs, usual place, share of the side's last five he played, and came on in."""
        if p is None:
            return None
        o, q, last = self.overs[p][-15:], self.pos[p][-15:], self.sides[team][-5:]
        return [round(sum(o) / len(o), 2), round((sum(q) + 17) / (len(q) + 2), 2), sum(p in a for a, _ in last) / 5, sum(p in b for _, b in last) / 5]


def features(view, ids, bats_first, eleven, team=None):
    side = team or Counter(view.team[p] for p in eleven if p in view.team).most_common(1)[0][0]
    bowlers = sum(view.man(p, side)[0] >= 1.5 for p in eleven if p in view.overs)
    return np.array([row(view.man(p, side), i, bats_first, bowlers) for i, p in enumerate(ids)])


def row(man, place, bats_first, bowlers):
    """One of the five. website/js/impact.js does the same."""
    w, pos, played, came = man or (0.0, 8.5, 0.0, 0.0)
    ball, early, first = float(w >= 1.5), max(0.0, 8.5 - pos) / 4, float(bats_first)
    return [ball * first, ball * (1 - first), w / 4, early * (1 - first), early * first, played, came, float(place == 0), ball * (bowlers - 5), float(man is None)]


def fit(X, k):
    start = 5 * np.arange(len(X))
    scaler, beta = fit_choice(np.vstack(X), start, start + np.asarray(k))
    return scaler.mean_, scaler.scale_, beta


def chances(x, par):
    z = (x - par[0]) / par[1] @ par[2]
    p = np.exp(z - z.max())
    return p / p.sum()


def main():
    from companion.captain import espn

    root = Path(__file__).resolve().parent.parent
    ids, past = espn(), History(load(root / "ipl_json.zip"))
    rows, X = json.loads((root / "leap-results/fun/impact-options.json").read_text()), []
    for r in rows:
        m, view = past.match[r["id"]], past.before(r["day"])
        X.append(features(view, [view.find(o, r["team"], past.sheet(m)) for o in r["options"]], past.first(m) == r["team"], past.eleven(m, r["team"])))
    par, now = fit(X, [r["k"] for r in rows]), past.before(date.today().isoformat())
    men = {ids[p]: [now.name[p], now.team[p], *now.man(p, now.team[p])] for p in now.name if p in ids}
    data = dict(mean=list(map(float, par[0])), scale=list(map(float, par[1])), beta=list(map(float, par[2])), men=men)
    cases = []
    for r in rows[-60:]:  # Python's answers as if the match were played today
        m = past.match[r["id"]]
        sheet, eleven = past.sheet(m), past.eleven(m, r["team"])
        if all(p in ids for p in sheet):
            who = [now.find(o, r["team"], sheet) for o in r["options"]]
            p = chances(features(now, who, past.first(m) == r["team"], eleven, r["team"]), par)
            cases.append(dict(team=r["team"], options=r["options"], first=past.first(m) == r["team"], sheet=sorted(ids[p] for p in sheet), eleven=sorted(ids[p] for p in eleven), p=[float(v) for v in p]))
    for path, name, value in (("website/data/bench-data.js", "BENCH", data), ("website/test/bench-vectors.js", "BENCH_VECTORS", cases)):
        text = json.dumps(value, separators=(",", ":"), allow_nan=False)
        (root / path).write_text(f"var {name}={text};\n")
        print(path, len(text) // 1024, "KB")
    print(len(rows), "choices,", len(men), "men,", len(cases), "test cases")


if __name__ == "__main__":
    main()
