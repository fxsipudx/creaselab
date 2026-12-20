import json, warnings
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load, balls
from live_data import build
from live_fit import fit


def context(matches):
    out = []
    for mid, m in matches:
        year = int(str(m["info"]["dates"][0])[:4])
        if not 2019 <= year <= 2024:
            continue
        faced, free, last_inn = {}, False, None
        for inn, over, b in balls(m):
            if inn != last_inn:
                faced, free, last_inn = {}, False, inn
            batter = b["batter"]
            prior = faced.get(batter, 0)
            out.append([float(prior == 0), np.log1p(prior), float(free)])
            extras = b.get("extras", {})
            wide = "wides" in extras
            if not wide:
                faced[batter] = prior + 1
            if "noballs" in extras:
                free = True
            elif not wide:
                free = False
    return np.asarray(out, dtype=float).reshape(-1, 3)


def logloss(probs, y):
    y = np.asarray(y, dtype=int)
    p = np.clip(np.asarray(probs), 1e-15, 1.0)
    return float(-np.log(p[np.arange(len(y)), y]).mean())


def main():
    warnings.simplefilter("error", ConvergenceWarning)
    matches = load("ipl_json.zip")
    rows, A, B, C, y = build(matches, {})
    z = context(matches)
    assert len(z) == len(y)
    years = np.asarray([int(r["year"]) for r in rows])
    configs = [
        ("A", A),
        ("B", B),
        ("A+context", np.hstack([A, z])),
        ("B+context", np.hstack([B, z])),
        ("A+striker", np.hstack([A, z[:, :2]])),
        ("A+freehit", np.hstack([A, z[:, 2:]])),
    ]
    for year in range(2021, 2025):
        train = np.flatnonzero((years >= 2020) & (years < year))
        test = np.flatnonzero(years == year)
        result = {"year": year, "n": len(test)}
        for name, X in configs:
            result[name] = logloss(fit(X, y, train, test), y[test])
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    with threadpool_limits(1):
        main()
