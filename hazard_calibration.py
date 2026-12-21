"""Season-nested event calibration and paired connected two-over replay."""

import json
from collections import Counter, defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from scipy.optimize import root
from scipy.special import expit, logit
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from delivery_study import fitted
from over_kernel import kernel
from post_wicket import WIDTHS, collect, probabilities, risk_sets
from tactical_stats import lost
from two_over import designs, metrics, normalized
from two_over_kernel import event_table, simulate


def matrices(q, recent, fast):
    z = logit(q)
    one = np.ones_like(z)
    return [
        (one[:, None], [1]),
        (np.column_stack((~recent, recent)).astype(float), [1, 1]),
        (np.column_stack((one, z)), [1, 25]),
        (np.column_stack((one, z, recent, fast & recent)), [1, 25, 100, 100]),
    ]


def calibrate(history):
    q, recent, fast, y = np.concatenate(history).T
    z = logit(q)

    def fit(x, penalty):
        # The ridge Hessian is positive definite. Solve the tiny score
        # system directly instead of comparing nearly equal summed losses.
        def equations(b):
            p = expit(z + x @ b)
            gradient = x.T @ (p - y) + penalty * b
            hessian = x.T @ ((p * (1 - p))[:, None] * x) + np.diag(penalty)
            return gradient, hessian

        result = root(equations, np.zeros(len(penalty)), jac=True)
        if not np.isfinite(result.x).all() or not np.allclose(result.fun, 0, atol=1e-7):
            raise ValueError((result.message, result.fun))
        return result.x

    return [fit(x, p) for x, p in matrices(q, recent.astype(bool), fast.astype(bool))]


def adjusted(p, free, events, weights, offset):
    # Split each class into permitted wicket/survival mass *before* tilting.
    moments = np.zeros((2, 7, 2, 2))
    for e, wt in zip(events, weights, strict=True):
        moments[: 1 + e[6], e[0], int(e[5] != 0)] += wt * np.array([1, e[1]])
    valid = moments[free]
    shifted = valid[:, :, 1] * np.exp(offset[:, None, None])
    total = p[:, :, None] * (valid[:, :, 0] + shifted)
    denom = total[:, :, 0].sum(axis=1)
    return (
        total[:, :, 0] / denom[:, None],
        (p * shifted[:, :, 0]).sum(axis=1) / denom,
        total[:, :, 1].sum(axis=1) / denom,
    )


def stats(games, control):
    n = np.array([v[0] for v in games.values()])
    total = np.stack([v[1] for v in games.values()])
    means = total / n[:, None, None]
    delta = means[:, 1:] - means[:, 0:1]
    draws = bootstrap(games) @ delta.reshape(len(n), -1) / len(n)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, *delta.shape[1:])
    scores = means.mean(axis=0)
    if control is not None:
        np.testing.assert_allclose(
            scores[0, : len(control)], control, atol=1e-9, rtol=0
        )
    return dict(
        n=int(n.sum()),
        matches=len(n),
        scores=scores.tolist(),
        rates=(total.sum(axis=0) / n.sum()).tolist(),
        change=delta.mean(axis=0).tolist(),
        low=lo.tolist(),
        high=hi.tolist(),
    )


def delivery(matches, ref):
    risk, _ = risk_sets(matches)
    rows = list(collect(matches, risk, score_all=True))
    history = []
    coefficients = {}
    games = defaultdict(dict)
    for year in range(2014, 2027):
        train = [r for r in rows if r.year < year and r.train]
        test = [r for r in rows if r.year == year and r.announced]
        x = np.stack([r.x[: -WIDTHS[-1]] for r in train])
        z = np.stack([r.x[: -WIDTHS[-1]] for r in test])
        scale, model = fitted(x, slice(None), np.array([r.outcome[0] for r in train]))
        events, weights = kernel(Counter(r.outcome for r in train))
        free = np.array([r.free for r in test], int)
        p = model.predict_proba(scale.transform(z))
        _, q, _ = probabilities(p, free, events, weights)
        recent = np.array([bool(r.groups) for r in test])
        fast = z[:, -2] >= 12
        actual = np.array([r.outcome for r in test])
        out = actual[:, 5] != 0
        if year >= 2018:
            coefs = calibrate(history)
            coefficients[year] = [b.tolist() for b in coefs]
            scores = []
            offsets = [np.zeros(len(test))] + [
                x @ b
                for (x, _), b in zip(matrices(q, recent, fast), coefs, strict=True)
            ]
            for shift in offsets:
                classes, h, mean = adjusted(p, free, events, weights, shift)
                np.testing.assert_allclose(
                    h, expit(logit(q) + shift), rtol=0, atol=1e-12
                )
                scores.append(
                    np.column_stack(
                        (
                            -np.log(np.where(out, h, 1 - h).clip(1e-12)),
                            -np.log(
                                classes[np.arange(len(test)), actual[:, 0]].clip(1e-12)
                            ),
                            (mean - actual[:, 1]) ** 2,
                            h,
                            out,
                            mean,
                            actual[:, 1],
                        )
                    )
                )
            for r, v in zip(test, np.stack(scores, axis=1), strict=True):
                for group in (
                    "all",
                    "recent" if r.groups else "clear",
                    *(["post"] if r.weight else []),
                    *(
                        ["post_vacancy" if r.vacancy else "post_other"]
                        if r.weight
                        else []
                    ),
                ):
                    key = "ipl", year, r.mid
                    weight = r.weight if group.startswith("post") else 1
                    n, total = games[group].get(key, (0, 0))
                    games[group][key] = n + weight, total + v * weight
            print(year, len(test), coefs[1], flush=True)
        # Only after forecasting this year can its labels calibrate later years.
        history.append(np.column_stack((q, recent, fast, out)))
    result = {
        g: stats(v, ref["all"]["losses"][0] if g == "post" else None)
        for g, v in games.items()
    }
    if result["post"]["n"] != sum(risk.values()) or (
        result["post_vacancy"]["n"] + result["post_other"]["n"] != result["post"]["n"]
    ):
        raise ValueError("Post-wicket denominator mismatch")
    return result, coefficients


