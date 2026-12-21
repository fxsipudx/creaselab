"""Score only observed next-over choices; never impute unplayed outcomes."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from over_scenarios import History, fit_predict, panel
from scoreboard import LEAGUES


def losses(y, p):
    prob = p[:, :, 1].clip(1e-12, 1 - 1e-12)
    logloss = -np.where(y[:, :, 1], np.log(prob), np.log1p(-prob))
    mse = (p[:, :, 0] - y[:, :, 0]) ** 2
    return np.column_stack(
        (mse[:, 0], logloss[:, 0], mse[:, 1:].mean(axis=1), logloss[:, 1:].mean(axis=1))
    )


def score(league):
    rows = list(panel(load(league + "_json.zip"), History()))
    x = np.asarray([r[3] for r in rows])
    y = np.asarray([r[4] for r in rows])
    start = np.array([int(r[1][:4]) for r in rows])
    end = np.array([int(r[2][:4]) for r in rows])
    support = np.array([r[5] for r in rows])
    games = defaultdict(list)
    total = 0
    for year in range(2018, 2027):
        train = end < year
        total += int((start == year).sum())
        test = np.flatnonzero((start == year) & support)
        if not len(test):
            continue
        if not train.any():
            print(league, year, "no earlier eligible training rows; withheld", len(test))
            continue
        values = np.stack(
            [
                losses(
                    y[test],
                    fit_predict(x[train], y[train], x[test], x.shape[-1] - omit),
                )
                for omit in (10, 4, 0)
            ],
            axis=1,
        )
        for i, v in zip(test, values, strict=True):
            games[league, year, rows[i][0]].append(v)
    return games, total


def summary(games, total):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    delta = np.diff(means, axis=1)
    draws = bootstrap(games) @ delta.reshape(len(games), -1) / len(games)
    intervals = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 2, 4)
    return dict(
        matches=len(games),
        eligible=total,
        supported=sum(map(len, games.values())),
        scores=means.mean(axis=0).tolist(),
        changes=delta.mean(axis=0).tolist(),
        low=intervals[0].tolist(),
        high=intervals[1].tolist(),
        passed=(intervals[1, :, :2] < 0).all(axis=1).tolist(),
    )


if __name__ == "__main__":
    combined = {}
    total = 0
    report = {}
    with threadpool_limits(1):
        for league in LEAGUES:
            games, n = score(league)
            combined.update(games)
            total += n
            report[league] = summary(games, n)
            print(
                league,
                report[league]["supported"],
                report[league]["passed"],
                flush=True,
            )
        report["pooled"] = summary(combined, total)
    Path("scenario-metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["pooled"])
