"""First-innings prefix state and direct per-legal-ball contribution estimates."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from bowling_projection import bounded_counts
from cricket import team
from opportunity import LENGTHS


ENDS = LENGTHS.cumsum()


def legal_rates(probabilities, conversion):
    """Ratio of expected rewards to legal deliveries at fixed state."""
    events = probabilities @ conversion
    if (events[..., 2] <= 0).any():
        raise ValueError("No probability of a legal delivery")
    return events[..., :2] / events[..., 2:]


@dataclass
class State:
    batting: str
    slots: list
    score: int = 0
    legal: int = 0
    wickets: int = 0
    out: set = field(default_factory=set)
    retired: set = field(default_factory=set)
    pair: set = field(default_factory=set)
    faced: Counter = field(default_factory=Counter)
    overs: dict = field(default_factory=lambda: defaultdict(set))
    last: int = -1

    def observe(self, over, ball, ids):
        for sub in ball.get("replacements", {}).get("match", []):
            role = int(team(sub["team"]) != self.batting)
            xi = self.slots[role]
            xi[xi.index(ids[sub["out"]])] = ids[sub["in"]]
        striker = ids[ball["batter"]]
        self.pair = {striker, ids[ball["non_striker"]]}
        self.retired.difference_update(self.pair)
        for w in ball.get("wickets", []):
            pid = ids[w["player_out"]]
            self.pair.discard(pid)
            if w["kind"] in ("retired hurt", "retired not out"):
                self.retired.add(pid)
            else:
                self.out.add(pid)
                self.wickets += 1
        self.overs[ids[ball["bowler"]]].add(over)
        self.last = over
        extras = ball.get("extras", {})
        self.faced[striker] += int("wides" not in extras)
        self.score += ball["runs"]["total"]
        legal = not {"wides", "noballs"}.intersection(extras)
        self.legal += int(legal)
        return legal and self.legal in (36, 60, 90)

    def participants(self, role):
        # A scorecard can record the substitution after the batter has appeared.
        # Reserve their active share without inferring who was replaced.
        xi = self.slots[role]
        return xi if role else xi + sorted(self.pair.difference(xi))

    def allocations(self, shares, budgets, hazard):
        remaining = np.minimum(LENGTHS, np.maximum(0, ENDS - self.legal))
        budget = budgets * remaining / LENGTHS
        batters, bowlers = self.participants(0), self.participants(1)
        result = np.zeros((2, 3, len(batters)))
        if self.wickets == 10:
            return result
        active = np.array([p in self.pair for p in batters])
        waiting = np.array(
            [p not in self.out | self.retired | self.pair for p in batters]
        )
        survival = 1.0
        stages = np.flatnonzero(remaining)
        for s in stages:
            # Current pair has first claim; do not infer an incoming batter.
            weights = survival * (1 - hazard[s] / 2) ** np.arange(remaining[s])
            reserve = weights.mean() * budget[0, s] / 2
            survival *= (1 - hazard[s] / 2) ** remaining[s]
            row = result[0, s]
            row[active] = reserve
            mask = waiting if waiting.any() else active
            if mask.any():
                q = np.pad(
                    shares[0, s], (0, len(batters) - 11), constant_values=1 / 11
                )[mask]
                row[mask] += (budget[0, s] - row.sum()) * q / q.sum()
        quota = np.array([max(0, 24 - 6 * len(self.overs.get(p, ()))) for p in bowlers])
        live = quota > 0
        blocked = np.array([self.last in self.overs.get(p, ()) for p in bowlers])
        overs = np.broadcast_to(
            remaining[stages, None] // 6, (len(stages), len(bowlers))
        ).copy()
        overs[0, blocked] -= 1
        caps = 6 * ((overs + 1) // 2)
        b = budget[1, stages]
        raw = shares[1, stages][:, live] * b[:, None]
        counts = bounded_counts(raw, b, quota[live], caps[:, live])
        result[1][np.ix_(stages, np.flatnonzero(live))] = counts
        return result


def legal_variance(probabilities, moments):
    """Variance through the next legal ball under iid fixed-state attempts.

    Columns: E[R], E[legal], E[R^2], E[R * legal] within each class.
    The renewal reward residual R - mean * legal has mean zero.
    """
    runs, legal, squared, joint = (probabilities @ moments).T
    if np.any(legal <= 0):
        raise ValueError("No probability of a legal delivery")
    mean = runs / legal
    return (squared - 2 * mean * joint + mean**2 * legal) / legal


def contribution(state, plan, profile, model, par, *, moments=None, phase_effects=None):
    """Change one role at a time relative to a zero-residual player."""
    scaler, clf, median, conversion, hazard = model
    allocations = state.allocations(*plan, hazard)
    effects = np.zeros((2, 2 if moments is None else 3))
    for role, stage in zip(*np.nonzero(allocations.sum(axis=2))):
        players = state.participants(role)
        weights = allocations[role, stage, : len(players)]
        x = np.zeros((len(players), 32))
        x[:, 2 * stage] = 1
        x[:, 6 + min(3, state.wickets // 3)] = 1
        x[:, 11:13] = median
        x[:, 13] = par
        for j, pid in enumerate(players):
            if not weights[j]:
                continue
            exposure, vector = profile(role, pid, stage)
            x[j, 11 + role] = np.log1p(exposure)
            if role == 0:
                x[j, 10] = np.log1p(state.faced[pid])
                x[j, 14:22] = vector
            else:
                x[j, 22:] = vector
        neutral = x.copy()
        neutral[:, 14:] = 0
        p = clf.predict_proba(scaler.transform(np.vstack((x, neutral))))
        actual, reference = np.split(legal_rates(p, conversion[stage]), 2)
        change = weights @ (actual - reference)
        effects[role, :2] += change
        if phase_effects is not None:
            phase_effects[stage] += change
        if moments is not None:
            var, neutral_var = np.split(legal_variance(p, moments[stage]), 2)
            effects[role, 2] += weights @ (var - neutral_var)
    return effects
