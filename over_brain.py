"""Next-over runs and wickets by bowler. See docs/research/over-brain.md."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor

from companion import curve, ratings
from cricket import load

CREDIT = ratings.CREDIT
# A player with no record is a below-average batter or bowler, as debutants are.
NEW = dict(bat_runs=-0.12, bat_out=0.012, bowl_runs=0.06, bowl_out=-0.004)


def look(r, field, player, h):
    k = r["players"].get(player)
    seen = r[field.split("_")[0] + "_balls"][k] if k is not None else 0
    return r[field][k, h] if seen else NEW[field]


def overs(league, balls, fits, start=2018):
    matches = load(f"{league}_json.zip")
    par_on = curve.par_clock(matches)
    out = []
    for mid, m in matches:
        info, year = m["info"], int(m["info"]["dates"][0][:4])
        inns = [i for i in m["innings"] if not i.get("super_over")][:2]
        if year < start or len(inns) < 2 or info["outcome"].get("method") or inns[1].get("target", {}).get("overs") != 20:
            continue
        if year not in fits:
            fits[year] = ratings.fit(balls, f"{year}-01-01")
        r, reg, par = fits[year], info["registry"]["people"], par_on(info["dates"][0])
        target = None
        for k, inn in enumerate(inns):
            score = lost = 0
            faced, last, pair = defaultdict(int), [], []
            for o in inn["overs"]:
                n, h, d = o["over"], ratings.phase(o["over"]), o["deliveries"]
                if n >= 2 and score < (target or 10**9) and lost < 10:
                    who = reg[d[0]["bowler"]]
                    bat = lambda f: float(np.mean([look(r, f, p, h) for p in pair])) if pair else NEW[f] / 2
                    need = (target - score) / (20 - n) if target else 0.0
                    mine = [b for b in d if reg[b["bowler"]] == who]
                    out.append(dict(
                        league=league, id=mid, year=year, h=h, over=n, innings=k, pair=len(pair), bowler=who,
                        x=[n, k, lost, score / n, need, sum(last[-2:]), np.mean([min(faced[p], 40) for p in pair] or [0]), par, len(pair)],
                        br=bat("bat_runs"), bo=bat("bat_out"), wr=look(r, "bowl_runs", who, h), wo=look(r, "bowl_out", who, h),
                        runs=sum(b["runs"]["total"] for b in d), wicket=int(any(w["kind"] in CREDIT for b in mine for w in b.get("wickets", []))), balls=len(d),
                    ))
                got = 0
                for b in d:
                    got += b["runs"]["total"]
                    if "wides" not in b.get("extras", {}):
                        faced[reg[b["batter"]]] += 1
                    gone = {reg[w["player_out"]] for w in b.get("wickets", [])}
                    lost += sum(w["kind"] not in ("retired hurt", "retired not out") for w in b.get("wickets", []))
                    pair = [p for p in (reg[b["batter"]], reg[b["non_striker"]]) if p not in gone]
                score += got
                last.append(got)
            target = score + inn.get("penalty_runs", {}).get("post", 0) + 1
    return out


def by_phase(rows, *names):
    h = np.array([r["h"] for r in rows])
    return np.column_stack([np.array([r[n] for r in rows]) * (h == p) for n in names for p in range(3)])


def linear(x, y, w, ridge):
    return np.linalg.solve((x * w[:, None]).T @ x + ridge * np.eye(x.shape[1]), (x * w[:, None]).T @ y)


def logistic(x, off, y, ridge):
    b = np.zeros(x.shape[1])
    for _ in range(30):
        q = 1 / (1 + np.exp(-off - x @ b))
        step = np.linalg.solve((x * (q * (1 - q))[:, None]).T @ x + ridge * np.eye(len(b)), x.T @ (q - y) + ridge * b)
        b -= step
        if np.abs(step).max() < 1e-9:
            break
    return b


def state_models(x, y, wicket):
    a = HistGradientBoostingRegressor(max_iter=90, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=200, l2_regularization=30, random_state=0).fit(x, y)
    b = HistGradientBoostingClassifier(max_iter=60, learning_rate=0.05, max_leaf_nodes=6, min_samples_leaf=400, l2_regularization=50, random_state=0).fit(x, wicket)
    return a, b


def logit(p):
    return np.log(p / (1 - p))


def season(rows, year):
    """Fit on earlier seasons. State residuals are out of fold, so ratings get fair weights."""
    train, test = [r for r in rows if r["year"] < year], [r for r in rows if r["year"] == year]
    x, y, z = (np.array([r[k] for r in train], float) for k in ("x", "runs", "wicket"))
    fold = np.unique([r["id"] for r in train], return_inverse=True)[1] % 5
    base, prob = np.zeros(len(y)), np.zeros(len(y))
    for f in range(5):
        a, b = state_models(x[fold != f], y[fold != f], z[fold != f])
        base[fold == f], prob[fold == f] = a.predict(x[fold == f]), b.predict_proba(x[fold == f])[:, 1]
    a, b = state_models(x, y, z)
    tx = np.array([r["x"] for r in test], float)
    s, p = a.predict(tx), b.predict_proba(tx)[:, 1]
    one = np.ones(len(y))
    out = dict(S=(s, p))
    for name, runs, falls in (("B", ("br",), ("bo",)), ("W", ("br", "wr"), ("bo", "wo"))):
        cr = linear(by_phase(train, *runs), y - base, one, 0.5)
        cw = logistic(by_phase(train, *falls), logit(prob), z, 0.02)
        out[name] = (s + by_phase(test, *runs) @ cr, 1 / (1 + np.exp(-logit(p) - by_phase(test, *falls) @ cw)))
        if name == "W":
            out["bowler"] = by_phase(test, "wr") @ cr[3:]
            out["weights"] = dict(runs=cr.round(2).tolist(), wicket=cw.round(2).tolist())
    return test, out


def interval(rows, value):
    ids, inv = np.unique([r["id"] for r in rows], return_inverse=True)
    v = np.bincount(inv, value) / np.bincount(inv)
    rng = np.random.default_rng(42)
    lo, hi = np.quantile([v[rng.integers(0, len(v), len(v))].mean() for _ in range(5000)], [0.025, 0.975])
    return dict(change=round(float(v.mean()), 5), ci95=[round(float(lo), 5), round(float(hi), 5)], matches=len(v))


def main():
    balls, fits = ratings.Balls(), {}
    rows = overs("ipl", balls, fits) + overs("bbl", balls, fits)
    test, parts = [], defaultdict(list)
    for year in range(2020, 2027):
        t, o = season(rows, year)
        test += t
        for k in "SBW":
            parts[k + "r"].append(o[k][0])
            parts[k + "p"].append(o[k][1])
        parts["bowler"].append(o["bowler"])
        print(year, len(t), o["weights"], flush=True)
    q = {k: np.concatenate(v) for k, v in parts.items()}
    y, z = np.array([r["runs"] for r in test], float), np.array([r["wicket"] for r in test], float)
    ll = lambda p: -np.where(z == 1, np.log(p), np.log(1 - p))
    league = np.array([r["league"] for r in test])
    report = {}
    for name in ("ipl", "bbl"):
        m = league == name
        sub = [r for r, keep in zip(test, m) if keep]
        res, part = (y - q["Br"])[m], q["bowler"][m]
        cp = part - part.mean()
        slope = [float((cp * res).sum() / (cp**2).sum())]
        ids, inv = np.unique([r["id"] for r in sub], return_inverse=True)
        num, den, rng = np.bincount(inv, cp * res), np.bincount(inv, cp**2), np.random.default_rng(1)
        draws = [(num[i].sum() / den[i].sum()) for i in (rng.integers(0, len(ids), len(ids)) for _ in range(3000))]
        third = np.quantile(q["Wp"][m] - q["Bp"][m], [1 / 3, 2 / 3])
        lift = q["Wp"][m] - q["Bp"][m]
        report[name] = dict(
            overs=int(m.sum()), runs_mse={k: round(float(((y - q[k + "r"])[m] ** 2).mean()), 3) for k in "SBW"}, wicket_loss={k: round(float(ll(q[k + "p"])[m].mean()), 5) for k in "SBW"},
            runs_W_minus_B=interval(sub, ((y - q["Wr"]) ** 2 - (y - q["Br"]) ** 2)[m]), runs_B_minus_S=interval(sub, ((y - q["Br"]) ** 2 - (y - q["Sr"]) ** 2)[m]),
            wicket_W_minus_B=interval(sub, (ll(q["Wp"]) - ll(q["Bp"]))[m]),
            honesty=[round(slope[0], 2), *(round(float(v), 2) for v in np.quantile(draws, [0.025, 0.975]))],
            spread_runs=[round(float(v), 2) for v in np.quantile(part, [0.05, 0.5, 0.95])], spread_wicket=[round(float(v), 3) for v in np.quantile(q["Wp"][m], [0.05, 0.5, 0.95])],
            wicket_by_bowler_third=[dict(said=round(float(q["Wp"][m][k].mean()), 3), was=round(float(z[m][k].mean()), 3)) for k in (lift <= third[0], (lift > third[0]) & (lift <= third[1]), lift > third[1])],
        )
    Path("over-brain.json").write_text(json.dumps(report, indent=1))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
