"""Direct model: from a row straight to ten box chances (next1.box). target='six': runs6, wkts6; target='over': runs_over_rest, wkts_over_rest.

fit(X, Y, ids, cols, use, target='six') -> model (a dict); predict(model, X, cols) -> [n x 10].
Only the columns named in `use` are read, by both parts. The training rows are whatever is
passed in: pass only years before the scoring year. Deterministic: no random split, no row
sampling; hyperparameters are fixed in PARAMS (chosen on 2020-2022, see tune.py).
"""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

import next1

PARAMS = dict(C=0.002, leaves=7, min_leaf=500, l2=10.0, lr=0.04, iters=175, mix=0.4, decay=1.0)
FLOOR = 1e-6


class Cols:
    """Allowed columns only: anything else is simply absent."""

    def __init__(self, X, cols, use):
        self.X, self.at = X, {c: i for i, c in enumerate(cols) if c in set(use)}

    def __contains__(self, c):
        return c in self.at

    def __getitem__(self, c):
        return self.X[:, self.at[c]].astype(np.float64)


def has(d, *names):
    return all(n in d for n in names)


def balls_ahead(d, target):
    """Legal balls the forecast covers: six, or what is left of this over; fewer if the innings ends."""
    most = np.maximum(6 - d["over_balls"], 1) if target == "over" and "over_balls" in d else 6
    return np.minimum(d["legal_left"], most)


