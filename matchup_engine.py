import hashlib

import numpy as np

import chase
import eras
import simulate


def matchup_probs(pool, f, draws, rates, mx):
    a, b = f["teams"]
    valid_draws = (isinstance(draws, (int, np.integer))
                   and not isinstance(draws, bool) and draws >= 1)
    if (a == b or f["decision"] not in ("bat", "field") or f["toss"] not in (a, b)
            or any(len(f["xi"][t]) != 11 for t in (a, b))
            or len(set(f["xi"][a] + f["xi"][b])) != 22 or not valid_draws):
        raise ValueError("Invalid post-toss fixture or draw count")
    if rates is None or not callable(getattr(mx, "factor", None)):
        raise ValueError("Chase rates and matchup factors are required")

    first, second = (a, b) if (f["toss"] == a) == (f["decision"] == "bat") else (b, a)
    seed = int(hashlib.sha256((f["date"] + first + second).encode()).hexdigest()[:8], 16)
    impact = eras.regime(f["date"]) >= 2023
    base, squads = pool.distributions(f, True, True)
    ids = {t: sorted(f["xi"][t]) for t in (a, b)}

    def build_cdf(mode):
        cdf = np.empty((2, 20, 11, 9))
        for inn, (bat, bowl) in enumerate(((first, second), (second, first))):
            bat_ratios, bat_work = squads[bat]
            bowl_ratios, bowl_work = squads[bowl]
            batting = bat_ratios[:, 0].copy()
            bowling = bowl_ratios[:, 1].copy()
            usage = bat_work[:, 0] @ [3, 2, 1]
            order = np.argsort(-usage, kind="stable")
            plan = simulate.bowling_plan(bowl_work[:, 1])
            neutral_bat = neutral_bowl = None
            if impact and inn == 1:
                order = np.insert(order[:-1], 5, order[-1])
                neutral_bat = order[5]
                batting[neutral_bat] = 1
                neutral_bowl = min(set(plan), key=lambda i: (bowl_work[i, 1].sum(), i))
                bowling[neutral_bowl] = 1
            for over, bowler in enumerate(plan):
                phase = 0 if over < 6 else 1 if over < 15 else 2
                weights = base[inn, phase] * batting[order, phase] * bowling[bowler, phase]
                if mode is not None:
                    for pos, bat_index in enumerate(order):
                        if bat_index == neutral_bat or bowler == neutral_bowl:
                            continue
                        factor = mx.factor(f["date"], ids[bat][bat_index],
                                           ids[bowl][bowler], phase, mode)
                        weights[pos] = weights[pos] * factor
                cdf[inn, over] = eras.normalize(weights).cumsum(axis=1)
        return cdf

    probs = {"coin": .5}
    for name, mode in (("transfer", None), ("style", "style"), ("pair", "pair")):
        cdf = build_cdf(mode)
        scores, _ = simulate.play(cdf, draws, seed)
        pressure = chase.chase_tables(cdf, rates)
        adjusted, _ = simulate.play(cdf, draws, seed ^ 0xA1C3, pressure, scores[:, 0])
        margin = adjusted[:, 0] - adjusted[:, 1]
        p = (np.sum(margin > 0) + .5 * np.sum(margin == 0) + .5) / (draws + 1)
        probs[name] = float(p if first == a else 1 - p)
    return probs
