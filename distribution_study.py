"""Annual seven-class component forecasts and held-out over distributions."""

import argparse
import json
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from component_ability import Components
from cricket import load
from delivery_study import fitted
from over_data import phase
from over_kernel import event, kernel, propagate
from over_scenarios import History, panel
from scoreboard import LEAGUES
from state_response import cell


class DistributionHistory(History):
    def __init__(self):
        super().__init__()
        self.engine = Components()
        self.updates = {}

    def prepare(self, m):
        super().prepare(m)
        self.day = date.fromisoformat(m["info"]["dates"][0]).toordinal()
        _, self.updates[id(m)] = self.engine.prepare(m, np.full((2, 5), 100.0))

    def update(self, m):
        super().update(m)
        self.engine.release(m["info"]["dates"][-1], self.updates.pop(id(m)))

    def vector(self, role, p, band):
        stats = self.engine.player((role, p), self.day)
        n, s = np.stack((stats[band], stats.sum(axis=0)), axis=1)
        return (s / (n + 100))[:, : 4 + role].ravel()

    def features(self, state, p):
        band = phase(state.n)
        bowler = self.vector(1, p, band)
        bucket, pace = cell(state)
        need = 0 if state.target is None else state.target - state.score
        shared = [
            state.n,
            band == 2,
            state.target is not None,
            state.w,
            state.w**2,
            state.score / state.n,
        ]
        pressure = [
            need,
            pace,
            min(need, 12),
            state.last_runs,
            state.last_falls,
            state.w * pace,
            state.w * (band == 2),
            *np.eye(16)[bucket],
        ]
        x = []
        for a in [*state.pair, None]:
            batter = self.vector(0, a, band) if a else np.zeros(8)
            x.append([*shared, np.log1p(state.faced[a]), *batter, *bowler, *pressure])
        opening = state.pair.index(state.striker) if state.striker is not None else -1
        return np.asarray(x), opening, need, 10 - state.w, state.n

    def record(self, m, state, p, balls):
        return (
            [
                (
                    state.pair.index(b["batter"]) if b["batter"] in state.pair else 2,
                    event(b),
                )
                for b in balls
            ],
        )


def binary(p, y):
    return [p, float(y), (p - y) ** 2, -np.log(max(1e-15, p if y else 1 - p))]


def run_crps(pmf, runs):
    """Discrete CRPS for normalized run PMFs on 0,...,K-1."""
    k = pmf.shape[-1]
    errors = pmf.cumsum(axis=-1) - (np.arange(k) >= runs)
    # The last stored CDF entry already covers threshold K-1.
    return (errors**2).sum(axis=-1) + max(0, runs - k)


def evaluate(r, p, events, weights):
    opening, need, left, n, observed = r[7:]
    started = time.perf_counter_ns()
    joint, rewards, overflow = propagate(p, events, weights, opening, need, left)
    elapsed = (time.perf_counter_ns() - started) / 1e6
    if not np.isclose(joint.sum() + overflow, 1, rtol=0, atol=1e-9) or overflow >= 1:
        raise ValueError("Probability mass lost")
    joint /= joint.sum()
    pmf = joint.sum(axis=1)
    runs, wicket = r[4][0]
    crps = run_crps(pmf, runs)
    ll = -np.mean([np.log(max(1e-15, p[actor, e[0]])) for actor, e in observed])
    tails = [
        binary(pmf[15:].sum(), runs >= 15),
        binary(pmf[:5].sum(), runs <= 4),
        binary(joint[:, 1:].sum(), wicket),
    ]
    if need:
        tails.append(
            binary(
                pmf[np.arange(len(pmf)) * (20 - n) < need].sum(), runs * (20 - n) < need
            )
        )
    return [crps, ll], tails, overflow, elapsed, rewards


def fold(rows, train, test):
    counts = Counter()
    design = []
    labels = []
    for i in train:
        for actor, e in rows[i][-1]:
            design.append(rows[i][6][actor])
            labels.append(e[0])
            counts[e] += 1
    events, weights = kernel(counts)
    x = np.stack(design)
    query = np.vstack([rows[i][6] for i in test])
    predictions = []
    for width in (25, x.shape[1]):
        scaler, clf = fitted(x[:, :width], slice(None), np.array(labels))
        predictions.append(
            clf.predict_proba(scaler.transform(query[:, :width])).reshape(-1, 3, 7)
        )
    return events, weights, predictions


def run(league, ref):
    h = DistributionHistory()
    rows = list(panel(load(league + "_json.zip"), h, extension=h))
    games = defaultdict(list)
    tails = defaultdict(list)
    timings = []
    maximum = 0.0
    example = None
    for year in range(2018, 2027):
        train = [i for i, r in enumerate(rows) if int(r[2][:4]) < year]
        test = [i for i, r in enumerate(rows) if int(r[1][:4]) == year and r[5]]
        if not train or not test:
            continue
        events, weights, preds = fold(rows, train, test)
        for j, i in enumerate(test):
            r = rows[i]
            results = []
            for model, values in enumerate(preds):
                metrics, risks, overflow, elapsed, rewards = evaluate(
                    r, values[j], events, weights
                )
                maximum = max(maximum, overflow)
                if model:
                    timings.append(elapsed)
                results.append(metrics)
                for name, v in zip(("15+", "0-4", "dismissal", "below_pace"), risks):
                    tails[model, name].append(v)
                if model and r[0] == "1136620" and r[8] == 0 and r[10] == 9:
                    example = dict(
                        risks=risks,
                        rewards=rewards.tolist(),
                        events=values[j].tolist(),
                        overflow=overflow,
                    )
            games[league, year, r[0]].append(results)
        print(league, year, len(test), flush=True)
    if len(games) != ref["matches"] or len(timings) != ref["overs"]:
        raise ValueError("Panel mismatch")
    scores = np.array([np.mean(v, axis=0) for v in games.values()])
    changes = scores[:, 1] - scores[:, 0]
    lo, hi = np.quantile(
        bootstrap(games) @ changes / len(games), [0.025, 0.975], axis=0
    )
    return dict(
        matches=len(games),
        overs=len(timings),
        scores=scores.mean(axis=0).tolist(),
        change=changes.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        passed=bool((hi < 0).all()),
        max_overflow=maximum,
        median_ms=float(np.median(timings)),
        example=example,
        calibration={
            f"{m}:{k}": [len(v), *np.mean(v, axis=0).tolist()]
            for (m, k), v in tails.items()
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("league", choices=LEAGUES)
    args = parser.parse_args()
    ref = json.loads(Path("phase-strike-metrics.json").read_bytes())
    with threadpool_limits(1):
        result = run(args.league, ref[args.league])
    Path(f"distribution-{args.league}.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    print(result)
