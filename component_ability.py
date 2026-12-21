"""Point-in-time component histories for the IPL delivery ladder."""

from collections import defaultdict
from datetime import date

import numpy as np

import cricket
from era_ratings import features
from over_data import CREDIT, phase
from resource_level import levels
from venue import HALF_LIFE, PRIOR_BALLS, canonical


PRIOR = np.tile([0.15, 0.45, 0.30, 0.05, 0.04], (2, 1))
EXPOSURE = np.array(
    [[[1, 1, 1, 1, 0], [1, 1, 1, 1, 1]], [[0, 0, 0, 0, 0], [0, 0, 0, 0, 1]]]
)


def observation(ball):
    illegal = int(bool({"wides", "noballs"}.intersection(ball.get("extras", {}))))
    runs = ball["runs"]
    kinds = {
        w["kind"] for w in ball.get("wickets", []) if w["player_out"] == ball["batter"]
    }
    values = np.tile(
        [
            runs["batter"] in (4, 6) and not runs.get("non_boundary"),
            1 <= runs["batter"] <= 3,
            runs["total"] == 0,
            False,
            illegal,
        ],
        (2, 1),
    )
    values[0, 3] = bool(kinds - {"retired hurt", "retired not out"})
    values[1, 3] = bool(kinds & CREDIT)
    n = EXPOSURE[illegal]
    return n, values * n


def shrinkage(cells):
    """Each row contains counts, residual sums and sums of squares."""
    if not cells:
        return np.full(5, 100.0)
    n, s, q = np.stack(cells).transpose(1, 0, 2)
    count = n.sum(axis=0)
    pairs = (n * (n - 1)).sum(axis=0)
    mean2 = (s.sum(axis=0) / np.maximum(count, 1)) ** 2
    signal = (s * s - q).sum(axis=0) / np.maximum(pairs, 1) - mean2
    variance = q.sum(axis=0) / np.maximum(count, 1) - mean2
    k = np.divide(variance - signal, signal, out=np.full(5, 4000.0), where=signal > 0)
    return np.where(pairs > 0, np.clip(k, 50, 4000), 100.0)


class Components:
    def __init__(self):
        self.environment = defaultdict(lambda: np.zeros((2, 2, 5)))
        self.ground = defaultdict(lambda: np.zeros((2, 2, 5)))
        self.players = {}
        self.moments = [defaultdict(lambda: np.zeros((3, 5))) for _ in range(2)]
        self.through = 0

    def strengths(self):
        return np.stack([shrinkage(list(v.values())) for v in self.moments])

    def player(self, key, day):
        if key not in self.players:
            return np.zeros((3, 2, 5))
        stamp, stats = self.players[key]
        return stats * 2 ** ((stamp - day) / 365)

    def baseline(self, stage, context, ground, day):
        weight = 2 ** ((self.through - day) / HALF_LIFE)
        n, s = self.environment[stage] * weight
        base = (s + 100 * PRIOR) / (n + 100)
        n, s = self.environment[context] * weight
        base = (s + 150 * base) / (n + 150)
        n, s = self.ground[ground]
        return base, np.clip(base + s / (n + PRIOR_BALLS), 0, 1)

    def prepare(self, match, k):
        """Return pre-ball predictors and a separate, delayed update batch."""
        info = match["info"]
        day = date.fromisoformat(info["dates"][0]).toordinal()
        if day <= self.through:
            raise ValueError("Component history crosses cutoff")
        ids = info["registry"]["people"]
        venue = canonical(info["venue"])
        cache, contexts = {}, {}
        lost = [0, 0]
        rows, updates = [], []
        for inn, over, ball in cricket.balls(match):
            stage = phase(over)
            keys = ((0, ids[ball["batter"]]), (1, ids[ball["bowler"]]))
            for key in keys:
                if (key, stage) not in cache:
                    role = key[0]
                    stats = self.player(key, day)
                    n, s = np.stack((stats[stage], stats.sum(axis=0)), axis=1)
                    fixed = s / (n + 100)
                    width = 4 + role
                    cache[key, stage] = (
                        fixed[0],
                        fixed[:, :width].ravel(),
                        (s / (n + k[role]))[:, :width].ravel(),
                    )
            bat, bowl = (cache[key, stage] for key in keys)
            rows.append(np.concatenate((bat[1], bowl[1], bat[2], bowl[2])))
            context = (stage, inn, min(3, lost[inn] // 3))
            ground = (stage, venue)
            if context not in contexts:
                contexts[context] = self.baseline(stage, context, ground, day)
            base, expected = contexts[context]
            n, values = observation(ball)
            residual = values - n * (expected + np.stack((bowl[0], bat[0])))
            updates.append(
                (keys, context, ground, n, values, values - n * base, residual)
            )
            lost[inn] += sum(
                w["kind"] not in ("retired hurt", "retired not out")
                for w in ball.get("wickets", [])
            )
        return rows, updates

    def release(self, end, updates):
        day = date.fromisoformat(end).toordinal()
        if day < self.through:
            raise ValueError("Nonchronological release")
        if self.through and day != self.through:
            for cell in self.environment.values():
                cell *= 2 ** ((self.through - day) / HALF_LIFE)
        self.through = day
        for keys, context, ground, n, values, local, residual in updates:
            stage = context[0]
            for key in (stage, context):
                self.environment[key][0] += n
                self.environment[key][1] += values
            self.ground[ground][0] += n
            self.ground[ground][1] += local
            for key in keys:
                role, pid = key
                if key not in self.players or self.players[key][0] != day:
                    self.players[key] = day, self.player(key, day)
                stats = self.players[key][1][stage]
                stats[0] += n[role]
                stats[1] += residual[role]
                cell = self.moments[role][pid, end[:4]]
                cell[0] += n[role]
                cell[1] += residual[role]
                cell[2] += residual[role] ** 2


def panel(matches, *, snapshot=None):
    scalar, components = cricket.Ratings(), Components()
    pars = dict(levels(matches))
    pending = []
    strengths = {}
    keys, batches = [], []
    for mid, m in matches:
        day, end = m["info"]["dates"][0], m["info"]["dates"][-1]
        year = int(day[:4])
        if day > end or end[:4] != day[:4]:
            raise ValueError("Invalid annual cutoff")
        pending.sort(key=lambda item: item[0])
        while pending and pending[0][0] < day:
            finished, old, updates = pending.pop(0)
            scalar.update(old, cricket.fixture(old), None)
            components.release(finished, updates)
        if year not in strengths:
            strengths[year] = components.strengths()
        if snapshot is not None:
            snapshot(mid, day, scalar, components)
        vectors, updates = components.prepare(m, strengths[year])
        pending.append((end, m, updates))
        if not vectors:
            continue
        base = np.array(list(features(m, (scalar, scalar))))
        par, par_through = pars[mid]
        keys.append(
            dict(
                id=mid,
                year=year,
                n=len(base),
                date=day,
                through=scalar.through,
                par=par,
                par_through=par_through,
            )
        )
        batches.append(
            np.column_stack(
                (
                    base[:, :5],
                    np.full(len(base), par),
                    base[:, 5:7],
                    vectors,
                    base[:, -1],
                )
            )
        )
    return keys, np.vstack(batches), strengths
