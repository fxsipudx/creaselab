"""Test one over-wide scoring environment against independent delivery logits."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from distribution_study import DistributionHistory
from over_kernel import kernel, propagate
from over_scenarios import panel
from scoreboard import LEAGUES


VALUE = np.array([0, 1, 2, 4, 6, 0, 1]) / 6
TAILS = ("15+", "0-4", "dismissal", "20+")


def environments(p, a):
    tilt = a * (VALUE - (p @ VALUE)[..., None])
    return p * (1 - tilt), p * (1 + tilt)


def fit_strength(p, labels, starts):
    residual = VALUE[labels] - p @ VALUE

    def objective(a):
        low = np.add.reduceat(np.log1p(-a * residual), starts)
        high = np.add.reduceat(np.log1p(a * residual), starts)
        return -np.logaddexp(low, high).sum()

    fit = minimize_scalar(objective, bounds=(0, 1), method="bounded")
    return float(min((0, fit.x, 1), key=objective))


def prefixes(observed, need, n):
    legal = runs = falls = free = 0
    previous = None
    for _, e in observed:
        remaining = max(0, need - runs)
        balls = max(1, 6 * (20 - n) - legal)
        yield [
            legal,
            runs,
            falls,
            remaining,
            6 * remaining / balls,
            free,
            *(int(previous == i) for i in range(7)),
        ]
        previous, amount, _, illegal, _, end, _ = e
        legal += int(not illegal)
        runs += amount
        falls += int(end != 0)
        free = int(illegal == 2 or (illegal == 1 and free))


def attempts(rows):
    sizes = np.array([len(r[-1]) for r in rows])
    starts = sizes.cumsum() - sizes
    x = np.stack([r[6][actor] for r in rows for actor, _ in r[-1]])
    y = np.array([e[0] for r in rows for _, e in r[-1]])
    extra = np.array([v for r in rows for v in prefixes(r[-1], r[8], r[10])])
    return x, y, extra, starts, sizes


def fit_fold(train, test):
    events, weights = kernel(Counter(e for r in train for _, e in r[-1]))
    x, y, context, starts, _ = attempts(train)
    z, labels, updates, offsets, sizes = attempts(test)
    scaler, clf = fitted(x, slice(None), y)
    a = fit_strength(clf.predict_proba(scaler.transform(x)), y, starts)
    pred = clf.predict_proba(scaler.transform(np.vstack([r[6] for r in test]))).reshape(
        -1, 3, 7
    )
    losses = []

    def observed(p):
        return np.log(p[np.arange(len(labels)), labels])

    base = clf.predict_proba(scaler.transform(z))
    losses.append(-np.add.reduceat(observed(base), offsets) / sizes)
    # Product of sequential posterior-predictive probabilities telescopes
    # to this mixture likelihood. The environment resets every over.
    low, high = [np.add.reduceat(observed(q), offsets) for q in environments(base, a)]
    losses.append((np.log(2) - np.logaddexp(low, high)) / sizes)
    for sl in (slice(0, 6), slice(6, None)):
        scale, model = fitted(np.column_stack((x, context[:, sl])), slice(None), y)
        p = model.predict_proba(scale.transform(np.column_stack((z, updates[:, sl]))))
        losses.append(-np.add.reduceat(observed(p), offsets) / sizes)
    return events, weights, a, pred, np.array(losses).T


def forecast(p, a, events, weights, opening, need, left):
    def pmf(q):
        joint, _, omitted = propagate(q, events, weights, opening, need, left)
        if abs(joint.sum() + omitted - 1) > 1e-9:
            raise ValueError("Mass imbalance")
        return joint

    control = pmf(p)
    mixture = sum(pmf(q) for q in environments(p, a)) / 2 if a else control
    raw = np.stack([control, mixture])
    retained = raw.sum(axis=(1, 2))
    return raw / retained[:, None, None], 1 - retained


def scores(joint, runs, wicket):
    pmf = joint.sum(axis=2)
    crps = ((pmf.cumsum(axis=1) - (np.arange(pmf.shape[1]) >= runs)) ** 2).sum(axis=1)
    crps += max(0, runs - pmf.shape[1] + 1)
    p = np.array(
        [
            pmf[:, 15:].sum(axis=1),
            pmf[:, :5].sum(axis=1),
            joint[:, :, 1:].sum(axis=(1, 2)),
            pmf[:, 20:].sum(axis=1),
        ]
    )
    actual = np.array([runs >= 15, runs <= 4, wicket, runs >= 20])
    return crps, (p[0] - actual[0]) ** 2, np.column_stack((p, actual))


def run(league, reference):
    h = DistributionHistory()
    rows = list(panel(load(league + "_json.zip"), h, extension=h))
    games = defaultdict(list)
    calibration = defaultdict(list)
    strength = {}
    maximum = 0.0
    with ThreadPoolExecutor(max_workers=3) as pool:
        for year in range(2018, 2027):
            train = [r for r in rows if int(r[2][:4]) < year]
            test = [r for r in rows if int(r[1][:4]) == year and r[5]]
            if not train or not test:
                continue
            events, weights, a, pred, ll = fit_fold(train, test)
            strength[year] = a
            jobs = [
                pool.submit(forecast, p, a, events, weights, *r[7:10])
                for p, r in zip(pred, test, strict=True)
            ]
            for r, loss, job in zip(test, ll, jobs, strict=True):
                joint, dropped = job.result()
                maximum = max(maximum, float(dropped.max()))
                crps, brier, tails = scores(joint, *r[4][0])
                games[league, year, r[0]].append(np.concatenate((crps, brier, loss)))
                calibration["chase" if r[8] else "first"].append(tails)
                calibration["all"].append(tails)
            print(league, year, len(test), round(a, 5), flush=True)
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    base = means.mean(axis=0)
    if (
        len(games) != reference["matches"]
        or len(calibration["all"]) != reference["overs"]
    ):
        raise ValueError("Panel mismatch")
    np.testing.assert_allclose(base[[0, 4]], reference["scores"][1], atol=1e-9, rtol=0)
    deltas = means[:, [1, 3, 5, 6, 7]] - means[:, [0, 2, 4, 4, 4]]
    lo, hi = np.quantile(bootstrap(games) @ deltas / len(games), [0.025, 0.975], axis=0)
    rate = {
        k: dict(zip(TAILS, np.mean(v, axis=0).tolist(), strict=True))
        for k, v in calibration.items()
    }
    old, new, actual = rate["all"]["15+"]
    return dict(
        scores=base.tolist(),
        strength=strength,
        max_overflow=maximum,
        change=deltas.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        calibration=rate,
        passed=bool((hi[:2] < 0).all() and abs(new - actual) < abs(old - actual)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("league", choices=LEAGUES)
    league = parser.parse_args().league
    reference = json.loads(Path(f"distribution-{league}.json").read_bytes())
    with threadpool_limits(1):
        result = run(league, reference)
    Path(f"dependence-{league}.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    print(result)
