"""Score the futures simulator. See docs/research/futures.md.

    python futures_test.py develop | exam
"""

import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import futures as F
from companion import curve, lite, ratings
from cricket import load

NAMES = ("a wicket", "2+ wickets", "25+ runs", "10 or fewer")
BASE = Path("leap-results/futures-base.pkl")


def plain(q):
    n, k, h = q["n"], q["inn"], ratings.phase(q["n"])
    sc, w, p0, rem = q["score"], q["lost"], q["par"], 20 - q["n"]
    need = (q["target"] - sc) / rem if q["target"] else 0
    pr = [c for c in q["bat"] if c]
    f = sorted(x if c else 0 for c, x in zip(q["bat"], q["faced"]))
    left = [c for c, d, e in q["bowl"] if d and d < 4] or [q["bowl"][0][0]]
    r3, w3 = q["hist"][-3:], q["wk"][-3:]
    nxt = q["order"][0] if q["order"] else pr[0]
    return [k, n, n * n, h == 0, h == 2, sc / n - p0 / 20, w, w * n, w * w, need, max(0, need - 9), sum(r3) / len(r3), sum(w3), r3[-1], w3[-1], f[0], f[1], f[0] < 8,
            np.mean([c["br"][h] for c in pr]), np.mean([c["bo"][h] for c in pr]), len(pr) < 2, nxt["br"][h], nxt["bo"][h], np.mean(sorted(c["wr"][h] for c in left)[:2]), np.mean(sorted(c["wo"][h] for c in left)[-2:]), p0]


def usable(q):
    return not (q["inn"] and q["target"] - q["score"] <= 30)


def direct(args):
    year, X, Y, yr = args
    tr, te, out = yr < year, yr == year, []
    for j in range(4):
        a = make_pipeline(StandardScaler(), LogisticRegression(C=0.1, max_iter=500)).fit(X[tr], Y[tr, j]).predict_proba(X[te])[:, 1]
        b = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.04, max_leaf_nodes=8, min_samples_leaf=150, l2_regularization=20, early_stopping=False).fit(X[tr], Y[tr, j]).predict_proba(X[te])[:, 1]
        out.append((a + b) / 2)
    return year, np.column_stack(out)


def live_curve(moments):
    """Curve v3.1 as it would have been on each day, from earlier seasons."""
    walk, out = curve.Seasons(load("ipl_json.zip")), {}
    for year, mean, sd, models in walk.years(2020, 2027):
        fit = {}
        for k, m in models.items():
            s, l = m[0], m[1]
            fit[k] = dict(intercept=float(l.intercept_[0]), mean=s.mean_.tolist(), scale=s.scale_.tolist(), coef=l.coef_[0].tolist())
        for i, q in enumerate(moments):
            if q["year"] == year:
                out[i] = lite.first_win(dict(par=q["par"], mean=mean, sd=sd, fit=fit), (q["inn"], 6 * q["n"], q["score"], q["lost"], q["target"]))
    return out


def baselines(moments):
    X, Y = np.array([plain(q) for q in moments], float), np.array([F.events(q) for q in moments], int)
    yr, ok = np.array([q["year"] for q in moments]), np.array([usable(q) for q in moments])
    P = np.full((len(moments), 4), np.nan)
    with ProcessPoolExecutor(2) as ex:
        for year, p in ex.map(direct, [(y, X[ok], Y[ok], yr[ok]) for y in range(2020, 2027)]):
            P[ok & (yr == year)] = p
    c = live_curve(moments)
    pickle.dump((P, np.array([c.get(i, np.nan) for i in range(len(moments))])), open(BASE, "wb"))


def gap(d, ids, level=0.95):
    u, ix = np.unique(ids, return_inverse=True)
    s, n, rng = np.bincount(ix, d), np.bincount(ix), np.random.default_rng(42)
    z = np.concatenate([(lambda q: s[q].sum(1) / n[q].sum(1))(rng.integers(0, len(u), (500, len(u)))) for _ in range(10)])
    return d.mean(), *np.quantile(z, [(1 - level) / 2, (1 + level) / 2])


