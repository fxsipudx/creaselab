"""Decompose connected two-over calibration errors without filtering future paths."""

import json
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from two_over import designs, metrics
from two_over_kernel import simulate


def frequencies(trace):
    position, opening, total = trace[trace[:, 2] >= 0].T
    any_out = total > 0
    repeat = total >= 2
    if not len(total) or np.any((position >= 0) != any_out) or np.any(position >= 12):
        raise ValueError("Inconsistent first wicket")
    paths = np.bincount(np.minimum(opening[repeat], 2), minlength=3)
    hits = np.bincount(position[any_out] // 3, minlength=4)
    repeats = np.bincount(position[repeat] // 3, minlength=4)
    return np.r_[paths, hits, repeats] / len(total)


def forecast(key, args):
    u = np.random.default_rng(crc32(repr(key).encode())).random((8192, 27))
    trace = np.empty((len(u), 3), dtype=np.int64)
    hist = simulate(u, *args, np.zeros((len(u), 2)), trace)[0].sum(axis=(0, 1))
    retained = trace[:, 2] >= 0
    if not np.array_equal(
        hist.sum(axis=0), np.bincount(trace[retained, 2], minlength=11)
    ):
        raise ValueError("Trace changed the wicket distribution")
    return hist / hist.sum(), frequencies(trace)


def decompose(rates):
    # Last axes are forecast/observed and the eleven joint frequencies.
    hits = rates[..., 3:7]
    repeats = rates[..., 7:]
    a = hits.sum(axis=-1)
    b = repeats.sum(axis=-1)
    np.testing.assert_allclose(b, rates[..., :3].sum(axis=-1), rtol=0, atol=1e-12)
    c = b / a
    timing = hits / a[..., None]
    conditional = repeats / hits

    def difference(x):
        return x[..., 0] - x[..., 1]

    def split(x, y):
        return (x[..., 0, :] - x[..., 1, :]) * y.mean(axis=-2)

    first = difference(a) * c.mean(axis=-1)
    repeat = difference(c) * a.mean(axis=-1)
    mix = split(timing, conditional).sum(axis=-1) * a.mean(axis=-1)
    within = split(conditional, timing).sum(axis=-1) * a.mean(axis=-1)
    np.testing.assert_allclose(first + repeat, difference(b), atol=1e-12)
    np.testing.assert_allclose(mix + within, repeat, atol=1e-12)
    return dict(
        any=a,
        multiple=b,
        conditional=c,
        paths=rates[..., :3],
        hits=hits,
        by_timing=conditional,
        gap=difference(b),
        first=first,
        repeat=repeat,
        timing_mix=mix,
        within=within,
    )


def summary(games, ref, rates):
    means = np.mean(
        [np.mean([v[0] for v in g], axis=0) for g in games.values()], axis=0
    )
    np.testing.assert_allclose(means, ref["scores"][4], rtol=0, atol=1e-9)
    n = np.array([len(g) for g in games.values()])
    totals = np.stack([np.sum([v[1] for v in g], axis=0) for g in games.values()])
    point = decompose(totals.sum(axis=0) / n.sum())
    np.testing.assert_allclose(point["multiple"], rates, rtol=0, atol=1e-10)
    weights = bootstrap(games).astype(float)
    draws = (weights @ totals.reshape(len(games), -1)) / (weights @ n)[:, None]
    estimates = decompose(draws.reshape(-1, 2, 11))
    return dict(
        matches=len(n),
        windows=int(n.sum()),
        point={k: v.tolist() for k, v in point.items()},
        intervals={
            k: np.quantile(v, [0.025, 0.975], axis=0).tolist()
            for k, v in estimates.items()
        },
    )


def replay(matches, original, persistence):
    games = defaultdict(lambda: defaultdict(list))
    pending = deque()
    keys = set()

    def collect():
        year, w, y, job = pending.popleft()
        joint, p = job.result()
        actual = frequencies(
            np.array([[y.first_position, y.first_over_falls, y.wickets]])
        )
        scores = metrics(joint, y)[:6]
        for group in ("all", "chase" if w.need is not None else "first"):
            games[group]["ipl", year, w.key[0]].append((scores, np.stack((p, actual))))

    with ThreadPoolExecutor(max_workers=4) as pool:
        for year, w, _, y, model in designs(matches):
            if model is None or not model[-1]:
                continue
            if w.key in keys or y.miscount:
                raise ValueError(w.key)
            keys.add(w.key)
            if not pending or pending[-1][0] != year:
                print(year, len(keys), flush=True)
            pending.append((year, w, y, pool.submit(forecast, w.key, model[1])))
            if len(pending) >= 16:
                collect()
        while pending:
            collect()
    if len(keys) != 11000:
        raise ValueError("Changed denominator")
    return {
        k: summary(v, original[k], np.array(persistence["calibration"][k])[[0, -1], 2])
        for k, v in games.items()
    }


if __name__ == "__main__":
    with threadpool_limits(1):
        report = replay(
            load("ipl_json.zip"),
            json.loads(Path("two-over.json").read_bytes()),
            json.loads(Path("two-over-persistence.json").read_bytes()),
        )
    Path("repeat-wickets.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["all"]["point"])
