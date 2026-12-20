import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from cricket import load, replay
from metrics import evaluate


def predict(history, fixtures, mode, calibrate=True):
    x = np.stack([r[mode] for r in history])
    y = np.array([r["y"] for r in history])
    z = np.stack([r[mode] for r in fixtures])
    k = 4 if mode == "post" else 2
    variants = dict(team=slice(k), adjusted=slice(k + 6),
                    raw=np.r_[:k, k+6:k+12], cumulative=np.r_[:k, k+12:k+18],
                    trees=slice(k + 6))
    predictions = [dict(coin=0.5, elo=r["elo"]) for r in fixtures]
    for name, cols in variants.items():
        if not calibrate and name != "adjusted":
            continue
        model = (GradientBoostingClassifier(n_estimators=40, learning_rate=.04,
                                            max_depth=2, min_samples_leaf=40, random_state=42)
                 if name == "trees" else
                 make_pipeline(StandardScaler(), LogisticRegression(C=.002, fit_intercept=False)))
        # Swap teams to enforce complementary probabilities, even for trees.
        model.fit(np.vstack([x, -x])[:, cols], np.r_[y, 1-y])
        p = (model.predict_proba(z[:, cols])[:, 1] + model.predict_proba(-z[:, cols])[:, 0]) / 2
        for output, value in zip(predictions, p):
            output[name] = float(value)
    if calibrate:
        # Estimate a shrinkage weight only from previous out-of-season predictions.
        margins = []
        for year in sorted({r["date"][:4] for r in history if r["date"] >= "2013"}):
            prior = [r for r in history if r["date"][:4] < year]
            fold = [r for r in history if r["date"][:4] == year]
            if prior:
                values = predict(prior, fold, mode, calibrate=False)
                margins.extend((2*r["y"]-1)*(p["adjusted"]-.5) for r, p in zip(fold, values))
        m = np.array(margins)
        loss = lambda w: -np.log(.5 + w*m).sum()
        optimum = minimize_scalar(loss, bounds=(0, 1), method="bounded")
        weight = min([0., 1., optimum.x], key=loss)
        for output in predictions:
            output["calibrated"] = .5 + weight*(output["adjusted"]-.5)
    return predictions


def backtest(matches, holdout, folder):
    _, rows = replay(matches, "2027" if holdout else "2026")
    folder.mkdir(exist_ok=False)
    for mode in ("post", "pre"):
        forecasts, by_year = [], {}
        for year in (["2026"] if holdout else map(str, range(2018, 2026))):
            train = [r for r in rows if r["date"][:4] < year]
            test = [r for r in rows if r["date"][:4] == year]
            if not test or max(r["date"] for r in train) >= min(r["date"] for r in test):
                raise ValueError("Incomplete or invalid split")
            results = [{**{k: r[k] for k in ("date", "id", "through", "teams", "y")}, "probs": p}
                       for r, p in zip(test, predict(train, test, mode))]
            by_year[year] = evaluate(results)
            forecasts.extend(results)
        report = {"pooled": evaluate(forecasts), "seasons": by_year}
        for suffix, data in [("metrics", report), ("predictions", forecasts)]:
            (folder / f"{mode}_{suffix}.json").write_text(json.dumps(data, indent=2, allow_nan=False))
        print(mode, len(forecasts), {key: round(float(np.mean([
            -np.log(r["probs"][key] if r["y"] else 1-r["probs"][key]) for r in forecasts])), 5)
            for key in forecasts[0]["probs"]})


def upcoming(matches, f):
    date.fromisoformat(f["date"])
    state, rows = replay(matches, f["date"])
    a, b = f["teams"]
    if a == b or {a, b} - set(state.last):
        raise ValueError("Use two distinct canonical franchise names")
    post = "xi" in f
    if post:
        if (f.get("toss") not in (a, b) or f.get("decision") not in ("bat", "field")
                or set(f["xi"]) != {a, b} or any(len(p) != 11 for p in f["xi"].values())
                or len(set(f["xi"][a] + f["xi"][b])) != 22):
            raise ValueError("Supply toss, decision and 22 distinct Cricsheet IDs")
    mode = "post" if post else "pre"
    row = {mode: state.features(f, post), "elo": state.prob(a, b)}
    history = [r for r in rows if r["date"][:4] < f["date"][:4]]
    probs = predict(history, [row], mode)[0]
    return dict(mode=mode, through=state.through, probabilities={
        name: {a: p, b: 1-p} for name, p in probs.items()},
        unrated=[p for xi in f.get("xi", {}).values() for p in xi if p not in state.players])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["validate", "holdout", "predict"])
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--archive", type=Path, default=Path("ipl_json.zip"))
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    matches = load(args.archive)
    if args.action == "predict":
        if not args.fixture:
            parser.error("predict requires --fixture")
        print(json.dumps(upcoming(matches, json.loads(args.fixture.read_text())), indent=2))
    else:
        folder = args.out or Path(args.action)
        backtest(matches, args.action == "holdout", folder)
        sources = [args.archive, *Path(".").glob("*.py")]
        (folder / "manifest.json").write_text(json.dumps({
            p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}, indent=2))