def since_wicket(overs, n):
    age = 12
    for o in overs[:n]:
        for b in o["deliveries"]:
            if lost(b):
                age = 0
            elif not {"wides", "noballs"}.intersection(b.get("extras", {})):
                age += 1
    return min(age, 12)


def shifted_table(table, offset):
    events, weights = table[:2]
    return event_table(events, weights * np.exp(offset * (events[:, 5] != 0)))


def forecast(key, args, age, coefs):
    u = np.random.default_rng(crc32(repr(key).encode())).random((8192, 27))
    env = np.zeros((len(u), 2))
    original = simulate(u, *args, env)[0]
    clear, post = [shifted_table(args[0], v) for v in coefs]
    trial = simulate(u, clear, *args[1:], env, None, post, age)[0]
    hist = np.concatenate((original, trial), axis=1)
    total = hist.sum(axis=0)
    return normalized(np.concatenate((total[None], hist))), 1 - total.sum(
        axis=(1, 2)
    ) / len(u)


def rollout(matches, coefs, ref):
    index = dict(matches)
    pending = deque()
    games = defaultdict(dict)
    rejected = []

    def collect_job():
        year, w, y, job = pending.popleft()
        pmf, dropped = job.result()
        rejected.append(dropped)
        v = metrics(pmf, y)
        for group in ("all", "chase" if w.need else "first"):
            key = "ipl", year, w.key[0]
            n, total = games[group].get(key, (0, 0))
            games[group][key] = n + 1, total + np.column_stack(
                (v[0], np.full(2, y.wickets >= 2), v[1, :, :3], v[2, :, :3])
            )

    with ThreadPoolExecutor(max_workers=4) as pool:
        for year, w, _, y, model in designs(matches):
            if not model or not model[-1]:
                continue
            mid, i, n = w.key
            age = since_wicket(index[mid]["innings"][i - 1]["overs"], n)
            if not pending or pending[-1][0] != year:
                print("paths", year, flush=True)
            pending.append(
                (
                    year,
                    w,
                    y,
                    pool.submit(forecast, w.key, model[1], age, coefs[year][1]),
                )
            )
            if len(pending) >= 16:
                collect_job()
        while pending:
            collect_job()
    results = {g: stats(v, ref[g]["scores"][4]) for g, v in games.items()}
    if results["all"]["n"] != 11000:
        raise ValueError("Window count mismatch")
    for key, (n, total) in games["all"].items():
        parts = [games[g][key] for g in ("first", "chase") if key in games[g]]
        assert n == sum(k for k, _ in parts)
        np.testing.assert_allclose(total, sum(t for _, t in parts), rtol=0, atol=1e-10)
    results["max_rejected"] = np.max(rejected, axis=0).tolist()
    return results


def passed(attempts, paths):
    def improved(rows, idx, pred, actual):
        a, b = rows["rates"][0], rows["rates"][idx]
        return abs(b[pred] - b[actual]) < abs(a[pred] - a[actual])

    return (
        improved(attempts["post"], 2, 3, 4)
        and attempts["post"]["high"][1][0] < 0
        and max(attempts["all"]["change"][1][:3]) <= 0
        and improved(paths["all"], 1, 9, 11)
        and paths["all"]["high"][0][2] < 0
        and max(paths["all"]["change"][0][:2]) <= 0
    )


if __name__ == "__main__":
    with threadpool_limits(1):
        data = load("ipl_json.zip")
        attempts, coefs = delivery(
            data, json.loads(Path("post-wicket.json").read_bytes())
        )
        paths = rollout(data, coefs, json.loads(Path("two-over.json").read_bytes()))
    report = dict(
        delivery=attempts, paths=paths, coefs=coefs, passed=passed(attempts, paths)
    )
    Path("hazard-calibration.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["passed"])
