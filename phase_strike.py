"""Paired phase and opening-strike ablations on the original scenario sample."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from over_scenarios import History, fit_predict, panel
from scenario_study import losses
from scoreboard import LEAGUES


def score(league):
    rows = list(panel(load(league + "_json.zip"), History(), audit=True))
    flat = np.asarray([r[3] for r in rows])[:, :, :-4]
    both = np.asarray([r[6] for r in rows])[:, :, :-4]
    strike = np.concatenate([flat, both[:, :, -1:]], axis=2)
    y = np.asarray([r[4] for r in rows])
    start = np.array([int(r[1][:4]) for r in rows])
    end = np.array([int(r[2][:4]) for r in rows])
    support = np.array([r[5] for r in rows])
    games = defaultdict(list)
    counts = np.zeros(5, dtype=int)
    for year in range(2018, 2027):
        train = end < year
        test = np.flatnonzero((start == year) & support)
        if not len(test) or not train.any():
            continue
        scores = np.stack(
            [
                losses(y[test], fit_predict(x[train], y[train], x[test], x.shape[-1]))
                for x in (flat, both[:, :, :-1], strike, both)
            ],
            axis=1,
        )
        for i, v in zip(test, scores, strict=True):
            r = rows[i]
            games[league, year, r[0]].append(v)
            known, correct, a, b = r[7:]
            counts += [1, known, correct, a if known else 0, b if known else 0]
    return games, counts


def summary(games, counts, ref):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    if len(games) != ref["matches"] or int(counts[0]) != ref["supported"]:
        raise ValueError("Different panel")
    np.testing.assert_allclose(
        means[:, 0].mean(axis=0), ref["scores"][1], rtol=0, atol=1e-10
    )
    delta = means[:, 1:] - means[:, :1]
    draws = bootstrap(games) @ delta.reshape(len(games), -1) / len(games)
    low, high = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 3, 4)
    total, known, correct, a, b = map(int, counts)
    result = dict(
        matches=len(games),
        overs=total,
        known=known,
        correct=correct,
        attempts=[a / known, b / known],
        baseline=means[:, 0].mean(axis=0).tolist(),
        phase_pass=bool((high[0, :2] < 0).all()),
        strike_pass=bool((high[1, 2:] < 0).all()),
    )
    for j, key in enumerate(("phase", "strike", "both")):
        result[key] = dict(
            change=delta[:, j].mean(axis=0).tolist(),
            low=low[j].tolist(),
            high=high[j].tolist(),
        )
    return result


if __name__ == "__main__":
    ref = json.loads(Path("scenario-metrics.json").read_bytes())
    combined = {}
    total = np.zeros(5, dtype=int)
    report = {}
    with threadpool_limits(1):
        for league in LEAGUES:
            games, counts = score(league)
            combined.update(games)
            total += counts
            report[league] = summary(games, counts, ref[league])
            print(
                league,
                counts,
                report[league]["phase_pass"],
                report[league]["strike_pass"],
                flush=True,
            )
        report["pooled"] = summary(combined, total, ref["pooled"])
    print(report["pooled"])
    Path("phase-strike-metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