def linear_features(d, n, target):
    """Hand-made features for the logistic part, on roughly unit scales."""
    f = {}
    zero = np.zeros(n)
    g = lambda c: d[c] if c in d else zero
    bowled, left = g("legal_bowled"), d["legal_left"] if "legal_left" in d else np.full(n, 120.0)
    inn, league = g("innings"), g("league")
    over = np.minimum(bowled // 6, 19)
    avail = balls_ahead(d, target) if "legal_left" in d else np.full(n, 6.0)
    f["league"], f["innings"] = league, inn
    if "legal_bowled" in d:
        for k in range(1, 20):
            f[f"over{k}"] = (over == k).astype(float)
        t = bowled / 120
        f["t"], f["t2"] = t, t * t
    if "over_balls" in d:
        for k in range(1, 7):
            f[f"ob{k}"] = (d["over_balls"] == k).astype(float)
    pp, death = (over < 6).astype(float), (over >= 16).astype(float)
    mid = 1 - pp - death
    f["league_pp"], f["league_death"] = league * pp, league * death
    f["inn_pp"], f["inn_death"] = inn * pp, inn * death
    if "legal_left" in d:
        for k in range(1, 6):
            f[f"left{k}"] = (left == k).astype(float)
        f["short"] = (6 - avail) / 6
    if "wickets" in d:
        w = d["wickets"]
        for k in range(1, 10):
            f[f"w{k}"] = (w == k).astype(float)
        f["w_pp"], f["w_mid"], f["w_death"] = w * pp / 3, w * mid / 3, w * death / 3
        f["w_t"] = w * bowled / 600
    if "par" in d:
        par = (d["par"] - 167) / 10
        f["par"], f["par_death"], f["par_pp"] = par, par * death, par * pp
    if has(d, "score", "legal_bowled"):
        par_ = d["par"] if "par" in d else np.full(n, 167.0)
        rate = (d["score"] + par_ / 120 * 24) / (bowled + 24) - par_ / 120  # runs a ball above par, shrunk
        f["rate"], f["rate_death"] = rate * 3, rate * 3 * death
    if "runs_needed" in d:
        need = d["runs_needed"]
        chase = inn
        for k in (1, 2, 3, 4, 5, 7, 9, 12, 15, 20):
            f[f"need_le{k}"] = chase * (need <= k)
        f["need30"] = chase * np.minimum(need, 30) / 15
        f["need_ball"] = chase * np.minimum(need / np.maximum(avail, 1), 6) / 3
    if "req_rate" in d:
        rr = np.where(inn == 1, np.minimum(d["req_rate"], 36), 0)
        f["rr"] = rr / 6
        f["rr2"] = inn * ((rr - 9) / 6) ** 2
        f["rr_hi"] = np.maximum(rr - 12, 0) / 6
        f["rr_lo"] = inn * np.maximum(7 - rr, 0) / 3
        f["rr_death"] = rr * death / 6
        if "wickets" in d:
            f["rr_w"] = rr * d["wickets"] / 30
    for c, s in (("runs_l6", 6), ("runs_l12", 10), ("wkts_l6", 1), ("wkts_l12", 1)):
        if c in d:
            f[c] = d[c] / s
    for who in ("str", "non"):
        if has(d, f"{who}_faced", f"{who}_runs"):
            faced, runs = d[f"{who}_faced"], d[f"{who}_runs"]
            f[f"{who}_new"] = (faced == 0).astype(float)
            f[f"{who}_logf"] = np.log1p(faced) / 2
            sr = (runs + 8 * 1.25) / (faced + 8) - 1.25
            f[f"{who}_sr"], f[f"{who}_sr_death"] = sr * 2, sr * 2 * death
    if "since_wkt" in d:
        f["since"] = np.log1p(d["since_wkt"]) / 2
    for c in ("new_batter_unknown", "striker_known", "partner_known", "over_begun", "free_hit"):
        if c in d:
            f[c] = d[c]
    for c, s in (("str_bat_runs", 8), ("str_bat_out", 80), ("non_bat_runs", 8), ("non_bat_out", 80), ("bowl_runs", 8),
                 ("bowl_out", 80), ("bowl_runs_m", 8), ("bowl_out_m", 80), ("match_runs", 8), ("match_out", 80),
                 ("special_runs", 8), ("special_out", 80)):
        if c in d:
            v = d[c] * s
            f[c], f[c + "_death"] = v, v * death
    if "bowlers_averaged" in d:
        f["bowlers_averaged"] = d["bowlers_averaged"] / 4
    for c in ("dots_l6", "bounds_l6", "extras_l6", "dots_l12", "bounds_l12", "extras_l12"):
        if c in d:
            f[c] = d[c] / (3 if c.endswith("l6") else 6)
    for s in ("l6", "l12"):
        if has(d, f"mishits_{s}", f"known_{s}"):
            f[f"mis_{s}"] = 3 * (d[f"mishits_{s}"] + 1.5) / (d[f"known_{s}"] + 6)
    for who in ("str", "non"):
        if has(d, f"{who}_balls_l6", f"{who}_runs_l6", f"{who}_dots_l6"):
            b = d[f"{who}_balls_l6"]
            f[f"{who}_run6"] = (d[f"{who}_runs_l6"] + 5) / (b + 4) - 1.25
            f[f"{who}_dot6"] = (d[f"{who}_dots_l6"] + 1.5) / (b + 4)
        if has(d, f"{who}_mishits_l6", f"{who}_known_l6"):
            f[f"{who}_mis6"] = (d[f"{who}_mishits_l6"] + 1) / (d[f"{who}_known_l6"] + 4)
    if "spell_vs_expected" in d:
        f["spell_sur"] = d["spell_vs_expected"] * 5
    if "spell_balls" in d:
        f["spell_balls"] = d["spell_balls"] / 12
    for c, s in (("over_runs", 6), ("last_runs", 3), ("last_mishit", 1), ("last_known", 1), ("last_wkt", 1)):
        if c in d:
            f[c] = d[c] / s
    return np.column_stack(list(f.values()))


def tree_features(d, n, target):
    """The allowed columns as they are, plus a few limits the trees would otherwise have to find."""
    f = [d[c] for c in d.at]
    if "legal_left" in d:
        avail = balls_ahead(d, target)
        f.append(avail)
        if "runs_needed" in d:
            chase = d["innings"] == 1
            f.append(np.where(chase, d["runs_needed"] / np.maximum(avail, 1), -1))
    if has(d, "score", "legal_bowled", "par"):
        f.append((d["score"] + d["par"] / 5) / (d["legal_bowled"] + 24) - d["par"] / 120)
    return np.column_stack(f).astype(np.float32)


def weights(ids, decay):
    """Each match weighs the same, as in the scoring; mean weight 1. decay < 1 favours recent years."""
    _, inv = np.unique([f"{i[0]} {i[1]}" for i in ids], return_inverse=True)
    w = 1.0 / np.bincount(inv)[inv]
    year = np.array([i[2] for i in ids])
    w *= decay ** (year.max() - year)
    return w / w.mean()


def fit_linear(X, y, w, cols, use, C, target="six"):
    F = linear_features(Cols(X, cols, use), len(X), target)
    mu, sd = F.mean(0), F.std(0)
    sd = np.where(sd < 0.05, 0.05, sd)  # rare indicators are not blown up
    F -= mu
    F /= sd
    m = LogisticRegression(C=C, max_iter=600, tol=2e-4).fit(F, y, sample_weight=w)
    return dict(m=m, mu=mu, sd=sd)


def predict_linear(part, X, cols, use, target="six"):
    F = linear_features(Cols(X, cols, use), len(X), target)
    F -= part["mu"]
    F /= part["sd"]
    return full(part["m"].predict_proba(F), part["m"].classes_)


def fit_trees(X, y, w, cols, use, p, target="six"):
    m = HistGradientBoostingClassifier(learning_rate=p["lr"], max_iter=p["iters"], max_leaf_nodes=p["leaves"],
                                       min_samples_leaf=p["min_leaf"], l2_regularization=p["l2"],
                                       early_stopping=False, random_state=0)
    return m.fit(tree_features(Cols(X, cols, use), len(X), target), y, sample_weight=w)


def full(p, classes):
    out = np.zeros((len(p), 10))
    out[:, classes] = p
    return out


def tidy(p):
    p = np.maximum(p, FLOOR)
    return p / p.sum(1, keepdims=True)


def fit(X, Y, ids, cols, use, target="six", params=None):
    p = {**PARAMS, **(params or {})}
    r, k = dict(six=(0, 1), over=(3, 4))[target]  # places in ycols
    y = next1.box(Y[:, r], Y[:, k])
    w = weights(ids, p["decay"])
    return dict(use=list(use), params=p, target=target,
                lin=fit_linear(X, y, w, cols, use, p["C"], target),
                trees=fit_trees(X, y, w, cols, use, p, target))


def predict(model, X, cols):
    use, mix, target = model["use"], model["params"]["mix"], model["target"]
    a = predict_linear(model["lin"], X, cols, use, target)
    t = model["trees"]
    b = full(t.predict_proba(tree_features(Cols(X, cols, use), len(X), target)), t.classes_)
    return tidy((1 - mix) * a + mix * b)
