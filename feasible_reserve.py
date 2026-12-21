"""Exact phase workloads under a quota-ticket reference law, not a policy."""

import json
from collections import defaultdict
from functools import lru_cache
from itertools import groupby
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from remaining_depth import collect


@lru_cache(None)
def moments(left, pool):
    """Legal ticket sequences and summed marked-bowler use in each phase."""
    if not left:
        return 1, 0, 0
    if sum(min(q, (left + 1 - blocked) // 2) for q, blocked, _ in pool) < left:
        return 0, 0, 0
    total = middle = death = 0
    for (q, blocked, marked), group in groupby(pool):
        if blocked:
            continue
        # Both the named bowler and the particular quota ticket are choices.
        factor = q * sum(1 for _ in group)
        rest = list(pool)
        rest.remove((q, blocked, marked))
        after = [(r, False, m) for r, _, m in rest]
        if q > 1:
            after.append((q - 1, True, marked))
        ways, a, b = moments(left - 1, tuple(sorted(after)))
        total += factor * ways
        middle += factor * (a + ways * int(marked and left > 5))
        death += factor * (b + ways * int(marked and left <= 5))
    return total, middle, death


def workloads(quota, blocked, left):
    if sum(quota) < left:
        return None
    result = []
    for i in range(len(quota)):
        pool = tuple(sorted((q, blocked[j], i == j) for j, q in enumerate(quota) if q))
        ways, a, b = moments(left, pool)
        if not ways:
            return None
        result.append([a / ways, b / ways])
    length = np.array([max(0, left - 5), min(5, left)])
    feasible = np.array(result)
    if not np.allclose(feasible.sum(axis=0), length, rtol=0, atol=1e-12):
        raise ValueError("Incomplete allocation")
    nominal = np.outer(quota, length) / sum(quota)
    return np.stack((nominal, feasible))


def reserve(h, s, field):
    active = sorted(p for p in field if s.used[p] < 4)
    proxy = [p for p in active if s.used[p] or h.bowl[p][0] >= 60]
    for expanded, players in enumerate((proxy, active)):
        loadings = workloads(
            [4 - s.used[p] for p in players], [p in s.last for p in players], 20 - s.n
        )
        if loadings is not None:
            break
    else:
        raise ValueError("No rotation even with active XI")
    shift = np.abs(loadings[1] - loadings[0]).sum() / 2
    return phase_features(h, s, players, loadings), expanded, shift


def phase_features(h, s, players, loadings):
    stats = np.stack([h.residuals["bowl", p][1:] for p in players])
    n = stats[:, :, :1]
    used = np.broadcast_to(
        np.array([s.used[p] > 0 for p in players])[:, None, None], n.shape
    )
    quality = np.concatenate((stats[:, :, 1:] / (100 + n), n / (100 + n), used), axis=2)
    features = (
        np.einsum("abc,bcd->acd", loadings, quality)
        / np.array([max(1, 15 - s.n), 5])[:, None]
    )
    return features.reshape(len(loadings), -1)


def predict(train, test):
    def design(rows):
        base = np.array([r.blocks[0] for r in rows])
        extra = np.stack([r.blocks[-1][0] for r in rows])
        return [
            base,
            *[np.column_stack((base, block)) for block in extra.transpose(1, 0, 2)],
        ]

    y = [r.outcome - r.resource for r in train]
    offset = np.array([r.resource for r in test])
    predictions = []
    for x, z in zip(design(train), design(test), strict=True):
        fit = make_pipeline(StandardScaler(), Ridge(alpha=100)).fit(x, y)
        predictions.append(np.maximum(0, offset + fit.predict(z)))
    return np.column_stack(predictions)


def summarize(games):
    n = np.array([len(v) for v in games.values()])
    mse = np.array([np.mean(v, axis=0) for v in games.values()])
    delta = mse[:, [2, 2, 1]] - mse[:, [1, 0, 0]]
    early = np.array([year < 2026 for _, year, _ in games])
    draws = bootstrap(games).astype(float)
    result = {}
    for name, w in (("match", np.ones_like(n)), ("checkpoint", n)):
        low, high = np.quantile(
            (draws @ (w[:, None] * delta)) / (draws @ w)[:, None],
            [0.025, 0.975],
            axis=0,
        )
        point = np.average(delta, axis=0, weights=w)
        earlier = np.average(delta[early], axis=0, weights=w[early])
        result[name] = dict(
            rmse=np.sqrt(np.average(mse, axis=0, weights=w)).tolist(),
            mse=point.tolist(),
            low=low.tolist(),
            high=high.tolist(),
            without2026=earlier.tolist(),
        )
    return result


def run(matches, ref):
    rows, _, skips = collect(matches, reserve)
    games = defaultdict(list)
    by_over = defaultdict(list)
    diagnostics = []
    seen = set()
    for year in range(2018, 2027):
        train = [r for r in rows if r.year < year]
        test = [r for r in rows if r.year == year]
        for r, p in zip(test, predict(train, test), strict=True):
            key = r.mid, r.over
            if key in seen:
                raise ValueError(key)
            seen.add(key)
            error = (p - r.outcome) ** 2
            games["ipl", year, r.mid].append(error)
            by_over[r.over].append(error)
            diagnostics.append(r.blocks[-1][1:])
    if (len(games), len(seen)) != (592, 5910):
        raise ValueError("Changed remaining-depth panel")
    result = summarize(games)
    primary = result["match"]
    np.testing.assert_allclose(
        primary["rmse"][0], ref["overall"]["rmse"]["A"], atol=1e-9, rtol=0
    )
    expanded, shift = np.array(diagnostics).T
    result.update(
        matches=len(games),
        checkpoints=len(seen),
        skips=skips,
        expanded=int(expanded.sum()),
        shift=float(shift.mean()),
        by_over={k: np.sqrt(np.mean(v, axis=0)).tolist() for k, v in by_over.items()},
        passed=max(primary["high"][:2] + primary["without2026"][:2]) < 0,
    )
    return result


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"), json.loads(Path("remaining-depth.json").read_bytes())
        )
    Path("feasible-reserve.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report)
