"""Match-state versus participant-specific response; observed starter replay."""

import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from captain_context import bootstrap
from cricket import load
from over_data import charge, phase
from over_scenarios import History, fit_predict, panel
from scenario_study import losses
from scoreboard import LEAGUES


CONTRASTS = {
    "deployment": (1, 0),
    "specialization": (2, 1),
    "peers": (3, 2),
    "shared_state": (4, 0),
    "player_response": (5, 4),
}


def cell(state):
    rate = 0 if state.target is None else (state.target - state.score) / (20 - state.n)
    bucket = 0 if state.target is None else 1 + int(rate >= 8) + int(rate >= 12)
    return 8 * int(state.n >= 15) + 4 * int(state.w >= 4) + bucket, rate


def pooled(stats):
    n, r, w = stats.sum(axis=0)
    return np.array([r, w]) / (n + 100)


def role_rows(a, b, p):
    return np.array([np.r_[a + b, abs(a - b), p], np.r_[a, b, p], np.r_[b, a, p]])


class ResponseHistory(History):
    def __init__(self):
        super().__init__()
        self.cells = np.zeros((16, 3))
        self.players = defaultdict(lambda: np.zeros((16, 3)))
        self.events = defaultdict(list)
        self.peers = np.zeros((3, 3, 3))

    def peer_stats(self, p):
        stats = self.residuals["bowl", p]
        counts = stats[:, 0]
        if counts.sum() < 60:
            return None
        deviation = stats.copy()
        deviation[:, 1:] -= counts[:, None] * pooled(stats)
        return int(counts.argmax()), deviation

    def update(self, m):
        ids = m["info"]["registry"]["people"]
        bowlers = {
            ids[b["bowler"]]
            for inn in m["innings"][:2]
            for o in inn["overs"]
            for b in o["deliveries"]
        }
        # A bowler can change dominant role. Remove the old contribution first.
        for p in sorted(bowlers):
            prior = self.peer_stats(p)
            if prior:
                self.peers[prior[0]] -= prior[1]
        super().update(m)
        for p in sorted(bowlers):
            updated = self.peer_stats(p)
            if updated:
                self.peers[updated[0]] += updated[1]
        for key, a, p, event in self.events.pop(id(m), []):
            self.cells[key] += event
            self.players["bat", a][key] += event
            self.players["bowl", p][key] += event

    def record(self, m, state, p, balls):
        key, _ = cell(state)
        for b in balls:
            self.events[id(m)].append((key, b["batter"], b["bowler"], (1, *charge(b))))
        boundary = any(
            b["runs"]["batter"] in (4, 6) and not b["runs"].get("non_boundary")
            for b in balls
        )
        return (
            key if state.n == 15 and state.w < 4 and state.target is not None else None,
            boundary,
        )

    def features(self, state, p):
        key, rate = cell(state)
        band = phase(state.n)
        bases = (self.cells[:, 1:] + [135, 5]) / (self.cells[:, :1] + 100)

        def individual(role, name):
            stats = self.residuals[role, name]
            avg = pooled(stats)
            specific = (stats[band, 1:] - stats[band, 0] * avg) / (stats[band, 0] + 100)
            obs = self.players[role, name]
            residual = obs[:, 1:] - obs[:, :1] * bases
            sl = slice(8 * (key // 8), 8 * (key // 8 + 1))
            center = residual[sl].sum(axis=0) / (obs[sl, 0].sum() + 100)
            response = (residual[key] - obs[key, 0] * center) / (obs[key, 0] + 100)
            return avg, specific, response

        a, b = state.pair
        blocks = [
            role_rows(*triple)
            for triple in zip(
                individual("bat", a),
                individual("bat", b),
                individual("bowl", p),
                strict=True,
            )
        ]
        own = self.peer_stats(p)
        peer = np.zeros(2)
        if own:
            other = self.peers[own[0], band] - own[1][band]
            peer = other[1:] / (other[0] + 500)
        shared = np.r_[
            np.eye(16)[key],
            state.last_runs,
            state.last_falls,
            state.w * rate,
            state.w * (band == 2),
        ]
        return (*blocks, peer, shared)


def designs(rows):
    a = np.array([r[3] for r in rows])[:, :, :-4]
    b = a.copy()
    b[:, :, -7:-1] = np.array([r[6] for r in rows])
    c = np.concatenate([b, np.array([r[7] for r in rows])], axis=2)

    def shared(x, i):
        return np.concatenate(
            [x, np.repeat(np.array([r[i] for r in rows])[:, None, :], 3, axis=1)],
            axis=2,
        )

    s = shared(a, 10)
    return (
        a,
        b,
        c,
        shared(c, 9),
        s,
        np.concatenate([s, np.array([r[8] for r in rows])], axis=2),
    )


def score(league):
    history = ResponseHistory()
    rows = list(
        panel(load(league + "_json.zip"), history, strike=True, extension=history)
    )
    xs = designs(rows)
    y = np.asarray([r[4] for r in rows])
    start = np.array([int(r[1][:4]) for r in rows])
    end = np.array([int(r[2][:4]) for r in rows])
    support = np.array([r[5] for r in rows])
    games = defaultdict(list)
    samples = defaultdict(list)
    for year in range(2018, 2027):
        train = end < year
        test = np.flatnonzero((start == year) & support)
        if not len(test) or not train.any():
            continue
        values = np.stack(
            [
                losses(y[test], fit_predict(x[train], y[train], x[test], x.shape[-1]))
                for x in xs
            ],
            axis=1,
        )
        for idx, v in zip(test, values, strict=True):
            r = rows[idx]
            games[league, year, r[0]].append(v)
            if r[11] is not None:
                samples[r[11]].append([*y[idx, 0], r[12]])
    return games, samples


def summarize(games, samples, ref):
    means = np.array([np.mean(v, axis=0) for v in games.values()])
    n = sum(map(len, games.values()))
    if len(games) != ref["matches"] or n != ref["overs"]:
        raise ValueError("Panel mismatch")
    base = means[:, 0].mean(axis=0)
    np.testing.assert_allclose(
        base, np.add(ref["baseline"], ref["strike"]["change"]), rtol=0, atol=1e-10
    )
    delta = np.stack([means[:, i] - means[:, j] for i, j in CONTRASTS.values()], axis=1)
    draws = bootstrap(games) @ delta.reshape(len(games), -1) / len(games)
    lo, hi = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, len(CONTRASTS), 4)
    report = dict(
        overs=n,
        matches=len(games),
        baseline=base.tolist(),
        over16={
            str(k): [len(v), *np.mean(v, axis=0).tolist()] for k, v in samples.items()
        },
    )
    for j, name in enumerate(CONTRASTS):
        report[name] = dict(
            change=delta[:, j].mean(axis=0).tolist(),
            low=lo[j].tolist(),
            high=hi[j].tolist(),
            team_pass=bool((hi[j, :2] < 0).all()),
            batter_pass=bool((hi[j, 2:] < 0).all()),
        )
    return report


if __name__ == "__main__":
    prior = json.loads(Path("phase-strike-metrics.json").read_bytes())
    report = {}
    combined = {}
    samples = defaultdict(list)
    with threadpool_limits(1):
        for league in LEAGUES:
            games, obs = score(league)
            combined.update(games)
            for k, v in obs.items():
                samples[k].extend(v)
            report[league] = summarize(games, obs, prior[league])
            print(league, report[league]["player_response"], flush=True)
        report["pooled"] = summarize(combined, samples, prior["pooled"])
    Path("state-response-metrics.json").write_text(
        json.dumps(report, allow_nan=False, indent=2) + "\n"
    )
    print(report["pooled"])