def loss(p, y, e=0.002):
    p = np.clip(p, e, 1 - e)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def report(Q, ev, win, tot, P, V):
    ids, ok = np.array([q["id"] for q in Q]), np.array([usable(q) for q in Q])
    inn, n = np.array([q["inn"] for q in Q]), np.array([q["n"] for q in Q])
    Y, good = np.array([F.events(q) for q in Q], int), []
    print(len(Q), "moments,", len(set(ids)), "matches")
    for j, name in enumerate(NAMES):
        p, y = ev[ok, j], Y[ok, j]
        m, lo, hi = gap(loss(p, y) - loss(P[ok, j], y), ids[ok])
        o = np.argsort(p)
        e = len(o) // 10
        top, low = o[-e:], o[:e]
        good += [hi < 0.003, abs(p[top].mean() - y[top].mean()) <= 0.05] + ([abs(p.mean() - y.mean()) <= 0.015] if j in (1, 2) else [])
        print("%-12s vs direct %+.4f [%+.4f, %+.4f] | overall said %.1f%% happened %.1f%% | worried tenth %.0f%% / %.0f%% (direct %.0f%%) | calm tenth %.0f%% / %.0f%%" % (
            name, m, lo, hi, 100 * p.mean(), 100 * y.mean(), 100 * p[top].mean(), 100 * y[top].mean(), 100 * y[np.argsort(P[ok, j])[-e:]].mean(), 100 * p[low].mean(), 100 * y[low].mean()))
    k = np.array([q["win"] is not None for q in Q])
    w = np.array([q["win"] if q["win"] is not None else 0 for q in Q])
    for nm, s in (("all", k), ("first innings", k & (inn == 0)), ("chase", k & (inn == 1)), ("blend", k)):
        p = win if nm != "blend" else (win + V) / 2
        m, lo, hi = gap(loss(p[s], w[s]) - loss(V[s], w[s]), ids[s])
        if nm == "all":
            good.append(hi < 0.005)
        print("win chance, %-13s %+.4f [%+.4f, %+.4f]  simulator %.4f, live curve %.4f" % (nm, m, lo, hi, loss(p[s], w[s]).mean(), loss(V[s], w[s]).mean()))
    a, z = np.array([q["score"] + sum(x[0] for x in q["next"]) for q in Q]), None
    r = np.array([sum(x[0] for x in q["next"]) for q in Q])
    for i in (0, 1):
        s = ok & (inn == i)
        print("innings %d by phase, runs in two overs said-happened:" % (i + 1), [round(float((ev[s & m, 4] - r[s & m]).mean()), 2) for m in (n < 5, (n >= 5) & (n < 14), n >= 14)],
              "| 2+ wickets:", [round(100 * float((ev[s & m, 1] - Y[s & m, 1]).mean()), 1) for m in (n < 5, (n >= 5) & (n < 14), n >= 14)])
    return good


def run(years, models, sims=1000, **kw):
    D = pickle.load(open(F.CACHE, "rb"))
    if not BASE.exists():
        baselines(D["moments"])
    P, V = pickle.load(open(BASE, "rb"))
    ix, res = [i for i, q in enumerate(D["moments"]) if q["year"] in years], []
    for y in years:
        Q = [D["moments"][i] for i in ix if D["moments"][i]["year"] == y]
        t = time.time()
        res.append(F.forecast(models[y], D["balls"], Q, sims, **kw))
        print(y, len(Q), "moments", round(time.time() - t), "s", flush=True)
    ev, win, tot = (np.concatenate([r[j] for r in res]) for j in range(3))
    return [D["moments"][i] for i in ix], ev, win, tot, P[ix], V[ix]


if __name__ == "__main__":
    years = range(2020, 2024) if sys.argv[1] == "develop" else range(2024, 2027)
    path = Path(f"leap-results/futures-{sys.argv[1]}.pkl")
    if not path.exists():
        with ProcessPoolExecutor(2) as ex:
            pickle.dump({m["year"]: m for m in ex.map(F.learn, [(y, 4.0) for y in years])}, open(path, "wb"))
    out = report(*run(years, pickle.load(open(path, "rb"))))
    print("PASS" if all(out) else "FAIL", out)
