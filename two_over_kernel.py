"""Paired two-over paths. Local runs and falls restart at the handoff."""

import numpy as np
from numba import njit

from over_dependence import VALUE
from over_kernel import MAX_ILLEGAL, update_law


def event_table(events, weights):
    allowed = np.zeros((2, 7))
    offsets = np.searchsorted(events[:, 0], np.arange(8))
    for j, e in enumerate(events):
        allowed[0, e[0]] += weights[j]
        allowed[1, e[0]] += weights[j] * e[6]
    return events, weights, allowed, offsets


@njit
def sample_event(u, law, free, table):
    events, weights, allowed, offsets = table
    for k in range(7):
        mass = law[k] * allowed[free, k]
        if u < mass or k == 6:
            for j in range(offsets[k], offsets[k + 1]):
                if not free or events[j, 6]:
                    u -= law[k] * weights[j]
                    if u <= 0:
                        return j
                    last = j
            return last
        u -= mass
    return -1


@njit(inline="always")
def hazard_event(u, law, table, eta):
    """Non-free delivery. Preserve event ordering and within-group ratios."""
    events, weights, _, offsets = table
    # Class 5 is entirely dismissals; class 6 mixes illegal outcomes.
    q = law[5]
    for j in range(offsets[6], offsets[7]):
        if events[j, 5]:
            q += law[6] * weights[j]
    if not 0 < q < 1:
        return sample_event(u, law, 0, table)
    target = 1.0 / (1.0 + np.exp(-eta))
    out, safe = target / q, (1.0 - target) / (1.0 - q)
    for j in range(len(events)):
        u -= law[events[j, 0]] * weights[j] * (out if events[j, 5] else safe)
        if u < 0:
            return j
    return len(events) - 1


@njit(inline="always")
def tilt(law, allowed, strength):
    # update_law returns weights per class before allowed event splits.
    mean = 0.0
    for k in range(7):
        mean += VALUE[k] * law[k] * allowed[k]
    for k in range(7):
        law[k] *= 1 + strength * (VALUE[k] - mean)


@njit
def play(
    u,
    base,
    slopes,
    table,
    balls,
    need,
    stop,
    left,
    a,
    b,
    fa,
    fb,
    strength=0.0,
    trace=None,
    offset=0,
    recent_table=None,
    since=12,
    audit=None,
    prior=0,
    slot0=0,
    slot1=1,
    hazard_offsets=(0.0, 0.0),
):
    """Actors 2+ are neutral, with individual faced counts at each end."""
    law = np.empty(7)
    r = w = legal = free = 0
    vacancy = False
    for i in range(6 + MAX_ILLEGAL):
        active = table
        if recent_table is not None and (w or since + legal < 12):
            active = recent_table
        update_law(
            law, base[min(a, 2)], slopes, legal, r, w, need, balls, free, active[2]
        )
        if strength:
            tilt(law, active[2][free], strength)
        if base.shape[1] == 8 and not free:
            c = slopes[7]
            remaining = max(0, need - r)
            eta = (
                base[min(a, 2), 7]
                + hazard_offsets[1 if w or since + legal < 12 else 0]
                + c[0] * legal
                + c[1] * r
                + c[2] * w
                + c[3] * remaining
                + c[4] * 6 * remaining / (balls - legal)
            )
            j = hazard_event(u[i], law, active, eta)
        else:
            j = sample_event(u[i], law, free, active)
        e = table[0][j]
        illegal = e[3]
        if illegal and i - legal == MAX_ILLEGAL:
            return -1, w, a, b, fa, fb, False
        if audit is not None:
            if prior + w == 1:
                # Over two reindexes both ends, even an existing replacement.
                entrant = a == 2 or (slot0 if a == 0 else slot1) == 2
                pressure = 0 if not need else 1 + int(need - r >= 2 * (balls - legal))
                cell = ((offset + legal) * 2 + int(entrant)) * 3 + pressure
                audit[2 * offset + i] = 2 * cell + int(e[5] != 0)
            elif prior + w == 0 and e[5]:
                audit[24] = 12 - offset - legal - int(not illegal)
        legal += int(not illegal)
        fa += int(illegal != 1)
        r += e[1]
        vacancy = e[5] != 0
        if vacancy:
            if trace is not None and trace[0] == -1:
                trace[0] = offset + legal - int(not illegal)
            w += 1
            if e[5] == 1:
                a, fa = 2, 0
            else:
                b, fb = 2, 0
        if e[4]:
            a, b, fa, fb = b, a, fb, fa
        free = int(illegal == 2 or (illegal == 1 and free == 1))
        if legal == 6 or (stop and r >= stop) or w >= left:
            return r, w, b, a, fb, fa, vacancy
    return -1, w, a, b, fa, fb, False


