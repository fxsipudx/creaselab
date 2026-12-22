"""Curve v3.2 without third-party packages. website/js/curve.js mirrors this file."""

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


# Nine equally likely spots on a bell curve, and how much wider real innings are
# than independent balls would make them.
SPOTS = (-1.593219, -0.967422, -0.589456, -0.282216, 0.0, 0.282216, 0.589456, 0.967422, 1.593219)
WIDER = 1.35


def _through_chase(m, n, score, lost):
    """First-innings chance, by asking the chase model about likely totals."""
    if lost >= 10 or n >= 120:
        return _raw(m, (1, 0, 0, 0, score + 1))
    level = m["par"] / m["mean"][120][0]
    mid, spread = score + level * m["mean"][120 - n][lost], WIDER * level * m["sd"][120 - n][lost]
    return math.fsum(_raw(m, (1, 0, 0, 0, max(score, mid + s * spread) + 1)) for s in SPOTS) / len(SPOTS)


def _first_innings(m, n, score, lost):
    """After ten overs, shift steadily to the chase model so the break is no jump."""
    part = max(0.0, (n - 60) / 60)
    own = _raw(m, (0, n, score, lost, None))
    return own if not part else (1 - part) * own + part * _through_chase(m, n, score, lost)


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
    if lost >= 10 or n >= 120:
        return _through_chase(m, n, score, lost)
    here = min(_first_innings(m, n, score, w) for w in range(lost + 1))
    # Still batting is never worse than being all out for the same score.
    return max(here, _through_chase(m, n, score, 10))


def projected(m, state):
    """Expected final total for the side batting first."""
    _, n, score, lost, _ = state
    if lost >= 10:
        return float(score)
    return score + m["par"] / m["mean"][120][0] * m["mean"][120 - n][lost]
