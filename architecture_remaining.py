"""Direct IPL remaining-run regression; no simulated or future deliveries."""
import json

import numpy as np
from catboost import CatBoostRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits

from environment_data import games


def examples(games, cut):
    for g in games:
        hits = np.flatnonzero(np.cumsum(g["legal"]) == cut * 6)
        if not len(hits):
            continue
        n = int(hits[0]) + 1
        if n >= len(g["y"]):
            continue
        runs, boundaries, wickets = g["y"][:n].sum(axis=0)
        # At over end the next bowler need not be known. Use no next-ball fields.
        f = {
            **g["base"],
            "runs": runs / 100,
            "boundaries": boundaries / 10,
            "lost": wickets / 5,
            "year": (g["year"] - 2016) / 5,
        }
        yield g["year"], f, g["y"][n:, 0].sum()


def run(rows):
    years = np.array([r[0] for r in rows])
    y = np.array([r[2] for r in rows])

    def score(cutoff, end, kind, param):
        train = years < cutoff
        test = (years >= cutoff) & (years < end)
        vec = DictVectorizer(sparse=False)
        x = vec.fit_transform(r[1] for r, b in zip(rows, train) if b)
        xv = vec.transform(r[1] for r, b in zip(rows, test) if b)
        if kind == "ridge":
            model = Ridge(alpha=param)
        else:
            model = CatBoostRegressor(
                depth=4,
                iterations=param,
                learning_rate=0.05,
                random_seed=42,
                verbose=False,
                thread_count=2,
                allow_writing_files=False,
            )
        model.fit(x, y[train])
        return float(np.sqrt(np.mean((model.predict(xv) - y[test]) ** 2)))

    out = {"n": int(sum(years >= 2023))}
    for kind, grid in (("ridge", (0.1, 1, 10, 100)), ("trees", (30, 75, 150, 300))):
        best = min(grid, key=lambda v: score(2021, 2023, kind, v))
        out[kind] = dict(setting=best, rmse=score(2023, 2027, kind, best))
    return out


if __name__ == "__main__":
    with threadpool_limits(1):
        gs = list(games("ipl_json.zip"))
        print(
            json.dumps(
                {cut: run(list(examples(gs, cut))) for cut in (3, 6, 10, 15)}, indent=2
            )
        )
