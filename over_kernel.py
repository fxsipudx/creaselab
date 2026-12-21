"""Deterministic next-over recursion for a bounded empirical event law."""

from collections import Counter

import numpy as np
from numba import njit


LABELS = ("dot", "one", "other running", "four", "six", "dismissal", "illegal")
MAX_ILLEGAL = 6


def event(ball):
    """Class, team and off-bat runs, illegal type, crossing, out end, free-hit eligibility."""
    ex = ball.get("extras", {})
    illegal = 2 if "noballs" in ex else int("wides" in ex)
    runs = ball["runs"]
    total, bat = runs["total"], runs["batter"]
    wickets = [
        w
        for w in ball.get("wickets", [])
        if w["kind"] not in ("retired hurt", "retired not out")
    ]
    if len(wickets) > 1:
        raise ValueError("Unsupported multiple dismissals")
    end = 0
    allowed = True
    if wickets:
        w = wickets[0]
        end = 1 if w["player_out"] == ball["batter"] else 2
        allowed = w["kind"] in (
            "run out",
            "obstructing the field",
            "hit the ball twice",
        )
    boundary = bat in (4, 6) and not runs.get("non_boundary")
    label = (
        6
        if illegal
        else 5
        if end
        else (3 if bat == 4 else 4)
        if boundary
        else min(total, 2)
    )
    running = total - int(bool(illegal)) - ex.get("penalty", 0)
    return label, total, bat, illegal, running % 2, end, int(allowed)


def kernel(counts):
    totals = Counter()
    for e, n in counts.items():
        totals[e[0]] += n
    if set(totals) != set(range(7)):
        raise ValueError("Need all seven classes in training")
    events = sorted(counts)
    return np.asarray(events, dtype=np.int64), np.array(
        [counts[e] / totals[e[0]] for e in events]
    )


@njit(nogil=True)
def propagate(probs, events, weights, opening, need, left):
    """Actors 0/1 are the original pair, 2 is an exchangeable replacement.

    opening=-1 mixes both orders; need=0 denotes a first innings.
    The last legal ball always ends the over. No pruning of small paths.
    """
    max_run = max(1, events[:, 1].max())
    limit = (6 + MAX_ILLEGAL) * max_run + 1
    joint = np.zeros((limit, 11))
    rewards = np.zeros((2, 2))
    transition = np.zeros((3, 2, len(events)))
    for a in range(3):
        for free in range(2):
            for j in range(len(events)):
                if not free or events[j, 6]:
                    transition[a, free, j] = probs[a, events[j, 0]] * weights[j]
            denom = transition[a, free].sum()
            if denom > 0:
                transition[a, free] /= denom
    # Roll legal-ball layers; process illegal counts in ascending order.
    mass = np.zeros((2, MAX_ILLEGAL + 1, min(11, left), 9, 2, limit))
    for a in range(2):
        mass[0, 0, 0, 3 * a + 1 - a, 0, 0] = (
            0.5 if opening < 0 else 1.0 if a == opening else 0.0
        )
    overflow = 0.0
    for legal in range(6):
        layer = legal % 2
        for extras in range(MAX_ILLEGAL + 1):
            for falls in range(min(left, legal + extras + 1)):
                for pair in range(9):
                    a, b = pair // 3, pair % 3
                    if (falls == 0 and pair != 1 and pair != 3) or (
                        falls == 1 and a != 2 and b != 2
                    ):
                        continue
                    if falls >= 2 and a != 2 and b != 2:
                        continue
                    for free in range(2):
                        if free and not extras:
                            continue
                        for score in range(
                            min(
                                limit if not need else need,
                                (legal + extras) * max_run + 1,
                            )
                        ):
                            current = mass[layer, extras, falls, pair, free, score]
                            if not current:
                                continue
                            mass[layer, extras, falls, pair, free, score] = 0.0
                            for j in range(len(events)):
                                value = current * transition[a, free, j]
                                if not value:
                                    continue
                                illegal = events[j, 3]
                                if illegal and extras == MAX_ILLEGAL:
                                    overflow += value
                                    continue
                                end = events[j, 5]
                                r = score + events[j, 1]
                                w = falls + int(end != 0)
                                if a < 2:
                                    rewards[a, 0] += value * events[j, 2]
                                if end:
                                    out = a if end == 1 else b
                                    if out < 2:
                                        rewards[out, 1] += value
                                if (
                                    (legal == 5 and not illegal)
                                    or (need and r >= need)
                                    or w >= left
                                ):
                                    joint[r, w] += value
                                    continue
                                u = 2 if end == 1 else a
                                v = 2 if end == 2 else b
                                nxt = 3 * v + u if events[j, 4] else 3 * u + v
                                fh = int(illegal == 2 or (illegal == 1 and free == 1))
                                mass[
                                    layer if illegal else 1 - layer,
                                    extras + int(illegal != 0),
                                    w,
                                    nxt,
                                    fh,
                                    r,
                                ] += value
    return joint, rewards, overflow
