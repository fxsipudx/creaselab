"""Is the next over riskier than usual? The wicket warning on the live page.

    python -m companion.warn

Rules and results: docs/research/warnings.md. Test: judge/warn1.py.
"""

import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

import batting_brain as bb
import over_brain as ob
from companion import curve, ratings
from cricket import load

ROOT = Path(__file__).resolve().parent.parent
LEAGUES = ("ipl", "bbl")
PASSED = ("ipl", "bbl")  # leagues whose warning passed
FIRST = 2012
NAMES = ["bbl", "over", "over2", "powerplay", "death", "level", "lost", "lost_late", "last_runs", "last_out", "low", "high", "new", "since", "empty", "runs", "out"]


def inputs(league, n, score, lost, par, last, faced, since, empty, batters):
    """`n` overs done; `last` runs and wickets in the last one; `batters` two (runs, out) ratings."""
    t = n / 20
    return [float(league == "bbl"), t, t * t, float(n < 6), float(n >= 15), (score - par * t**1.1) / 20, lost / 5, lost / 5 * t, last[0] / 10, float(last[1]),
            float(np.log1p(min(faced))), float(np.log1p(max(faced))), float(sum(f < 6 for f in faced)), float(np.log1p(min(since, 60))), float(empty),
            sum(b[0] for b in batters) / 2, sum(b[1] for b in batters) / 2]


def rows(league, fits, pos):
    """Every over end after overs 1 to 18 where the innings went on, with what came next."""
    matches, out = load(ROOT / f"{league}_json.zip"), []
    par = curve.par_clock(matches)
    for mid, m in matches:
        info = m["info"]
        day, g = info["dates"][0], info["registry"]["people"]
        year = int(day[:4])
        if year < FIRST or info["outcome"].get("method") or len(m["innings"]) < 2 or m["innings"][1].get("target", {}).get("overs", 20) != 20:
            continue
        xi, level = bb.side_now(m), par(day)
        for k, inn in enumerate(m["innings"][:2]):
            score = lost = 0
            since, faced, seen, side = 99, defaultdict(int), set(), xi[inn["team"]]
            for o, after in zip(inn["overs"], inn["overs"][1:]):
                n, runs, falls, legal = o["over"] + 1, 0, 0, 0
                for b in o["deliveries"]:
                    for q in b.get("replacements", {}).get("match", []):
                        if q["team"] == inn["team"]:
                            side.add(g[q["in"]])
                            side.discard(g.get(q.get("out"), ""))
                    pair = [g[b["batter"]], g[b["non_striker"]]]
                    seen |= set(pair)
                    extra = b.get("extras", {})
                    legal += not {"wides", "noballs"} & set(extra)
                    since += not {"wides", "noballs"} & set(extra)
                    faced[pair[0]] += "wides" not in extra
                    runs += b["runs"]["total"]
                    if w := wickets(b):
                        falls, since = falls + w, 0
                score, lost = score + runs, lost + falls
                if not 1 <= n <= 18 or lost >= 10 or after["over"] != n:
                    continue
                left = [p for p in pair if p not in {g[w["player_out"]] for w in o["deliveries"][-1].get("wickets", [])}]
                rest = sorted((p for p in side if p not in seen), key=lambda p: (bb.usual(pos, p, day), p))
                men = left + rest[: 2 - len(left)]
                h = ratings.phase(n)
                rate = [[float(ob.look(fits[year], f"bat_{v}", p, h)) for v in ("runs", "out")] for p in men]
                rate += [[ob.NEW["bat_runs"], ob.NEW["bat_out"]]] * (2 - len(rate))
                balls = [faced[p] for p in left] + [0] * (2 - len(left))
                out.append(dict(id=f"{league}{mid}", league=league, year=year, inn=k, n=n, new=min(balls) < 6, y=int(sum(wickets(b) for b in after["deliveries"]) > 0),
                                x=inputs(league, n, score, lost, level, (runs, falls), balls, since, len(left) < 2, rate)))
    return out