@njit
def context_index(a, b, fa, fb, vacancy, r, w, score, lost, n):
    mask = int(a == 0 or b == 0) + 2 * int(a == 1 or b == 1)
    fresh = vacancy or fa == 0 or fb == 0
    rebuild = lost + w >= 3 or score + r < 7 * n
    return mask * 16 + int(fresh) + 2 * int(w > 0) + 4 * int(rebuild) + 8 * int(r <= 6)


@njit
def choose(p, u):
    for i in range(len(p) - 1):
        u -= p[i]
        if u < 0:
            return i
    return len(p) - 1


@njit(nogil=True)
def simulate(
    random,
    table,
    slopes,
    first,
    second,
    bat,
    bowl,
    faced_slope,
    selector,
    fixed,
    state,
    environments=None,
    wickets=None,
    recent_table=None,
    since=12,
    audit=None,
    hazard_offsets=(0.0, 0.0),
):
    """B/C share opening proxies. D/E share surviving ends and exposures."""
    if not len(random) or len(random) % 2 or random.shape[1] != 27:
        raise ValueError("Need two equal nonempty halves of 27 draws per path")
    if environments is not None and (
        environments.shape[0] != len(random) or environments.shape[1] < 2
    ):
        raise ValueError("Need matching first and second environment draws")
    n, score, lost, need, opening, f0, f1 = state
    limit = 2 * (6 + MAX_ILLEGAL) * table[0][:, 1].max() + 1
    arms = 4 if environments is None else environments.shape[1] - 1
    if audit is not None:
        if arms != 1 or wickets is None or audit.shape != (len(random), 26):
            raise ValueError("Audit requires paired wicket traces and 26 columns")
        audit[:] = -1
    if wickets is not None and (arms != 1 or wickets.shape != (len(random), 3)):
        raise ValueError(
            "Wicket traces require a single connected arm and three columns"
        )
    hist = np.zeros((2, arms, limit, 11))
    marginal = np.zeros((2, limit, 11))
    choices = np.zeros((2, 2, len(fixed)))
    base = np.empty((3, first.shape[1]))
    for i in range(len(random)):
        u = random[i]
        record = None if audit is None else audit[i]
        trace = None
        if wickets is not None:
            trace = wickets[i]
            trace[:] = -1
        half = i // (len(random) // 2)
        a = opening if opening >= 0 else int(u[0] < 0.5)
        fa, fb = (f0, f1) if a == 0 else (f1, f0)
        r, w, a, b, fa, fb, vacant = play(
            u[1:13],
            first,
            slopes,
            table,
            6 * (20 - n),
            need,
            need,
            10 - lost,
            a,
            1 - a,
            fa,
            fb,
            0.0 if environments is None else environments[i, 0],
            trace,
            0,
            recent_table,
            since,
            record,
            hazard_offsets=hazard_offsets,
        )
        if r < 0:
            continue
        marginal[half, r, w] += 1
        if (need and r >= need) or w + lost == 10:
            if wickets is not None:
                wickets[i, 1], wickets[i, 2] = w, w
            for arm in range(arms):
                hist[half, arm, r, w] += 1
            continue
        idx = context_index(a, b, fa, fb, vacant, r, w, score, lost, n + 1)
        for p in range(len(fixed)):
            choices[half, 0, p] += fixed[p]
            choices[half, 1, p] += selector[idx, p]
        common = choose(fixed, u[13])
        reaction = choose(selector[idx], u[13])
        if audit is not None:
            audit[i, 25] = reaction
        proxy = opening if opening >= 0 else int(u[14] < 0.5)
        remaining = max(0, need - r)
        for arm in range(arms):
            model = arm if environments is None else 3
            connected = model >= 2
            # Reindex the two surviving profiles as slots 0 and 1.
            x, y = (a, b) if connected else (0, 1)
            fx, fy = (fa, fb) if connected else (f0, f1)
            p = reaction if model == 3 else common
            for k in range(first.shape[1]):
                intercept = second[w, r, k] if model else second[0, -1, k]
                base[2, k] = intercept + bowl[p, k]
                base[0, k] = base[2, k] + bat[x, k] + faced_slope[k] * np.log1p(fx)
                base[1, k] = base[2, k] + bat[y, k] + faced_slope[k] * np.log1p(fy)
            on = 0 if connected else proxy
            dr, dw, _, _, _, _, _ = play(
                u[15:],
                base,
                slopes,
                table,
                6 * (19 - n),
                remaining if model else need,
                remaining,
                10 - lost - w,
                on,
                1 - on,
                0,
                0,
                0.0 if environments is None else environments[i, arm + 1],
                trace,
                6,
                recent_table,
                # Any over-one wicket stays recent for all of over two.
                0 if w else since + 6,
                record,
                w,
                x,
                y,
                hazard_offsets,
            )
            if dr >= 0:
                if wickets is not None:
                    wickets[i, 1], wickets[i, 2] = w, w + dw
                hist[half, arm, r + dr, w + dw] += 1
    return hist, marginal, choices
