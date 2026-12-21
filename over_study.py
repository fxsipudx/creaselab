"""Conditional choice and probability-weighted next-over forecasts."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from cricket import load
from over_data import stream
from scoreboard import LEAGUES


def softmax(scores, start):
    sizes = np.diff(np.r_[start, len(scores)])
    weights = np.exp(scores - np.repeat(np.maximum.reduceat(scores, start), sizes))
    return weights / np.repeat(np.add.reduceat(weights, start), sizes)


def fit_choice(x, start, truth):
    scaler = StandardScaler().fit(x)
    train = scaler.transform(x)

    def objective(beta):
        p = softmax(train @ beta, start)
        loss = -np.log(p[truth].clip(1e-300)).sum() + 5 * beta @ beta
        p[truth] -= 1
        return loss, train.T @ p + 10 * beta

    result = minimize(objective, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B")
    if not result.success:
        raise ValueError(result.message)
    return scaler, result.x


def choice(x, start, selected, split):
    stop = start[split]
    scaler, beta = fit_choice(x[:stop], start[:split], selected[:split])
    return softmax(scaler.transform(x[stop:]) @ beta, start[split:] - stop)


def outcome_predictions(design, selected, split, offset, runs, wickets):
    """Train on observed choices; score every candidate in the next season."""
    for target, y, estimator in (
        ("runs", runs, Ridge(alpha=100)),
        ("wicket", wickets, LogisticRegression(C=0.01, max_iter=1000)),
    ):
        model = make_pipeline(StandardScaler(), estimator)
        model.fit(design[selected[:split]], y[:split])
        test = design[offset:]
        if target == "runs":
            yield target, model.predict(test).clip(0)
        else:
            yield target, model.predict_proba(test)[:, 1]


def fold(rows, split):
    _, keys, state, options, label, runs, wickets = zip(*rows)
    sizes = np.array(list(map(len, options)))
    start = np.cumsum(sizes) - sizes
    selected = start + label
    x = np.vstack(options)
    s = np.repeat(np.stack(state), sizes, axis=0)
    offset = start[split]
    within = start[split:] - offset
    correct = selected[split:] - offset
    output = [
        dict(id=k[0], innings=k[1] + 1, over=k[2] + 1, label=int(j), runs=r, wicket=w)
        for k, j, r, w in zip(
            keys[split:], label[split:], runs[split:], wickets[split:]
        )
    ]
    probs = {}
    for name, width in (("rotation", 6), ("detail", 14), ("full", 17)):
        p = choice(x[:, :width], start, selected, split)
        probs[name] = p
        for row, values in zip(output, np.split(p, within[1:]), strict=True):
            row[name] = values.tolist()
    for name, width in (("state", 0), ("bowler", 14), ("pair", 17)):
        design = np.column_stack((s, x[:, :width]))
        for target, pred in outcome_predictions(
            design, selected, split, offset, runs, wickets
        ):
            variants = {
                name: np.add.reduceat(
                    pred * probs["detail" if name == "bowler" else "full"], within
                )
            }
            if name == "pair":
                variants["announced"] = pred[correct]
                variants["simple"] = np.add.reduceat(pred * probs["rotation"], within)
                variants["fixed"] = np.add.reduceat(pred * probs["detail"], within)
            for key, values in variants.items():
                for row, value in zip(output, values, strict=True):
                    row[key + "_" + target] = float(value)
    return output


def metrics(records):
    ids, inv, n = np.unique(
        [r["id"] for r in records], return_inverse=True, return_counts=True
    )
    years = np.zeros(len(ids), int)
    years[inv] = [r["year"] for r in records]

    def avg(v):
        return np.bincount(inv, weights=v) / n

    def delta(a, b):
        diff = a - b
        rng = np.random.default_rng(42)
        draws = sum(
            rng.choice(diff[years == y], (10000, sum(years == y))).sum(axis=1)
            for y in np.unique(years)
        ) / len(ids)
        return dict(delta=diff.mean(), ci95=np.quantile(draws, [0.025, 0.975]).tolist())

    losses = {}
    report = dict(matches=len(ids), overs=len(records), selection={})
    for key in ("rotation", "detail", "full"):
        losses[key] = avg([-np.log(max(1e-15, r[key][r["label"]])) for r in records])
        report["selection"][key] = dict(
            loss=losses[key].mean(),
            accuracy=avg([np.argmax(r[key]) == r["label"] for r in records]).mean(),
            named_hit=avg(
                [np.argmax(r[key]) == r["label"] < len(r[key]) - 1 for r in records]
            ).mean(),
        )
    report["primary"] = delta(losses["full"], losses["rotation"])
    for key in ("state", "bowler", "simple", "fixed", "pair", "announced"):
        sq = avg([(r["runs"] - r[key + "_runs"]) ** 2 for r in records])
        loss = avg(
            [
                -np.log(
                    max(
                        1e-15,
                        r[key + "_wicket"] if r["wicket"] else 1 - r[key + "_wicket"],
                    )
                )
                for r in records
            ]
        )
        report[key] = dict(rmse=np.sqrt(sq.mean()), wicket_loss=loss.mean())
        if key == "state":
            base_sq, base_loss = sq, loss
        if key == "pair":
            report["pair_vs_state"] = dict(
                mse=delta(sq, base_sq), wicket=delta(loss, base_loss)
            )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=LEAGUES, default="ipl")
    parser.add_argument("--out", type=Path, default=Path("over-results"))
    args = parser.parse_args()
    data = list(stream(load(args.league + "_json.zip")))
    years = np.array([r[0] for r in data])
    records = []
    with threadpool_limits(1):
        for yr in sorted(set(years)):
            if 2018 <= yr <= 2026:
                result = fold(data[: sum(years <= yr)], sum(years < yr))
                records.extend(dict(r, year=int(yr)) for r in result)
    out = args.out / args.league
    report = metrics(records)
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in (("predictions", records), ("metrics", report)):
        (out / (name + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")
    print(args.league, report["primary"])
