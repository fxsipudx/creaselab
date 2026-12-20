from datetime import datetime

import numpy as np
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge


def _iso(value):
    return datetime.fromisoformat(str(value).replace("Z", "+00:00"))


def forecast(games):
    ordered = sorted(games, key=lambda g: _iso(g["date"]))
    years = sorted({g["year"] for g in ordered if g["year"] >= 2019})
    for year in years:
        train = [g for g in ordered if 2016 <= g["year"] < year]
        rows, outcomes = [], []
        for game in train:
            rows.extend(game["x"])
            outcomes.extend(np.asarray(game["y"], dtype=float))
        if not rows:
            continue
        vectorizer = DictVectorizer(sparse=True)
        model = Ridge(alpha=30, solver="lsqr", tol=1e-5)
        matrix = vectorizer.fit_transform(rows)
        model.fit(matrix, np.asarray(outcomes, dtype=float))
        for game in ordered:
            if game["year"] == year:
                game["pred"] = model.predict(vectorizer.transform(game["x"]))
    return games


def snapshot(g, cut):
    y = np.asarray(g["y"], dtype=float)
    legal = np.asarray(g["legal"], dtype=int)
    if cut == 20:
        n = len(y)
    else:
        hits = np.flatnonzero(np.cumsum(legal) == 6 * cut)
        if len(hits) == 0:
            return None
        n = int(hits[0]) + 1
        if n >= len(y):
            return None
    if n == 0 or "pred" not in g or len(g["pred"]) < n:
        return None
    pred = np.asarray(g["pred"], dtype=float)
    diff = y[:n] - pred[:n]
    target = y[n:].sum(axis=0) if n < len(y) else np.asarray(g["chase"], dtype=float)
    k = min(n, 36)
    return {
        "id": g["id"],
        "date": g["date"],
        "end": g["end"],
        "year": g["year"],
        "cut": cut,
        "n": n,
        "base": g["base"],
        "target": target,
        "score": float(y[:n, 0].sum()),
        "wickets": float(y[:n, 2].sum()),
        "delta": diff.sum(axis=0) / n,
        "early": diff[:k].mean(axis=0),
    }


def snapshots(games, cut):
    rows = []
    ordered = sorted(
        (g for g in games if g["year"] >= 2019), key=lambda g: _iso(g["date"])
    )
    for game in ordered:
        row = snapshot(game, cut)
        if row is not None:
            rows.append(row)
    rng = np.random.default_rng(42)
    result = []
    for row in rows:
        earlier = [r for r in rows if _iso(r["end"]) < _iso(row["date"])]
        if len(earlier) < 10:
            continue
        earlier.sort(
            key=lambda r: abs(r["score"] - row["score"])
            + 6 * abs(r["wickets"] - row["wickets"])
        )
        donor = earlier[int(rng.integers(0, 10))]
        row = dict(row)
        row["fake_delta"] = donor["delta"]
        row["fake_early"] = donor["early"]
        row["donor_id"] = donor["id"]
        result.append(row)
    return result
