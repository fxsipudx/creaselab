"""Compare vacancy training with neutral and currently announced entrants."""

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from over_data import phase
from over_kernel import kernel
from post_wicket import WIDTHS, collect, probabilities, risk_sets


def design(rows, arm):
    x = np.stack([r.x[: -WIDTHS[-1]] for r in rows])
    if arm in ("C", "D"):
        for i, r in enumerate(rows):
            if r.entrant is not None and (arm == "D" or r.opening_slot):
                # DistributionHistory: six shared, log faced, eight batter features.
                x[i, 7:15] = r.entrant
    return x


def fold(train, test):
    actual = np.array([r.outcome for r in test])
    out = actual[:, 5] != 0
    free = np.array([r.free for r in test], int)
    results = []
    for arm in "ABCD":
        rows = [r for r in train if r.train] if arm == "A" else train
        events, weights = kernel(Counter(r.outcome for r in rows))
        scale, model = fitted(
            design(rows, arm), slice(None), np.array([r.outcome[0] for r in rows])
        )
        p = model.predict_proba(scale.transform(design(test, arm)))
        classes, q, mean = probabilities(p, free, events, weights)
        results.append(
            np.column_stack(
                (
                    -np.log(np.where(out, q, 1 - q).clip(1e-12)),
                    -np.log(classes[np.arange(len(test)), actual[:, 0]].clip(1e-12)),
                    (mean - actual[:, 1]) ** 2,
                    q,
                    out,
                    mean,
                    actual[:, 1],
                )
            )
        )
    return np.stack(results, axis=1)


def summary(games):
    n = np.array([v[0] for v in games.values()])
    totals = np.stack([v[1] for v in games.values()])
    draws = bootstrap(games).astype(float)
    result = dict(n=int(n.sum()), matches=len(n))
    for name, weights in (("match", np.ones_like(n)), ("exposure", n)):
        avg = totals / n[:, None, None] * weights[:, None, None]
        diff = avg[:, [3, 1, 2, 3], :3] - avg[:, [0, 0, 1, 2], :3]
        samples = (draws @ diff.reshape(len(n), -1)) / (draws @ weights)[:, None]
        lo, hi = np.quantile(samples, [0.025, 0.975], axis=0).reshape(2, 4, 3)
        result[name] = dict(
            scores=(avg.sum(axis=0) / weights.sum()).tolist(),
            delta=(diff.sum(axis=0) / weights.sum()).tolist(),
            low=lo.tolist(),
            high=hi.tolist(),
        )
    return result


def population(rows):
    # All exposed attempts are also recent. Standardize only where
    # a cell has at least one exposed attempt, never impute an unseen rate.
    cells = defaultdict(lambda: np.zeros((3, 2)))
    for r in rows:
        if not r.groups:
            if r.weight:
                raise ValueError("Exposed outside recent clock")
            continue
        pressure = next(g for g in r.groups if g in ("first", "low", "medium", "high"))
        key = r.groups[:2] + (phase(int(r.x[0])), pressure)
        counts = np.array([1, int(r.weight > 0), r.weight])
        cells[key] += counts[:, None] * np.array([1, int(r.outcome[5] != 0)])
    table = np.stack(list(cells.values()))
    n, y = table[:, :, 0], table[:, :, 1]
    common = n[:, 1] > 0
    conditional = y[common, 0] / n[common, 0]
    return dict(
        counts=n.sum(axis=0).astype(int).tolist(),
        rates=(y.sum(axis=0) / n.sum(axis=0)).tolist(),
        cells=len(cells),
        supported=int(common.sum()),
        uncovered=int(n[~common, 0].sum()),
        standardized=np.average(conditional, weights=n[common, 2]).item(),
        common_recent=np.average(conditional, weights=n[common, 0]).item(),
    )


def passes(report):
    return all(
        report["post_vacancy"][w]["high"][0][0] < 0
        and all(max(report[g][w]["delta"][0]) <= 0 for g in ("post", "all"))
        for w in ("match", "exposure")
    )


def run(matches, ref):
    risk, _ = risk_sets(matches)
    rows = list(collect(matches, risk, score_all=True, profiles=True))
    games = defaultdict(dict)
    for year in range(2018, 2027):
        train = [
            r for r in rows if r.year < year and (r.train or (r.vacancy and r.starter))
        ]
        test = [r for r in rows if r.year == year and r.announced]
        print(year, len(train), len(test), flush=True)
        for r, v in zip(test, fold(train, test), strict=True):
            groups = {"all": 1, "recent" if r.groups else "clear": 1}
            if r.vacancy:
                groups["vacancy"] = 1
            if r.weight:
                groups["post"] = groups[
                    "post_vacancy" if r.vacancy else "post_other"
                ] = r.weight
            key = "ipl", year, r.mid
            for g, weight in groups.items():
                n, total = games[g].get(key, (0, 0))
                games[g][key] = n + weight, total + weight * v
    report = {k: summary(v) for k, v in games.items()}
    for g, prior in ref.items():
        if report[g]["n"] != prior["n"]:
            raise ValueError(g)
        for name, column in (("match", "scores"), ("exposure", "rates")):
            np.testing.assert_allclose(
                report[g][name]["scores"][0], prior[column][0], rtol=0, atol=1e-9
            )
    report["population"] = population(
        r for r in rows if 2018 <= r.year <= 2026 and r.announced
    )
    if report["population"]["counts"] != [
        report["recent"]["n"],
        len(risk),
        sum(risk.values()),
    ]:
        raise ValueError("Risk-set counts changed")
    report["passed"] = passes(report)
    return report


if __name__ == "__main__":
    with threadpool_limits(1):
        result = run(
            load("ipl_json.zip"),
            json.loads(Path("hazard-calibration.json").read_bytes())["delivery"],
        )
    Path("vacancy.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n"
    )
    print(result["population"], result["passed"])
