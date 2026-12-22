"""Curve v3 without third-party packages. website/js/curve.js mirrors this file."""

import json
import math
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "website/data/live-data.js"


def load(league, year, path=DATA):
    """The model the live page is using, so the log matches what people saw."""
    m = json.loads(path.read_text().removeprefix("var LIVE=").rstrip().rstrip(";"))[league]
    if m["year"] != year:
        raise LookupError(f"Live model for {league} is {m['year']}, need {year}: run companion.export")
    return m


def simple_first_win(m, point, score, lost, target):
    """The rule any model must beat: run rate, wickets lost and balls left."""
    done = 0 if point == "break" else 6 * int(point[5:])
    left = 120 - done
    rate = (target - score) / left if target else score / done
    f = m["simple"][point]
    v = f["intercept"] + math.fsum(
        (a - b) / c * d
        for a, b, c, d in zip((rate, lost, left), f["mean"], f["scale"], f["coef"], strict=True)
    )
    return 1 / (1 + math.exp(-v))


def _raw(m, state):
    innings, n, score, lost, target = state
    left = 120 - n
    level = m["par"] / m["mean"][120][0]
    expected, spread = level * m["mean"][left][lost], level * m["sd"][left][lost]
    if innings:
        z = (target - score - 0.5 - expected) / spread
    else:
        z = (score + expected - m["par"]) / math.hypot(
            spread if lost < 10 else 0.0, level * m["sd"][120][0]
        )
    z = min(6.0, max(-6.0, z))
    t = n / 120
    x = (z, z * t, z * t * t, t, lost, lost * t)
    f = m["fit"][innings]
    v = f["intercept"] + math.fsum(
        (a - b) / c * d for a, b, c, d in zip(x, f["mean"], f["scale"], f["coef"], strict=True)
    )
    return 1 / (1 + math.exp(-v))


def first_win(m, state):
    """Chance that the side batting first wins. 0.5 at a tie means a Super Over.

    A wicket must never help the batting side, so take the least favourable
    value among states with the same score and no more wickets down.
    """
    innings, n, score, lost, target = state
    if innings:
        if score >= target:
            return 0.0
        if lost >= 10 or n >= 120:
            return 0.5 if score == target - 1 else 1.0
        return max(_raw(m, (1, n, score, w, target)) for w in range(lost + 1))
    return min(_raw(m, (0, n, score, w, None)) for w in range(lost + 1))


def projected(m, state):
    """Expected final total for the side batting first."""
    _, n, score, lost, _ = state
    if lost >= 10:
        return float(score)
    return score + m["par"] / m["mean"][120][0] * m["mean"][120 - n][lost]
