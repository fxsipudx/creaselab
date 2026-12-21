"""Compare over-start forecasts with simulated, not observed, state updates."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from distribution_study import DistributionHistory
from over_dependence import TAILS, attempts, fit_strength, forecast, scores
from over_kernel import kernel, propagate
from over_scenarios import panel
from scoreboard import LEAGUES


def compile_law(scale, model, actors):
    """Separate fixed actor logits from six unscaled path covariates."""
    zeros = np.zeros((len(actors), 6))
    x = scale.transform(np.column_stack((actors, zeros)))
    return (
        np.ascontiguousarray(model.decision_function(x).reshape(-1, 3, 7)),
        np.ascontiguousarray(model.coef_[:, -6:] / scale.scale_[-6:]),
    )


def fit(train, test):
    events, weights = kernel(Counter(e for r in train for _, e in r[-1]))
    x, y, context, starts, _ = attempts(train)
    actors = np.vstack([r[6] for r in test])
    scale, model = fitted(x, slice(None), y)
    a = fit_strength(model.predict_proba(scale.transform(x)), y, starts)
    static = model.predict_proba(scale.transform(actors)).reshape(-1, 3, 7)
    # Observed test sequences are used only to score the two diagnostics.
    z, labels, updates, offsets, sizes = attempts(test)
    losses = []
    for width in (6, 13):
        scale, model = fitted(np.column_stack((x, context[:, :width])), slice(None), y)
        if width == 6:
            base, slopes = compile_law(scale, model, actors)
        p = model.predict_log_proba(
            scale.transform(np.column_stack((z, updates[:, :width])))
        )
        losses.append(
            -np.add.reduceat(p[np.arange(len(labels)), labels], offsets) / sizes
        )
    return events, weights, a, static, base, slopes, np.array(losses).T


def compare(events, weights, a, static, base, slopes, opening, need, left, n):
    control, _ = forecast(static, a, events, weights, opening, need, left)
    start = perf_counter()
    joint, rewards, omitted = propagate(
        base, events, weights, opening, need, left, slopes, 6 * (20 - n)
    )
    elapsed = (perf_counter() - start) * 1000
    if not np.isclose(joint.sum() + omitted, 1, rtol=0, atol=1e-9) or omitted >= 1:
        raise ValueError("Dynamic probability mass mismatch")
    joint /= joint.sum()
    return np.concatenate((control, joint[None])), rewards, omitted, elapsed


def run(league, ref, prior):
    h = DistributionHistory()
    rows = list(panel(load(league + "_json.zip"), h, extension=h))
    games = defaultdict(list)
    calibration = defaultdict(list)
    times = []
    maximum = 0.0
    example = None
    with ThreadPoolExecutor(max_workers=3) as pool:
        for year in range(2018, 2027):
            train = [r for r in rows if int(r[2][:4]) < year]
            test = [r for r in rows if int(r[1][:4]) == year and r[5]]
            if not train or not test:
                continue
            events, weights, a, static, base, slopes, losses = fit(train, test)
            jobs = [
                pool.submit(compare, events, weights, a, p, b, slopes, *r[7:11])
                for r, p, b in zip(test, static, base, strict=True)
            ]
            for r, loss, job in zip(test, losses, jobs, strict=True):
                joint, rewards, omitted, elapsed = job.result()
                maximum = max(omitted, maximum)
                times.append(elapsed)
                crps, brier, tails = scores(joint, *r[4][0])
                games[league, year, r[0]].append(np.concatenate((crps, brier, loss)))
                calibration["chase" if r[8] else "first"].append(tails)
                calibration["all"].append(tails)
                if r[0] == "1136620" and r[8] == 0 and r[10] == 9:
                    example = dict(
                        tails=tails.tolist(), rewards=rewards.tolist(), overflow=omitted
                    )
            print(league, year, len(test), flush=True)
    if len(games) != ref["matches"] or len(times) != ref["overs"]:
        raise ValueError("Panel mismatch")
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    scores_mean = means.mean(axis=0)
    np.testing.assert_allclose(
        scores_mean[[0, 1, 3, 4, 6]],
        np.array(prior["scores"])[[0, 1, 2, 3, 6]],
        atol=1e-9,
        rtol=0,
    )
    delta = means[:, [2, 5, 2, 5, 7]] - means[:, [0, 3, 1, 4, 6]]
    lo, hi = np.quantile(bootstrap(games) @ delta / len(games), [0.025, 0.975], axis=0)
    return dict(
        matches=len(games),
        overs=len(times),
        scores=scores_mean.tolist(),
        change=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        passed=bool((hi[:4] < 0).all()),
        example=example,
        calibration={
            k: dict(zip(TAILS, np.mean(v, axis=0).tolist(), strict=True))
            for k, v in calibration.items()
        },
        max_omitted=maximum,
        median_ms=float(np.median(times)),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("league", choices=LEAGUES)
    league = parser.parse_args().league
    ref = json.loads(Path(f"distribution-{league}.json").read_bytes())
    prior = json.loads(Path(f"dependence-{league}.json").read_bytes())
    with threadpool_limits(1):
        result = run(league, ref, prior)
    Path(f"dynamic-{league}.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    print(result)
