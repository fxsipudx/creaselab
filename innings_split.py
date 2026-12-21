"""First-innings logit adjustments with an unchanged chase law."""

import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_softmax
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from first_par import ParHistory, fit
from over_dependence import TAILS, attempts, scores
from over_kernel import kernel, propagate
from over_scenarios import panel


BLOCKS = {"D": [0, 1, 2], "intercept": [], "par": [0], "venue": [1], "era": [2]}


def objective(flat, x, logits, labels):
    w = flat.reshape(x.shape[1], 7)
    lp = log_softmax(logits + x @ w, axis=1)
    idx = np.arange(len(labels)), labels
    residual = np.exp(lp)
    residual[idx] -= 1
    return -lp[idx].sum() + 50 * (flat @ flat), (x.T @ residual + 100 * w).ravel()


def corrections(rows, base, slopes, test):
    _, y, updates, _, sizes = attempts(rows)
    actors = np.array([actor for r in rows for actor, _ in r[-1]])
    logits = (
        base[np.repeat(np.arange(len(rows)), sizes), actors] + updates[:, :6] @ slopes.T
    )
    env = np.repeat([r[11].environment for r in rows], sizes, axis=0)
    scale = StandardScaler().fit(env)
    z = scale.transform(env)
    query = scale.transform([r[11].environment for r in test])
    for name, cols in BLOCKS.items():
        x = np.column_stack((np.ones(len(z)), z[:, cols]))
        result = minimize(
            objective,
            np.zeros(x.shape[1] * 7),
            args=(x, logits, y),
            jac=True,
            method="L-BFGS-B",
            options={"ftol": 1e-12},
        )
        if not result.success:
            raise RuntimeError(result.message)
        q = np.column_stack((np.ones(len(query)), query[:, cols]))
        yield name, q @ result.x.reshape(-1, 7)


def predict(models, events, weights, opening, need, left, n):
    output = []
    overflow = []
    for base, slopes in models:
        joint, _, lost = propagate(
            base, events, weights, opening, need, left, slopes, 6 * (20 - n)
        )
        if not np.isclose(joint.sum() + lost, 1, rtol=0, atol=1e-9) or lost >= 1:
            raise ValueError("Mass imbalance")
        output.append(joint / joint.sum())
        overflow.append(lost)
    return np.stack(output), overflow


def summarize(games, tails, names):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    avg = means.mean(axis=0)
    comparisons = [("B", "A"), ("C", "A"), ("D", "A"), ("D", "B"), ("D", "C")]
    if "intercept" in names:
        comparisons.extend((k, "intercept") for k in ("par", "venue", "era"))
    delta = np.stack(
        [means[:, names.index(a)] - means[:, names.index(b)] for a, b in comparisons],
        axis=1,
    )
    draws = bootstrap(games) @ delta.reshape(len(games), -1) / len(games)
    low, high = np.quantile(draws, [0.025, 0.975], axis=0).reshape(
        2, len(comparisons), 2
    )
    rates = np.mean(tails, axis=0)
    return dict(
        matches=len(games),
        overs=len(tails),
        scores=dict(zip(names, avg.tolist(), strict=True)),
        calibration={
            k: dict(zip([*names, "actual"], v.tolist(), strict=True))
            for k, v in zip(TAILS, rates, strict=True)
        },
        contrasts={
            a
            + "-"
            + b: dict(
                change=delta[:, i].mean(axis=0).tolist(),
                low=low[i].tolist(),
                high=high[i].tolist(),
            )
            for i, (a, b) in enumerate(comparisons)
        },
    )


def fold(train, test, first):
    training = [r for r in train if not r[8]]
    base, slopes = fit(train, training + test, "A")
    models = {"A": (base[len(training) :], slopes), "B": fit(train, test, "E")}
    split = [r for r in train if bool(r[8]) != first]
    models["C"] = fit(split, test, "E" if first else "A")
    if first:
        for name, offset in corrections(training, base[: len(training)], slopes, test):
            models[name] = (models["A"][0] + offset[:, None, :], slopes)
    else:
        models["D"] = models["A"]
    return models


def run(matches, ref):
    h = ParHistory(matches)
    rows = list(panel(matches, h, extension=h))
    games = defaultdict(lambda: defaultdict(list))
    tails = defaultdict(list)
    names = {}
    omitted = defaultdict(float)
    example = None
    with ThreadPoolExecutor(max_workers=3) as pool:
        for year in range(2018, 2027):
            train = [r for r in rows if int(r[2][:4]) < year]
            events, weights = kernel(Counter(e for r in train for _, e in r[-1]))
            for first, group in ((True, "first"), (False, "chase")):
                test = [
                    r
                    for r in rows
                    if int(r[1][:4]) == year and r[5] and bool(r[8]) != first
                ]
                models = fold(train, test, first)
                if not first and models["D"] is not models["A"]:
                    raise ValueError("Chase law changed")
                keys = list(models)
                jobs = [
                    pool.submit(
                        predict,
                        [(x[j], s) for x, s in models.values()],
                        events,
                        weights,
                        *r[7:11]
                    )
                    for j, r in enumerate(test)
                ]
                for r, job in zip(test, jobs, strict=True):
                    joint, lost = job.result()
                    if not first and not np.array_equal(joint[0], joint[3]):
                        raise ValueError("Chase probabilities changed")
                    for k, v in zip(keys, lost, strict=True):
                        omitted[k] = max(omitted[k], v)
                    crps, brier, risks = scores(joint, *r[4][0])
                    if first and r[0] == "1136620" and r[10] == 9:
                        example = dict(zip(TAILS, risks.tolist(), strict=True))
                    for key in (
                        group,
                        group + ("_early" if year < 2023 else "_modern"),
                    ):
                        names[key] = keys
                        games[key]["ipl", year, r[0]].append(
                            np.column_stack((crps, brier))
                        )
                        tails[key].append(risks)
            print(year, flush=True)
    out = {k: summarize(games[k], tails[k], names[k]) for k in games}
    for group in ("first", "chase"):
        for k in ("matches", "overs"):
            if out[group][k] != ref[group][k]:
                raise ValueError("Panel mismatch")
        for i, model in enumerate(("A", "B")):
            np.testing.assert_allclose(
                out[group]["scores"][model], ref[group]["scores"][i], atol=1e-9, rtol=0
            )
    rates = out["first"]["calibration"]["15+"]
    high = out["first"]["contrasts"]["D-A"]["high"]
    out.update(
        passed=max(high) < 0
        and abs(rates["D"] - rates["actual"]) < abs(rates["A"] - rates["actual"]),
        max_omitted=dict(omitted),
        final=example,
    )
    return out


if __name__ == "__main__":
    with threadpool_limits(1):
        report = run(
            load("ipl_json.zip"), json.loads(Path("first-par.json").read_bytes())
        )
    Path("innings-split.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print(report["passed"], report["first"]["contrasts"])
