"""Learn relative delivery rates from completed, unrevised IPL chases."""

import numpy as np
from numba import njit

from eras import PRIOR, normalize, outcome


@njit(cache=True)
def cell(legal, needed, lost):
    # Each phase has an early and late window. Rates are per six legal balls.
    window = (int(legal >= 18) + int(legal >= 36) + int(legal >= 66)
              + int(legal >= 90) + int(legal >= 108))
    rate = 6 * needed / (120 - legal)
    pressure = int(rate >= 6) + int(rate >= 8) + int(rate >= 10) + int(rate >= 12)
    return window, min(lost // 3, 3), pressure


def observations(match):
    """Build the state BEFORE every delivery. Extras and wickets can coincide."""
    info = match["info"]
    if (len(match["innings"]) < 2 or info["overs"] != 20
            or "method" in info["outcome"] or info["outcome"].get("result") == "no result"):
        return
    innings = match["innings"][1]
    target = innings.get("target", {})
    if target.get("overs") != 20 or not target.get("runs"):
        return
    legal = lost = runs = 0
    for over in innings["overs"]:
        for ball in over["deliveries"]:
            needed = target["runs"] - runs
            if legal >= 120 or lost >= 10 or needed <= 0:
                return
            yield (*cell(legal, needed, lost), outcome(ball))
            runs += ball["runs"]["total"]
            lost += sum(w["kind"] != "retired hurt" for w in ball.get("wickets", []))
            legal += not {"wides", "noballs"}.intersection(ball.get("extras", {}))


def concentration(counts, mean):
    """Dirichlet moment estimate after removing finite-cell sampling variance."""
    n = counts.sum(axis=1)
    keep = n >= 2
    if keep.sum() < 2:
        return 160.
    n = n[keep]
    squared = ((counts[keep] / n[:, None] - mean)**2).sum(axis=1)
    variance = 1 - mean @ mean
    # E[n ||freq - mean||^2] = variance * (1 + (n-1)/(kappa+1)).
    excess = (n @ squared / variance - len(n)) / (n-1).sum()
    return np.clip(1 / max(excess, 1e-6) - 1, 30., 2000.)


class Chase:
    def __init__(self):
        self.counts = np.zeros((6, 4, 5, 9))
        self.through = ""

    def update(self, match):
        day = match["info"]["dates"][-1]
        if day < self.through:
            raise ValueError("Chase data out of order")
        self.through = day
        for index in observations(match):
            self.counts[index] += 1

    def rates(self, day):
        if self.through >= day:
            raise ValueError("Chase history crosses forecast cutoff")
        phase = self.counts.reshape(3, -1, 9)
        means = normalize(phase.sum(axis=1) + PRIOR)
        prior = np.array([concentration(c, m) for c, m in zip(phase, means)])
        posterior = normalize(phase + (prior[:, None]*means)[:, None, :])
        return means, posterior.reshape(self.counts.shape)


def chase_tables(cdf, rates):
    means, posterior = rates
    ratio = posterior / means.repeat(2, axis=0)[:, None, None, :]
    weights = np.diff(cdf[1], axis=-1, prepend=0.)
    windows = [cell(over * 6, 1, 0)[0] for over in range(20)]
    probs = weights[:, :, None, None, :] * ratio[windows, None, :, :, :]
    return normalize(probs).cumsum(axis=-1)


def diagnostic(match, rates):
    means, posterior = rates
    losses = [(-np.log(means[w//2, e]), -np.log(posterior[w, k, r, e]))
              for w, k, r, e in observations(match)]
    if losses:
        phase, state = np.sum(losses, axis=0)
        return dict(n=len(losses), phase=phase, state=state)
