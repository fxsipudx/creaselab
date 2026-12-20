import numpy as np
from cricket import balls


def _get(obj, key, default=None):
    if hasattr(obj, "get"):
        return obj.get(key, default)
    return getattr(obj, key, default)


def transitions(match):
    info = _get(match, "info", {})
    if _get(_get(info, "outcome", {}), "method"):
        return []
    innings = _get(match, "innings", [])
    if len(innings) < 2:
        return []
    if _get(_get(innings[1], "target", {}), "overs") != 20:
        return []

    rows = []
    b, w = 120, 0
    for inn, over, ball in balls(match):
        if inn != 0:
            break
        extras = _get(ball, "extras", {}) or {}
        legal = int("wides" not in extras and "noballs" not in extras)
        wickets = _get(ball, "wickets", []) or []
        if isinstance(wickets, dict):
            wickets = [wickets]
        out = sum(_get(x, "kind") != "retired hurt" for x in wickets)
        if b <= 0 or w >= 10 or out > 1:
            return []
        runs = _get(_get(ball, "runs", {}), "total")
        rows.append((b, w, legal, out, runs))
        b -= legal
        w += out
    return rows if b == 0 or w == 10 else []


class Resource:
    def __init__(self):
        self.counts = np.zeros((20, 10, 2, 2))
        self.runs = np.zeros((20, 10))

    def update(self, rows):
        for b, w, legal, out, runs in rows:
            over = (b - 1) // 6
            self.counts[over, w, legal, out] += 1
            self.runs[over, w] += runs

    def table(self):
        pooled_counts = self.counts.sum(axis=1)
        pooled_runs = self.runs.sum(axis=1)
        probs = np.empty((20, 10, 2, 2))
        means = np.empty((20, 10))
        for over in range(20):
            pooled_n = pooled_counts[over].sum()
            if pooled_n:
                base_probs = pooled_counts[over] / pooled_n
                base_mean = pooled_runs[over] / pooled_n
            else:
                base_probs = np.array([[0.0, 0.0], [0.95, 0.05]])
                base_mean = 1.4
            for w in range(10):
                n = self.counts[over, w].sum()
                prior = 150 * base_probs
                probs[over, w] = (self.counts[over, w] + prior) / (n + 150)
                means[over, w] = (self.runs[over, w] + 150 * base_mean) / (n + 150)

        V = np.zeros((121, 11))
        for b in range(1, 121):
            over = (b - 1) // 6
            for w in range(9, -1, -1):
                p = probs[over, w]
                value = (
                    means[over, w]
                    + p[1, 1] * V[b - 1, w + 1]
                    + p[1, 0] * V[b - 1, w]
                    + p[0, 1] * V[b, w + 1]
                ) / (1 - p[0, 0])
                V[b, w] = max(value, V[b - 1, w], V[b, w + 1])
        return V


def prices(rows, V):
    return [
        float(V[b - legal, w] - V[b - legal, w + 1]) for b, w, legal, out, runs in rows
    ]


def added(rows, V):
    return [
        float(runs + V[b - legal, w + out] - V[b, w]) for b, w, legal, out, runs in rows
    ]
