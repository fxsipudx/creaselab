"""Classifier sensitivity check; synthetic outcomes are not cricket results."""
import json
from collections import defaultdict
import numpy as np
from threadpoolctl import threadpool_limits
from shot_replay import build
from cricket import load
from shot_labels import load_labels
from delivery_study import losses, design


def shuffle_within_match(D, rows, rng):
    S = D.copy()
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        groups[row["id"]].append(i)
    for idx in groups.values():
        S[idx] = D[rng.permutation(idx)]
    return S


def synthetic(D, years, rng):
    total = D.sum(axis=1)
    fit = np.isin(years, (2019, 2020))
    sd = total[fit].std()
    z = np.clip(total / (sd or 1.0), -2, 2)[:, None]
    base = np.array([0.30, 0.45, 0.11, 0.05, 0.05, 0.04])
    effect = np.array([-0.4, 0.1, 0.3, 0.5, -0.8, 0])
    logit = np.log(base) + z * effect
    p = np.exp(logit - logit.max(axis=1, keepdims=True))
    p /= p.sum(axis=1, keepdims=True)
    cdf = p.cumsum(axis=1)
    cdf[:, -1] = 1.0
    return (rng.random(len(p))[:, None] > cdf).sum(axis=1)


def evaluate(mats, train, test, target):
    return {
        k: np.asarray(losses(M, train, test, target), dtype=float).mean(axis=0).tolist()
        for k, M in mats.items()
    }


def main():
    matches = [
        (mid, m)
        for mid, m in load("ipl_json.zip")
        if m["info"]["dates"][0][:4] <= "2024"
    ]
    rows, X, _ = build(matches, load_labels(matches))
    years = np.array([int(r["date"][:4]) for r in rows])
    y = np.array([int(r["y"]) for r in rows])
    C = np.column_stack((design(rows)["history"], X[:, :29]))
    D = X[:, 29:35]
    rng = np.random.default_rng(42)
    S = shuffle_within_match(D, rows, rng)
    ys = synthetic(D, years, rng)
    mats = {"C": C, "shuffled": np.column_stack((C, S)), "D": np.column_stack((C, D))}
    for year in range(2021, 2025):
        train = np.flatnonzero((years >= 2019) & (years < year))
        test = np.flatnonzero(years == year)
        print(
            json.dumps(
                {
                    "year": year,
                    "n": len(test),
                    "real": evaluate(mats, train, test, y),
                    "synthetic": evaluate(mats, train, test, ys),
                }
            )
        )


if __name__ == "__main__":
    with threadpool_limits(2):
        main()
