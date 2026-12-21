"""Test transfer from out-of-season bowler forecasts to remaining team runs."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from deployment import CUTOFFS, fit, forecast, panel
from feasible_reserve import phase_features, predict, workloads
from remaining_depth import collect


def earlier(groups, year):
    return [row for y in sorted(groups) if y < year for row in groups[y]]


def phase_loadings(row, probs):
    exact = workloads(row.quota.tolist(), (row.previous == row.n).tolist(), 20 - row.n)
    if exact is None:
        raise ValueError("Forecast has no full rotation")
    # Full paths, first half, second half; each contributes R then C.
    sample = probs[:, 2:].reshape(6, 20 - row.n, len(row.names))
    simulated = np.stack(
        (sample[:, :-5].sum(axis=1), sample[:, -5:].sum(axis=1)), axis=2
    )
    result = np.concatenate((exact, simulated))
    if not np.allclose(result.sum(axis=1), [15 - row.n, 5]) or np.any(
        result.sum(axis=2) > row.quota + 1e-10
    ):
        raise ValueError("Inconsistent phase workloads")
    return result


def crossfit(matches, reference):
    training, tests, _ = panel(matches, first_test=2011)
    predictions = {}
    checked = set()
    for year in sorted(tests):
        examples = earlier(training, year)
        beta = fit(examples)
        print(year, len(examples), len(tests[year]), flush=True)
        for row, _ in tests[year]:
            key = row.mid, row.n
            if row.year != year or key in predictions:
                raise ValueError(key)
            probs = forecast(row, beta)[0]
            if year >= 2018:
                name = f"{row.mid}:{row.n}"
                saved = reference[name]
                if tuple(saved["names"]) != row.names:
                    raise ValueError("Changed deployment roster")
                np.testing.assert_array_equal(probs[0, 3], saved["probabilities"])
                checked.add(name)
            predictions[key] = row.names, phase_loadings(row, probs)
    if checked != reference.keys():
        raise ValueError("Unmatched deployment forecasts")
    return predictions


def scoring_panel(matches, predictions):
    ids = {id(m): mid for mid, m in matches}

    def features(h, s, field):
        if h.year < 2011 or s.n not in CUTOFFS:
            return None
        names, weights = predictions[ids[id(h.match)], s.n]
        if names != tuple(sorted(field)):
            raise ValueError("Different active players in scoring and deployment")
        return (phase_features(h, s, names, weights),)

    rows, _, _ = collect(matches, features)
    seasons = defaultdict(list)
    keys = set()
    for r in rows:
        if r.year >= 2011 and r.over in CUTOFFS:
            key = r.mid, r.over
            if key in keys:
                raise ValueError(key)
            keys.add(key)
            seasons[r.year].append(r)
    if keys != predictions.keys():
        raise ValueError("Unmatched scoring panel")
    return seasons


def summarize(games):
    sizes = np.array([len(v) for v in games.values()])
    x = np.stack([np.mean(v, axis=0) for v in games.values()])
    early = np.array([year < 2026 for _, year, _ in games])
    draws = bootstrap(games).astype(float)
    # A N F R C R1 C1 R2 C2. Refit both sampled arms for each half.
    delta = np.stack(
        [x[:, c, None] - x[:, [0, 1, 2, c - 1]] for c in (4, 6, 8)], axis=1
    )
    result = dict(matches=len(games), checkpoints=int(sizes.sum()))
    for key, w in (("match", np.ones_like(sizes)), ("checkpoint", sizes)):
        estimates = (draws @ (delta[:, 0] * w[:, None])) / (draws @ w)[:, None]
        low, high = np.quantile(estimates, [0.025, 0.975], axis=0)
        result[key] = dict(
            rmse=np.sqrt(np.average(x[:, :5], weights=w, axis=0)).tolist(),
            changes=np.average(delta, weights=w, axis=0).tolist(),
            low=low.tolist(),
            high=high.tolist(),
            without2026=np.average(delta[early, 0], weights=w[early], axis=0).tolist(),
        )
    return result


def run(matches, reference):
    seasons = scoring_panel(matches, crossfit(matches, reference))
    groups = defaultdict(lambda: defaultdict(list))
    training_sizes = {}
    for year in range(2018, 2027):
        train = earlier(seasons, year)
        training_sizes[year] = len(train)
        test = seasons[year]
        for r, p in zip(test, predict(train, test), strict=True):
            for group in ("all", r.over):
                groups[group]["ipl", year, r.mid].append((p - r.outcome) ** 2)
    scores = {k: summarize(g) for k, g in groups.items()}
    if [scores[n]["checkpoints"] for n in CUTOFFS] != [592, 591, 590] or scores["all"][
        "matches"
    ] != 592:
        raise ValueError("Changed population")
    primary = scores["all"]["match"]
    return dict(
        scores=scores,
        training_sizes=training_sizes,
        passed=max(primary["high"] + primary["without2026"]) < 0,
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"),
            json.loads(Path("deployment.json").read_bytes())["forecasts"],
        )
    Path("deployment-runs.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report)
