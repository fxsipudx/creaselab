"""Curve v3: one smooth win model for every legal ball. See docs/research/every-ball.md."""

import math
from bisect import bisect_left

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from resource_value import Resource, transitions
from scoreboard_v2 import states

PAR_GAMES = 100
DEFAULT_PAR = 160.0


class Spread(Resource):
    """The annual resource table plus the variance of runs still to come."""

    def __init__(self):
        super().__init__()
        self.squares = np.zeros((20, 10))

    def update(self, rows):
        super().update(rows)
        for b, w, _, _, runs in rows:
            self.squares[(b - 1) // 6, w] += runs * runs

    def tables(self):
        """Mean and standard deviation of runs left, by balls left and wickets lost."""
        mean = self.table()
        n = self.counts.sum(axis=(2, 3))
        pooled = self.counts.sum(axis=1)
        over_n = pooled.sum(axis=(1, 2))
        # The published mean is lifted in rare states so it never falls with more
        # balls or wickets left. The spread needs the unlifted chain throughout.
        chain = np.zeros((121, 11))
        second = np.zeros((121, 11))
        for b in range(1, 121):
            o = (b - 1) // 6
            if over_n[o]:
                base = pooled[o] / over_n[o]
                m0 = self.runs[o].sum() / over_n[o]
                q0 = self.squares[o].sum() / over_n[o]
            else:
                base, m0, q0 = np.array([[0.0, 0.0], [0.95, 0.05]]), 1.4, 4.5
            for w in range(9, -1, -1):
                p = (self.counts[o, w] + 150 * base) / (n[o, w] + 150)
                m = (self.runs[o, w] + 150 * m0) / (n[o, w] + 150)
                q = (self.squares[o, w] + 150 * q0) / (n[o, w] + 150)
                stay = 1 - p[0, 0]
                chain[b, w] = (
                    m
                    + p[1, 1] * chain[b - 1, w + 1]
                    + p[1, 0] * chain[b - 1, w]
                    + p[0, 1] * chain[b, w + 1]
                ) / stay
                after = chain[b, w] - m
                rest = (
                    p[1, 1] * second[b - 1, w + 1]
                    + p[1, 0] * second[b - 1, w]
                    + p[0, 1] * second[b, w + 1]
                )
                second[b, w] = (q + 2 * m * after + rest) / stay
        return mean, np.sqrt(np.maximum(second - chain**2, 1.0))


def features(state, par, mean, sd):
    innings, n, score, lost, target = state
    left = 120 - n
    level = par / mean[120][0]
    expected, spread = level * mean[left][lost], level * sd[left][lost]
    if innings:
        z = (target - score - 0.5 - expected) / spread
    else:
        z = (score + expected - par) / math.hypot(
            spread if lost < 10 else 0.0, level * sd[120][0]
        )
    z = min(6.0, max(-6.0, z))
    t = n / 120
    return [z, z * t, z * t * t, t, lost, lost * t]


def eligible_total(match):
    """The first-innings total if it may count towards par."""
    o = match["info"]["outcome"]
    if len(match["innings"]) < 2 or o.get("method"):
        return None
    if not (o.get("winner") or o.get("eliminator")):
        return None
    target = match["innings"][1].get("target", {})
    return target["runs"] - 1 if target.get("overs") == 20 else None


def par_clock(matches):
    done = sorted(
        ((m["info"]["dates"][-1], t) for _, m in matches if (t := eligible_total(m)) is not None),
        key=lambda x: x[0],
    )
    ends = [d for d, _ in done]

    def par(day):
        recent = [t for _, t in done[max(0, bisect_left(ends, day) - PAR_GAMES) : bisect_left(ends, day)]]
        return sum(recent) / len(recent) if recent else DEFAULT_PAR

    return par


def label(match):
    o = match["info"]["outcome"]
    winner = o.get("winner") or o.get("eliminator") or o.get("bowl_out")
    return None if not winner else int(winner == match["innings"][0]["team"])


class Seasons:
    """Walks an archive once. `fit(year)` sees only earlier calendar years."""

    def __init__(self, matches):
        self.matches = matches
        self.par = par_clock(matches)

    def years(self, start, stop):
        """Yield (year, mean, sd, models) with everything from earlier years."""
        spread, rows, i = Spread(), {0: [], 1: []}, 0
        first = int(self.matches[0][1]["info"]["dates"][0][:4])
        for year in range(first, stop):
            mean, sd = spread.tables()
            if year >= start:
                yield year, mean, sd, {k: fit(v) for k, v in rows.items()}
            batch = []
            while i < len(self.matches) and int(self.matches[i][1]["info"]["dates"][0][:4]) == year:
                batch.append(self.matches[i][1])
                i += 1
            for m in batch:
                spread.update(transitions(m))
                y = label(m) if m["innings"] else None
                if y is None or m["info"]["outcome"].get("method"):
                    continue
                par = self.par(m["info"]["dates"][0])
                seen = {0: [], 1: []}
                for s in states(m):
                    seen[s[0]].append(features(s, par, mean, sd))
                for k, x in seen.items():
                    if x:
                        rows[k].append((x, y))


def fit(groups):
    x = np.concatenate([np.asarray(g) for g, _ in groups])
    y = np.concatenate([np.full(len(g), y) for g, y in groups])
    weight = np.concatenate([np.full(len(g), 1 / len(g)) for g, _ in groups])
    weight *= len(weight) / weight.sum()
    model = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=2000))
    return model.fit(x, y, logisticregression__sample_weight=weight)


def settled(state):
    """First side's chance when the rules already decide it, otherwise None."""
    innings, n, score, lost, target = state
    if not innings:
        return None
    if score >= target:
        return 0.0
    if lost >= 10 or n >= 120:
        return 0.5 if score == target - 1 else 1.0
    return None


def predict(models, state, par, mean, sd):
    done = settled(state)
    if done is not None:
        return done
    return float(models[state[0]].predict_proba([features(state, par, mean, sd)])[0, 1])
