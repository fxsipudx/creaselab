"""Conditional next-over outcomes for two known batters and a proposed starter."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from cricket import load
from over_data import charge
from replay_clock import chronological
from tactical_rotation import plans
from tactical_rules import profile
from tactical_stats import lost
from verify_tactics import identified


def zero():
    return np.zeros(3)


class History:
    def __init__(self):
        self.bat = defaultdict(zero)
        self.bowl = defaultdict(zero)
        self.pairs = defaultdict(zero)
        self.total = zero()
        self.through = ""

    def update(self, m):
        ids = m["info"]["registry"]["people"]
        self.through = max(self.through, m["info"]["dates"][-1])
        for inn in m["innings"][:2]:
            if inn.get("super_over"):
                continue
            for over in inn["overs"]:
                for b in over["deliveries"]:
                    a, p = ids[b["batter"]], ids[b["bowler"]]
                    event = (1, *charge(b))
                    self.total += event
                    self.bat[a] += event
                    self.bowl[p] += event
                    self.pairs[a, p] += event

    def rates(self, stats, k=100):
        base = self.total[1:] / max(1, self.total[0])
        return (stats[1:] - base * stats[0]) / (stats[0] + k)


class Prefix:
    def __init__(self, target):
        self.target = target
        self.faced = Counter()
        self.used = Counter()
        self.last = set()
        self.pair = []
        self.n = self.score = self.w = 0

    def observe(self, balls):
        legal = 0
        group = set()
        for b in balls:
            if legal >= 6:
                raise ValueError("Extra delivery")
            group.add(b["bowler"])
            extras = b.get("extras", {})
            legal += int(not {"wides", "noballs"}.intersection(extras))
            self.faced[b["batter"]] += int("wides" not in extras)
            self.score += b["runs"]["total"]
            self.w += lost(b)
        if legal != 6 or group & self.last or any(self.used[p] >= 4 for p in group):
            raise ValueError("Invalid completed over")
        self.last = group
        self.used.update(group)
        self.n += 1
        final = balls[-1]
        gone = {w["player_out"] for w in final.get("wickets", [])}
        self.pair = sorted({final["batter"], final["non_striker"]} - gone)

    def design(self, h, p):
        a, b = self.pair
        need = 0 if self.target is None else self.target - self.score
        common = [
            self.n,
            self.n >= 15,
            self.w,
            self.w**2,
            self.score / (6 * self.n),
            self.target is not None,
            need,
            need / (20 - self.n),
            min(need, 12),
            *(self.n == j for j in range(6, 20)),
        ]

        # Symmetric team row; swap focal and partner order for batter rows.
        def row(u, v, team=False):
            fu, fv = self.faced[u], self.faced[v]
            ba, bb = h.rates(h.bat[u]), h.rates(h.bat[v])
            ua, ub = h.rates(h.pairs[u, p], 60), h.rates(h.pairs[v, p], 60)
            if team:
                fu, fv = sorted((fu, fv))
                ba, bb = ba + bb, abs(ba - bb)
                ua, ub = ua + ub, abs(ua - ub)
            return common + [fu, fv, *ba, *bb, *h.rates(h.bowl[p]), *ua, *ub]

        return [row(a, b, True), row(a, b), row(b, a)]

    def support(self, h, p):
        return dict(
            bowler=int(h.bowl[p][0]),
            batters={a: int(h.bat[a][0]) for a in self.pair},
            direct={a: int(h.pairs[a, p][0]) for a in self.pair},
        )


def supported(s):
    return min(s["bowler"], *s["batters"].values()) >= 60


def outcomes(pair, balls):
    dismissed = {
        w["player_out"]
        for b in balls
        for w in b.get("wickets", [])
        if w["kind"] not in ("retired hurt", "retired not out")
    }
    return [
        [sum(b["runs"]["total"] for b in balls), bool(dismissed)],
        *[
            [
                sum(b["runs"]["batter"] for b in balls if b["batter"] == a),
                a in dismissed,
            ]
            for a in pair
        ],
    ]


def panel(matches, h):
    for mid, m in chronological(matches, h.update):
        info = m["info"]
        if (
            info["overs"] != 20
            or info["balls_per_over"] != 6
            or info["outcome"].get("method")
            or len(m["innings"]) < 2
            or m["innings"][1].get("target", {}).get("overs") != 20
        ):
            continue
        ids = info["registry"]["people"]
        for inn in m["innings"][:2]:
            if inn.get("super_over") or inn.get("penalty_runs"):
                continue
            state = Prefix(inn.get("target", {}).get("runs"))
            for o in inn["overs"]:
                if o["over"] != state.n or state.n >= 20 or not o["deliveries"]:
                    break
                balls = [identified(b, ids) for b in o["deliveries"]]
                if state.n >= 6 and len(state.pair) == 2:
                    p = balls[0]["bowler"]
                    yield (
                        mid,
                        info["dates"][0],
                        info["dates"][-1],
                        state.design(h, p),
                        outcomes(state.pair, balls),
                        supported(state.support(h, p)),
                    )
                try:
                    state.observe(balls)
                except ValueError:
                    break


def fit_predict(x, y, test, width, weights=None):
    """Team and batter regressions are separate; a batter can face zero balls."""
    predictions = []
    for sl in (slice(0, 1), slice(1, 3)):

        def matrix(z):
            return z[:, sl, :width].reshape(-1, width)

        w = None if weights is None else np.repeat(weights, sl.stop - sl.start)
        scaler = StandardScaler().fit(matrix(x), sample_weight=w)
        train = scaler.transform(matrix(x))
        query = scaler.transform(matrix(test))
        runs, fall = y[:, sl, :].reshape(-1, 2).T
        r = Ridge(alpha=100).fit(train, runs, sample_weight=w).predict(query).clip(0)
        p = (
            LogisticRegression(C=0.01, max_iter=500)
            .fit(train, fall, sample_weight=w)
            .predict_proba(query)[:, 1]
        )
        predictions.append(np.column_stack((r, p)).reshape(len(test), -1, 2))
    return np.concatenate(predictions, axis=1)


def compare(data, matches, draws=300):
    league, day = data["league"], data["date"]
    rules = profile(league, day)
    target = data["target"]
    if (
        data["limit"] != 120
        or data["adjusted"] is not False
        or (target is not None and (type(target) != int or target <= 0))
    ):
        raise ValueError("Need an uninterrupted regulation innings")
    state = Prefix(target)
    for balls in data["prefix"]:
        state.observe(balls)
    if (
        not 6 <= state.n < 20
        or state.w >= 10
        or (target is not None and state.score >= target)
    ):
        raise ValueError("No active over 7-20")
    rules.windows(state.n, data["surge"], data["penalty_outside"])
    eligible = data["eligible"]
    if (
        not isinstance(eligible, list)
        or not 1 <= len(eligible) <= 11
        or any(not isinstance(p, str) or not p for p in eligible)
        or len(set(eligible)) != len(eligible)
        or set(eligible)
        & (set(data.get("cannot_bowl", [])) | set(state.faced) | set(state.pair))
    ):
        raise ValueError("Check operator-confirmed eligible bowlers")
    legal = plans(
        {p: state.used[p] for p in eligible}, state.last, set(), state.n, set()
    )
    if not legal:
        raise ValueError("No quota-feasible rotation")
    report = dict(
        league=league,
        date=day,
        score=state.score,
        wickets=state.w,
        over=state.n + 1,
        batters=state.pair,
        faced={a: state.faced[a] for a in state.pair},
        target=target,
        blocked_last=sorted(state.last),
        scenarios={},
        fit_interval="95% match-refit interval for fitted mean; not a range for the actual next over.",
        direct_history_used=False,
        role_prior_attempts=100,
        minimum_attempts=60,
        action_ranking=None,
        interpretation="Conditional research estimates, not causal rankings. Fields and Surge states pooled.",
    )
    if len(state.pair) != 2:
        return dict(report, abstain="Pair not known after last delivery")
    history = History()
    prior = [(mid, m) for mid, m in matches if m["info"]["dates"][-1] < day]
    if any(m["info"]["event"]["name"] != rules.event for _, m in prior):
        raise ValueError("Mixed events")
    for _, m in prior:
        history.update(m)
    report["history_through"] = history.through
    options = []
    for p in sorted(legal):
        support = state.support(history, p)
        report["scenarios"][p] = dict(
            support=support, quota_after=3 - state.used[p], estimates=None
        )
        if supported(support):
            options.append(p)
        else:
            report["scenarios"][p][
                "abstain"
            ] = "Under 60 prior attempts for a participant"
    if not options:
        return report
    rows = list(
        panel(
            [(mid, m) for mid, m in prior if m["info"]["dates"][-1][:4] < day[:4]],
            History(),
        )
    )
    if not rows:
        return dict(report, abstain="No previous annual training panel")
    report["fit_through"] = max(r[2] for r in rows)
    x = np.asarray([r[3] for r in rows])
    y = np.asarray([r[4] for r in rows])
    query = np.asarray([state.design(history, p) for p in options])
    games, index = np.unique([r[0] for r in rows], return_inverse=True)
    rng = np.random.default_rng(42)
    # Individual role histories only. Sparse direct encounters are diagnostic.
    width = x.shape[-1] - 4
    pred = fit_predict(x, y, query, width)
    boot = [
        fit_predict(
            x,
            y,
            query,
            width,
            rng.multinomial(len(games), np.full(len(games), 1 / len(games)))[index],
        )
        for _ in range(draws)
    ]
    ci = np.quantile(boot, [0.025, 0.975], axis=0)
    for j, p in enumerate(options):
        report["scenarios"][p]["estimates"] = {
            name: {
                metric: dict(mean=float(pred[j, k, t]), fit95=ci[:, j, k, t].tolist())
                for t, metric in enumerate(("runs", "dismissal"))
            }
            for k, name in enumerate(["team", *state.pair])
        }
    return report


def final_example(matches):
    m = dict(matches)["1136620"]
    ids = m["info"]["registry"]["people"]
    prefix = [
        [identified(b, ids) for b in o["deliveries"]]
        for o in m["innings"][0]["overs"][:9]
    ]
    return dict(
        league="ipl",
        date="2018-05-27",
        target=None,
        limit=120,
        adjusted=False,
        prefix=prefix,
        eligible=sorted({b["bowler"] for o in prefix for b in o}),
        surge="none",
        penalty_outside=5,
    ), {v: k for k, v in ids.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path)
    mode.add_argument("--final", action="store_true")
    args = parser.parse_args()
    if args.final:
        matches = load("ipl_json.zip")
        data, names = final_example(matches)
    else:
        data = json.loads(args.input.read_bytes())
        profile(data["league"], data["date"])
        matches = load(data["league"] + "_json.zip")
        names = {}
    with threadpool_limits(1):
        result = compare(data, matches)
    if names:
        result["names"] = {p: names[p] for p in data["eligible"] + result["batters"]}
    print(json.dumps(result, allow_nan=False, indent=2))
