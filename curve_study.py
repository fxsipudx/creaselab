"""Score curve v3 against v1, a required-rate baseline and v2's ball-to-ball jumps."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

import scoreboard
import scoreboard_v2
from companion import curve
from cricket import load

LEAGUES = ("ipl", "bbl", "psl", "cpl", "sma")


def simple(state):
    first = state["point"].startswith("first")
    done = 0 if state["point"] == "break" else 6 * int(state["point"][5:])
    left = 120 - done
    rate = state["score"] / done if first else (state["target"] - state["score"]) / left
    return [rate, state["wickets"], left]


def quiet(match):
    """Pairs of neighbouring chase states where the ball was a dot or a single."""
    chase = [s for s in scoreboard_v2.states(match) if s[0]]
    return [
        (a, b) for a, b in zip(chase, chase[1:]) if b[1] == a[1] + 1 and b[3] == a[3] and b[2] - a[2] <= 1
    ]


def league(name):
    with threadpool_limits(1):
        matches = load(name + "_json.zip")
        saved = json.loads(Path(f"scoreboard-results/{name}/predictions.json").read_text())
        by_id = dict(matches)
        walk = curve.Seasons(matches)
        out, base, jumps, bad = [], [], {"v3": [], "v2": []}, 0
        for year, mean, sd, models in walk.years(2018, 2027):
            rows = [r for r in saved if r["year"] == year]
            if not rows:
                continue
            old = [r for r in saved_history(matches, year)]
            fits = {}
            for r in rows:
                point = r["state"]["point"]
                state = scoreboard_v2.as_state(r["state"])
                par = walk.par(by_id[r["id"]]["info"]["dates"][0])
                out.append(dict(r, p=curve.predict(models, state, par, mean, sd)))
                if point not in fits:
                    x, y = zip(*[(simple(s), y) for s, y in old if s["point"] == point])
                    fits[point] = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)).fit(x, y)
                base.append(dict(r, p=float(fits[point].predict_proba([simple(r["state"])])[0, 1])))
            bad += senseless(models, walk.par(f"{year}-12-31"), mean, sd)
            if name in ("ipl", "bbl"):
                hist, table, _, _ = scoreboard_v2.history(matches, f"{year}-01-01")
                v2 = {k: scoreboard_v2.fit(hist, k) for k in list(hist) if k[0]}
                pairs = [(q, by_id[mid]["info"]["dates"][0]) for mid in sorted({r["id"] for r in rows}) for q in quiet(by_id[mid])]
                pars = {d: walk.par(d) for _, d in pairs}
                new = [models[1].predict_proba([curve.features(q[i], pars[d], mean, sd) for q, d in pairs])[:, 1] for i in (0, 1)]
                jumps["v3"].extend(abs(new[1] - new[0]))
                jumps["v2"].extend(abs(np.subtract(*[many(v2, [(q[i], pars[d]) for q, d in pairs], table) for i in (1, 0)])))
    return name, saved, out, base, {k: float(np.mean(v)) * 100 if v else None for k, v in jumps.items()}, bad


def many(models, items, table):
    out, groups = np.empty(len(items)), {}
    for i, (s, par) in enumerate(items):
        groups.setdefault(s[:2], []).append((i, scoreboard_v2.features(s, par, table)))
    for key, rows in groups.items():
        out[[i for i, _ in rows]] = models[key].predict_proba([x for _, x in rows])[:, 1]
    return out


def saved_history(matches, year):
    for _, m in matches:
        if int(m["info"]["dates"][0][:4]) >= year:
            return
        y = curve.label(m) if m["innings"] else None
        if y is not None:
            for s in scoreboard.checkpoints(m):
                yield s, y


def senseless(models, par, mean, sd):
    """Count grid states where a run hurts or a wicket helps the batting side."""
    grid = [
        (1, n, s, w, t) for t in (140, 170, 200, 230) for n in range(6, 118, 6)
        for w in range(0, 9) for s in range(max(0, int(n * 0.7)), min(t - 2, int(n * 2.2)), 7)
    ]

    def p(states_):
        return models[1].predict_proba([curve.features(s, par, mean, sd) for s in states_])[:, 1]

    now = p(grid)
    run = p([(i, n, s + 1, w, t) for i, n, s, w, t in grid])
    out = p([(i, n, s, w + 1, t) for i, n, s, w, t in grid])
    return int(((run > now + 1e-12) | (out < now - 1e-12)).sum())


def pooled(pairs):
    """Paired bootstrap over whole matches within league and year."""
    groups, rng = {}, np.random.default_rng(42)
    for name, a, b in pairs:
        left, right = scoreboard.panel(a), scoreboard.panel(b)
        for key in left:
            loss = scoreboard.match_loss(left[key])
            if loss is not None:
                groups.setdefault((name, key[0]), []).append(scoreboard.match_loss(right[key]) - loss)
    n = sum(map(len, groups.values()))
    draws = sum(rng.choice(v, (10000, len(v))).sum(axis=1) for v in groups.values()) / n
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return dict(n=n, delta=sum(map(sum, groups.values())) / n, ci95=[float(lo), float(hi)])


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as ex:
        res = list(ex.map(league, LEAGUES))
    report = dict(
        v3_vs_v1={n: pooled([(n, a, c)]) for n, a, c, *_ in res},
        v3_vs_v1_pooled=pooled([(n, a, c) for n, a, c, *_ in res]),
        v3_vs_simple_pooled=pooled([(n, b, c) for n, _, c, b, *_ in res]),
        v1_vs_simple_pooled=pooled([(n, b, a) for n, a, _, b, *_ in res]),
        loss={n: dict(v1=scoreboard.scores(a)["log_loss"], v3=scoreboard.scores(c)["log_loss"], simple=scoreboard.scores(b)["log_loss"]) for n, a, c, b, *_ in res},
        ipl_by_year={
            y: scoreboard.compare([r for r in res[0][1] if r["year"] == y], [r for r in res[0][2] if r["year"] == y])["delta"]
            for y in range(2018, 2027)
        },
        jump_points={n: j for n, *_, j, _ in res if j["v3"]},
        senseless={n: b for n, *_, b in res},
    )
    Path("curve-v3.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report, indent=1))
