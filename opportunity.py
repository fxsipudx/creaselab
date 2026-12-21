"""Pre-play workload and team-relative starter shares, independent of outcomes."""

from collections import Counter, defaultdict
from datetime import date

import numpy as np
from scipy.optimize import minimize
from scipy.special import log_softmax
from scipy.stats import rankdata

from cricket import balls, fixture, team
from eras import events
from over_data import phase
from resource_value import transitions


LENGTHS = np.array([36, 54, 30])


def usage(match):
    ids = match["info"]["registry"]["people"]
    counts = defaultdict(lambda: np.zeros((2, 3)))
    lengths = np.zeros((2, 3))
    for inn, over, ball in balls(match):
        if {"wides", "noballs"}.intersection(ball.get("extras", {})):
            continue
        stage = phase(over)
        lengths[inn, stage] += 1
        counts[ids[ball["batter"]]][0, stage] += 1
        counts[ids[ball["bowler"]]][1, stage] += 1
    return counts, lengths


class History:
    def __init__(self):
        self.entries = {}
        self.exposure = Counter()
        self.through = ""

    def prior(self, pid, ipl, day):
        entry = self.entries.get((pid, ipl))
        if entry is None:
            return 0.0, np.zeros((2, 3))
        stamp, appearances, work = entry
        weight = 0.5 ** ((day - stamp) / 365)
        return weight * appearances, weight * work

    def update(self, league, match):
        info = match["info"]
        end = info["dates"][-1]
        if end < self.through:
            raise ValueError("Out-of-order history")
        if info["overs"] != 20 or info.get("balls_per_over", 6) != 6:
            return
        counts, lengths = usage(match)
        if not lengths.sum():
            return
        self.through = end
        day = date.fromisoformat(end).toordinal()
        ipl = league == "ipl"
        ids = info["registry"]["people"]
        players = {ids[p] for squad in info["players"].values() for p in squad}
        for pid in players.union(counts):
            n, work = self.prior(pid, ipl, day)
            self.entries[pid, ipl] = day, n + 1, work + counts[pid]
            if ipl:
                for role in (0, 1):
                    self.exposure[pid, role] += counts[pid][role].sum()

    def workload(self, xi, role, day):
        if self.through >= day:
            raise ValueError("History crosses forecast date")
        stamp = date.fromisoformat(day).toordinal()
        result = []
        for pid in xi:
            n, work = self.prior(pid, True, stamp)
            if self.exposure[pid, role] < 60:
                extra, other = self.prior(pid, False, stamp)
                n += extra
                work = work + other
            result.append((work[role] + LENGTHS / 11) / (n + 1))
        return np.stack(result)


def design(work):
    shares = work / work.sum(axis=0)
    phase_rank = (rankdata(work, axis=0) - 1) / 10
    total_rank = (rankdata(work.sum(axis=1)) - 1) / 10
    crowd = (work > LENGTHS / 11).mean(axis=0)
    x = np.stack(
        [
            phase_rank,
            np.broadcast_to(total_rank[:, None], work.shape),
            phase_rank * crowd,
        ],
        axis=-1,
    )
    return shares.T, x.transpose(1, 0, 2)


def batting_first(f):
    return (
        f["toss"]
        if f["decision"] == "bat"
        else next(t for t in f["teams"] if t != f["toss"])
    )


def inputs(f, history):
    first = batting_first(f)
    if len(set().union(*f["xi"].values())) != 22:
        raise ValueError("Expected 22 distinct starters")
    for t in f["teams"]:
        for role in (0, 1):
            inn = int(t != first) ^ role
            xi = f["xi"][t]
            work = history.workload(xi, role, f["date"])
            yield inn, role, xi, *design(work)


def panel(*, include_unreached=False, forecast_only=()):
    """Keep zero-weight future phases when a joint forecast needs all three."""
    history = History()
    for kind, (_, mid, league, m) in events():
        if kind == "update":
            history.update(league, m)
            continue
        info = m["info"]
        f = fixture(m)
        planned = list(inputs(f, history))
        if not any(
            info["outcome"].get(k) for k in ("winner", "eliminator", "bowl_out")
        ):
            # Include requested void fixtures for inference, never for fitting.
            if mid in forecast_only:
                for inn, role, xi, prior, x in planned:
                    for stage in range(3):
                        yield dict(
                            id=mid,
                            date=f["date"],
                            through=history.through,
                            inn=inn,
                            role=role,
                            stage=stage,
                            xi=xi,
                            n=0,
                            full=False,
                            actual=np.zeros(11),
                            prior=prior[stage],
                            x=x[stage],
                            weight=0.0,
                        )
            continue
        if team(m["innings"][0]["team"]) != batting_first(f):
            raise ValueError(f"Toss and innings disagree for {mid}")
        counts, lengths = usage(m)
        full = bool(transitions(m)) and np.array_equal(lengths[0], LENGTHS)
        rows = []
        for inn, role, xi, prior, x in planned:
            for stage, n in enumerate(lengths[inn]):
                if not n and not include_unreached:
                    continue
                actual = np.array([counts[p][role, stage] for p in xi])
                rows.append(
                    dict(
                        id=mid,
                        date=f["date"],
                        through=history.through,
                        inn=inn,
                        role=role,
                        stage=stage,
                        xi=xi,
                        n=int(n),
                        full=full and inn == 0,
                        actual=actual,
                        prior=prior[stage],
                        x=x[stage],
                    )
                )
        scored = sum(r["actual"].sum() > 0 for r in rows)
        for row in rows:
            yield dict(row, weight=1 / scored if row["actual"].sum() else 0.0)


def fit(rows):
    train = [r for r in rows if r["weight"]]
    x = np.stack([r["x"] for r in train])
    offset = np.log(np.stack([r["prior"] for r in train]))
    weight = np.array([r["weight"] for r in train])[:, None]
    truth = np.stack([r["actual"] / r["actual"].sum() for r in train])

    def objective(beta):
        logp = log_softmax(offset + x @ beta, axis=1)
        grad = np.einsum("ij,ijk->k", weight * (np.exp(logp) - truth), x)
        return 0.5 * beta @ beta - (weight * truth * logp).sum(), beta + grad

    result = minimize(objective, np.zeros(3), jac=True, method="L-BFGS-B")
    if not result.success:
        raise ValueError(result.message)
    return result.x
