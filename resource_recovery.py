"""Synthetic batter skill recovery, not historical forecasts."""
import json

import numpy as np

from resource_value import Resource


def design(rng):
    V = np.zeros((121, 11))
    for b in range(1, 121):
        for w in range(10):
            d = 0.04 + 0.04 * (b <= 30)
            h = 0.20 + 0.08 * (b <= 30) - 0.013 * w
            V[b, w] = 4 * h + 1 - d - h + (1 - d) * V[b - 1, w] + d * V[b - 1, w + 1]
    rows = []
    for _ in range(600):
        b, w = 120, 0
        while b > 0 and w < 10:
            d = 0.04 + 0.04 * (b <= 30)
            h = 0.20 + 0.08 * (b <= 30) - 0.013 * w
            u = rng.random()
            if u < d:
                out, runs = 1, 0
            elif u < d + h:
                out, runs = 0, 4
            else:
                out, runs = 0, 1
            rows.append((b, w, 1, out, runs))
            b -= 1
            w += out
    model = Resource()
    model.update(rows)
    return rows, model.table(), V


def run(seed):
    rng = np.random.default_rng(seed)
    rows, E, V = design(rng)
    H = rng.uniform(-0.04, 0.04, (100, 1))
    D = rng.uniform(-0.02, 0.02, (100, 1))
    rows = np.asarray(rows)
    rb = rows[:, 0].astype(int)
    rw = rows[:, 1].astype(int)
    idx = rng.integers(len(rows), size=400)
    b = rb[idx]
    w = rw[idx]
    death = b <= 30
    d = 0.04 + 0.04 * death + D
    h = 0.20 + 0.08 * death - 0.013 * w + H
    u = rng.random((100, 400))
    out = u < d
    runs = (u >= d) * (1 + 3 * (u < d + h))
    vm = V[b - 1, w] - V[b - 1, w + 1]
    skill = (3 * H - (1 + vm) * D).mean(axis=1)
    em = E[b - 1, w] - E[b - 1, w + 1]
    constant = (E[rb - 1, rw] - E[rb - 1, rw + 1]).mean()
    prices = {"fixed": 5.0, "constant": constant, "dynamic": em, "oracle": vm}
    target = skill - skill.mean()

    def rmse(x):
        x = x - x.mean()
        return float(np.sqrt(np.mean((x - target) ** 2)))

    return {k: rmse((runs - p * out).mean(axis=1)) for k, p in prices.items()}


if __name__ == "__main__":
    print(json.dumps([run(seed) for seed in range(20)]))