def wickets(b):
    return sum(w["kind"] not in ("retired hurt", "retired not out") for w in b.get("wickets", []))


def everything():
    balls, years, pos = ratings.Balls(), range(FIRST, date.today().year + 1), bb.positions()
    with ThreadPoolExecutor(3) as ex:
        fits = dict(zip(years, ex.map(lambda y: ratings.fit(balls, f"{y}-01-01"), years)))
    return [r for league in LEAGUES for r in rows(league, fits, pos)]


logit = lambda p: np.log(p / (1 - p))


def fit(data, use=None):
    """The model, each league's usual chance for every over, and where higher and lower begin."""
    x, y = np.array([r["x"] for r in data]), np.array([r["y"] for r in data])
    if use is not None:
        x = x * use
    mean, scale = x.mean(0), x.std(0)
    scale[scale < 1e-9] = 1
    m = LogisticRegression(C=0.1, max_iter=5000).fit((x - mean) / scale, y)
    M = dict(mean=mean, scale=scale, beta=m.coef_[0], base=float(m.intercept_[0]), usual={}, rate={})
    z, n, lg = M["base"] + (x - mean) / scale @ M["beta"], np.array([r["n"] for r in data]), np.array([r["league"] for r in data])
    gap = np.zeros(len(z))
    for league in LEAGUES:
        M["usual"][league] = [0.0] + [float(z[(lg == league) & (n == o)].mean()) for o in range(1, 19)]
        M["rate"][league] = [0.0] + [round(float(y[(lg == league) & (n == o)].mean()), 4) for o in range(1, 19)]
        k = lg == league
        gap[k] = z[k] - np.array(M["usual"][league])[n[k]]
    M["low"], M["high"] = map(float, np.percentile(gap, [20, 80]))
    return M


def gap(M, league, n, x):
    """Log odds of a wicket next over, above or below usual for that over."""
    return float(M["base"] + (np.array(x) - M["mean"]) / M["scale"] @ M["beta"] - M["usual"][league][n])


# What followed each word in 2018-26, forward tested: judge/warn1.py. Percent of overs with a wicket.
RECORD = dict(ipl=dict(high=[33, 26], low=[21, 26]), bbl=dict(high=[35, 27], low=[22, 28]))


def main():
    data = [r for r in everything() if r["inn"] == 0]
    M, out = fit(data), NAMES.index("out")
    n, v = np.array([r["n"] for r in data]), np.array([r["x"][out] for r in data])
    page = dict(built=date.today().isoformat(), leagues=list(PASSED), mean=M["mean"].tolist(), scale=M["scale"].tolist(), beta=M["beta"].tolist(), base=M["base"], usual=M["usual"], rate=M["rate"], low=M["low"], high=M["high"],
                outs=[0.0] + [float(v[n == o].mean()) for o in range(1, 19)], record=RECORD)
    rng, cases = np.random.default_rng(6), []
    for _ in range(200):
        league, o, faced = LEAGUES[rng.integers(2)], int(rng.integers(1, 19)), [int(q) for q in rng.integers(0, 60, 2)]
        a = dict(league=league, n=o, score=int(rng.integers(0, 200)), lost=int(rng.integers(0, 10)), par=float(rng.uniform(140, 190)), last=[int(rng.integers(0, 30)), int(rng.integers(0, 3))], faced=faced, since=int(rng.integers(0, 99)), empty=bool(rng.integers(2)),
                 batters=[[float(rng.normal(0, 0.1)), float(rng.normal(0, 0.01))] for _ in range(2)])
        cases.append(dict(a, gap=gap(M, league, o, inputs(**a))))
    for path, name, value in (("website/data/warn-data.js", "WARN", page), ("website/test/warn-vectors.js", "WARN_VECTORS", cases)):
        (ROOT / path).write_text(f"var {name}={json.dumps(value, separators=(',', ':'), allow_nan=False)};\n")
    print(len(data), "over ends; higher from", round(M["high"], 3), "lower from", round(M["low"], 3))


if __name__ == "__main__":
    main()
