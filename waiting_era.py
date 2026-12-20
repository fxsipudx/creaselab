import json, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from depth_features import MODELS
from depth_fit import matrices
from depth_replay import build
from progression_fit import predict


def mean_logloss(y, p):
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(p, dtype=float), 1e-15, 1.0)
    return float(-np.log(p[np.arange(len(y)), y]).mean())


def evaluate(rows, start, end, cutoff):
    shift = 2023 - cutoff
    sub = [
        (m, yr + shift, f, target, tr)
        for m, yr, f, target, tr in rows
        if start <= yr <= end
    ]
    X, names, y, years = matrices(sub)
    test = np.asarray(years) >= 2023
    yt = np.asarray(y)[test]
    losses = {
        k: mean_logloss(yt, predict(X, names, y, years, MODELS[k]))
        for k in ("B", "role", "D", "E", "shuffled")
    }
    return {
        "cutoff": cutoff,
        "train_years": [start, cutoff - 1],
        "test_years": [cutoff, end],
        "n": int(len(yt)),
        "logloss": losses,
    }


def main():
    warnings.simplefilter("error", ConvergenceWarning)
    with threadpool_limits(1):
        rows, _ = build(load("ipl_json.zip"))
        out = {
            "2016-2022": evaluate(rows, 2016, 2022, 2020),
            "2023-2026": evaluate(rows, 2023, 2026, 2025),
        }
    print(json.dumps(out))


if __name__ == "__main__":
    main()
