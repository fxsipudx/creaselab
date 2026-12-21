import json, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from depth_replay import build
from depth_fit import matrices
from progression_fit import predict
from depth_features import MODELS


def main():
    rows, _ = build(load("ipl_json.zip"))
    X, names, _, years = matrices(rows)
    train = years < 2023
    d = np.asarray(X[:, names == "D"].sum(axis=1)).ravel()
    z = np.clip((d - d[train].mean()) / d[train].std(), -2, 2)
    logits = np.log(np.array([0.33, 0.42, 0.16, 0.05, 0.04]))
    logits = logits + z[:, None] * np.array([-0.3, 0, 0.5, 0.4, 0])
    probs = np.exp(logits - logits.max(axis=1, keepdims=True))
    probs /= probs.sum(axis=1, keepdims=True)
    rng = np.random.default_rng(42)
    synthetic = np.array([rng.choice(5, p=p) for p in probs])
    truth = synthetic[years >= 2023]
    out = {}
    for k in ("role", "E", "shuffled"):
        p = predict(X, names, synthetic, years, MODELS[k])
        loss = -np.log(np.clip(p[np.arange(len(truth)), truth], 1e-15, 1))
        out[k] = float(loss.mean())
    return out


if __name__ == "__main__":
    warnings.simplefilter("error", ConvergenceWarning)
    with threadpool_limits(1):
        print(json.dumps(main(), indent=2))
