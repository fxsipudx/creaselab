import json, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from shot_labels import load_labels
from live_data import build
from live_types import predict_types, adapt
from live_fit import fit
from live_study import shuffled_matrix

BASE = np.array([0.30, 0.45, 0.11, 0.05, 0.05, 0.04])
EFFECTS = np.array([-0.4, 0.1, 0.3, 0.5, -0.8, 0])


def softmax(x):
    x = x - x.max(axis=1, keepdims=True)
    e = np.exp(x)
    return e / e.sum(axis=1, keepdims=True)


def mean_nll(probs, truth):
    return float(-np.log(probs[np.arange(len(truth)), truth]).mean())


def main():
    matches = load("ipl_json.zip")
    rows, A, B, C, y = build(matches, load_labels(matches))
    p = predict_types(rows)
    q = adapt(rows, p)
    years = np.array([int(r["year"]) for r in rows])
    diff = q[:, 0] - p[:, 0]
    z = np.clip(diff / np.nanstd(diff[years == 2020]), -2, 2)
    z[np.isnan(z)] = 0.0
    synthetic = np.zeros(len(rows), dtype=int)
    chosen = (years >= 2020) & (years <= 2024)
    cdf = softmax(np.log(BASE) + z[chosen, None] * EFFECTS).cumsum(axis=1)
    cdf[:, -1] = 1.0
    rng = np.random.default_rng(77)
    synthetic[chosen] = (cdf < rng.random(len(cdf))[:, None]).sum(axis=1)
    matrices = {
        "B": B,
        "D": np.column_stack((B, p)),
        "E": np.column_stack((B, p, q)),
        "shuffled": shuffled_matrix(rows, B, p),
    }
    for year in range(2021, 2025):
        train = np.flatnonzero((years >= 2020) & (years < year))
        test = np.flatnonzero(years == year)
        out = {"year": year, "n": len(test)}
        for name, X in matrices.items():
            pred = fit(X, synthetic, train, test)
            out[name] = mean_nll(pred, synthetic[test])
        print(json.dumps(out))


if __name__ == "__main__":
    warnings.simplefilter("error", ConvergenceWarning)
    with threadpool_limits(1):
        main()
