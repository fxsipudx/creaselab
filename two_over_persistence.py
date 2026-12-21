"""Cross-over scoring dependence, paired against the original connected paths."""

import json
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from two_over import designs, metrics, normalized
from two_over_kernel import simulate


def environments(seed, n, strength):
    bits = np.random.default_rng([seed, 1]).integers(2, size=(3, n))
    first, second, copy = bits
    signs = np.column_stack((first, second, np.where(copy, first, second), first))
    return strength * (2 * signs - 1)


def evaluate(w, args, strength):
    seed = crc32(repr(w.key).encode())
    u = np.random.default_rng(seed).random((8192, 27))
    control = simulate(u, *args, np.zeros((len(u), 2)))[0]
    challenger = simulate(u, *args, environments(seed, len(u), strength))[0]
    counts = np.concatenate((control, challenger), axis=1)
    total = counts.sum(axis=0)
    return normalized(np.concatenate((total[None], counts))), 1 - total.sum(
        axis=(1, 2)
    ) / len(u)


def summary(games, ref):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    scores = means[:, 0, :, :6].mean(axis=0)
    np.testing.assert_allclose(scores[0], ref["scores"][4], rtol=0, atol=1e-9)
    windows = sum(map(len, games.values()))
    if len(games) != ref["matches"] or windows != ref["windows"]:
        raise ValueError("Panel changed")
    delta = means[:, :, [3, 3, 1, 2], :3] - means[:, :, [1, 0, 0, 1], :3]
    draws = bootstrap(games) @ delta[:, 0].reshape(len(games), -1) / len(games)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, 4, 3)
    return dict(
        windows=windows,
        matches=len(games),
        scores=scores.tolist(),
        changes=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
        passed=bool((hi[:2] < 0).all() and (delta.mean(axis=0)[1:, :2] < 0).all()),
    )


def replay(matches, ref):
    strengths = {}
    games = defaultdict(lambda: defaultdict(list))
    calibration = defaultdict(list)
    omitted = []
    pending = deque()
    keys = set()

    def collect():
        year, w, y, job = pending.popleft()
        joint, rejected = job.result()
        values = metrics(joint, y)
        if w.key in keys or not np.isfinite(values).all():
            raise ValueError(w.key)
        keys.add(w.key)
        omitted.append(rejected)
        observed = [y.runs >= 25, y.runs <= 8, y.wickets >= 2]
        for group in ("all", "chase" if w.need is not None else "first"):
            games[group]["ipl", year, w.key[0]].append(values)
            calibration[group].append(np.vstack((values[0][:, [6, 7, 9]], observed)))

    with ThreadPoolExecutor(max_workers=4) as pool:
        for year, w, _, y, model in designs(matches, strengths=strengths):
            if model is None or not model[-1]:
                continue
            if not pending or pending[-1][0] != year:
                print(year, strengths[year], flush=True)
            pending.append(
                (year, w, y, pool.submit(evaluate, w, model[1], strengths[year]))
            )
            if len(pending) >= 16:
                collect()
        while pending:
            collect()
    report = {g: summary(v, ref[g]) for g, v in games.items()}
    report.update(
        strengths=strengths,
        calibration={g: np.mean(v, axis=0).tolist() for g, v in calibration.items()},
        mean_rejected=np.mean(omitted, axis=0).tolist(),
        max_rejected=np.max(omitted, axis=0).tolist(),
    )
    return report


if __name__ == "__main__":
    with threadpool_limits(1):
        result = replay(
            load("ipl_json.zip"), json.loads(Path("two-over.json").read_bytes())
        )
    Path("two-over-persistence.json").write_text(
        json.dumps(result, allow_nan=False, indent=2) + "\n"
    )
    print(result["all"]["passed"])
