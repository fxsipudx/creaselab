import numpy as np
from datetime import datetime
from scipy.special import expit
from numpy.polynomial.hermite import hermgauss
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def predict(train, test):
    def dt(r):
        return datetime.fromisoformat(str(r["date"]).replace("Z", "+00:00"))

    def xm(rows):
        z = np.asarray([r["x"] for r in rows], dtype=float)
        if z.ndim != 2 or z.shape[1] != 17:
            raise ValueError("x must have length 17")
        return z

    def af(r):
        if r["first"] not in r["teams"]:
            raise ValueError("first must be one of teams")
        return r["teams"][0] == r["first"]

    def oh(v):
        return np.eye(11)[np.clip(np.asarray(v, dtype=int), 0, 10)]

    tr = [r for r in train if r.get("eligible")]
    if not tr:
        raise ValueError("no eligible training rows")
    if not test:
        return []
    if max(dt(r) for r in tr) >= min(dt(r) for r in test):
        raise ValueError("max train date must be before min test date")
    x, xt = xm(tr), xm(test)
    par = np.asarray([r["par"] for r in tr], dtype=float)
    pt = np.asarray([r["par"] for r in test], dtype=float)
    res = np.asarray([r["score"] for r in tr], dtype=float) - par
    y = np.asarray([r["y"] for r in tr], dtype=int)
    mean_model = make_pipeline(StandardScaler(), Ridge(alpha=500.0))
    years = np.array([int(str(r["date"])[:4]) for r in tr])
    unique_years = np.unique(years)
    var_model = make_pipeline(StandardScaler(), Ridge(alpha=1500.0))
    if len(unique_years) == 1:
        var_model.fit(x, np.full(len(tr), res.var()))
    else:
        oof_x = []
        oof_se = []
        for year in unique_years[1:]:
            past = years < year
            current = years == year
            mean_model.fit(x[past], res[past])
            errors = res[current] - mean_model.predict(x[current])
            oof_x.extend(x[current])
            oof_se.extend(errors**2)
        var_model.fit(np.asarray(oof_x), np.asarray(oof_se))
    mean_model.fit(x, res)
    mu = pt + mean_model.predict(xt)
    sd = np.sqrt(np.clip(var_model.predict(xt), 18.0**2, 55.0**2))
    qs = (0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95)
    qm = []
    for q in qs:
        g = GradientBoostingRegressor(
            loss="quantile",
            alpha=q,
            n_estimators=40,
            max_depth=2,
            learning_rate=0.05,
            min_samples_leaf=30,
            random_state=0,
        )
        qm.append(g.fit(x, res))
    qr = np.sort(np.asarray([m.predict(xt) for m in qm]), axis=0)
    qg = qr + pt
    sw = np.where(np.asarray([af(r) for r in tr], dtype=bool), 1 - y, y)
    z = np.column_stack((x, res))
    zs = StandardScaler().fit(z)
    lr = LogisticRegression(C=0.05).fit(zs.transform(z), sw)
    beta = lr.coef_[0] / zs.scale_
    i0 = float(lr.intercept_[0])
    if beta[-1] >= 0:
        raise ValueError("chase probability must decrease with the target")
    intercept = float(i0 - np.dot(zs.mean_, beta))
    slope = float(beta[-1])
    base = intercept + xt.dot(beta[:-1])
    nodes, weights = hermgauss(41)
    weights = weights / np.sqrt(np.pi)
    k = min(100, len(tr))
    ws = StandardScaler().fit(x)
    wx, wxt = ws.transform(x), ws.transform(xt)
    w1m = KNeighborsRegressor(n_neighbors=k).fit(wx, oh([r["w1"] for r in tr]))
    w2m = KNeighborsRegressor(n_neighbors=k).fit(wx, oh([r["w2"] for r in tr]))
    w1p = np.maximum(w1m.predict(wxt), 0.0)
    w2p = np.maximum(w2m.predict(wxt), 0.0)
    w1p /= w1p.sum(axis=1, keepdims=True)
    w2p /= w2p.sum(axis=1, keepdims=True)
    out = []
    for i, r in enumerate(test):
        lp = float(base[i])
        gs = mu[i] + np.sqrt(2.0) * sd[i] * nodes
        p2n = float(np.dot(weights, expit(lp + slope * (gs - pt[i]))))
        p2q = float(np.mean(expit(lp + slope * (qg[:, i] - pt[i]))))
        pn, pq = (1.0 - p2n, 1.0 - p2q) if af(r) else (p2n, p2q)
        curve = {
            t: float(expit(lp + slope * ((t - 1) - pt[i])))
            for t in (140, 160, 180, 200, 220)
        }
        out.append(
            {
                "normal": float(pn),
                "quantile": float(pq),
                "mean": float(mu[i]),
                "sd": float(sd[i]),
                "q10grid": [float(v) for v in qg[:, i]],
                "logit_at_par": lp,
                "slope": slope,
                "chase_curve": curve,
                "w1_probs": [float(v) for v in w1p[i]],
                "w2_probs": [float(v) for v in w2p[i]],
            }
        )
    return out
