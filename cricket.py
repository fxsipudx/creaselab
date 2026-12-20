import json
import zipfile
from collections import defaultdict
from datetime import date
from itertools import groupby

import numpy as np


ALIASES = {
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}


def team(name):
    return ALIASES.get(name, name)


def balls(match, include_super=False):
    for innings, inn in enumerate(match["innings"]):
        if include_super or not inn.get("super_over"):
            for over in inn.get("overs", []):
                for ball in over["deliveries"]:
                    yield innings, over["over"], ball


def fixture(match):
    info = match["info"]
    people = info["registry"]["people"]
    # The final scorecard includes incoming substitutes and reveals batting order.
    incoming = {r["in"] for _, _, b in balls(match, include_super=True)
                for r in b.get("replacements", {}).get("match", [])}
    xi = {team(t): sorted(people[p] for p in set(players) - incoming)
          for t, players in info["players"].items()}
    if len(xi) != 2 or any(len(set(p)) != 11 for p in xi.values()):
        raise ValueError(f"Ambiguous starting XI: {info['dates']}")
    return dict(date=info["dates"][0], teams=sorted(xi), xi=xi,
                toss=team(info["toss"]["winner"]), decision=info["toss"]["decision"],
                venue=info["venue"])


def load(path):
    with zipfile.ZipFile(path) as archive:
        matches = [(n[:-5], json.loads(archive.read(n))) for n in archive.namelist()
                   if n.endswith(".json")]
    keys = [(m["info"]["dates"][0], tuple(sorted(m["info"]["teams"]))) for _, m in matches]
    if not matches or len(set(keys)) != len(keys) or len(dict(matches)) != len(matches):
        raise ValueError("Empty or duplicate archive")
    return sorted(matches, key=lambda item: item[1]["info"]["dates"][0])


class Ratings:
    """Online phase-specific residual averages with zero-centred prior exposure."""

    def __init__(self):
        self.players = {}
        self.context = defaultdict(lambda: np.zeros(2))
        self.elo = defaultdict(float)
        self.last = {}
        self.ground = defaultdict(int)
        self.through = ""

    def stats(self, player, day):
        stamp, values = self.players.get(player, (day, np.zeros((2, 3, 5))))
        if day != stamp:
            values = values.copy()
            values[:, :, :3] *= 0.5 ** ((day - stamp) / 365)
        return values

    def features(self, f, post):
        if self.through >= f["date"]:
            raise ValueError("History crosses forecast cutoff")
        day = date.fromisoformat(f["date"]).toordinal()
        a, b = f["teams"]
        x = [(self.elo[a] - self.elo[b]) / 200,
             np.log1p(self.ground[a, f["venue"]]) - np.log1p(self.ground[b, f["venue"]])]
        if post:
            toss = 1 if f["toss"] == a else -1
            x += [toss, toss if f["decision"] == "bat" else -toss]
        lineups = f["xi"] if post else self.last

        def strength(t):
            # Aggregate individual posterior means, not pooled team averages.
            result = np.zeros((3, 2, 3))
            for p in sorted(lineups.get(t, [])):
                v = self.stats(p, day)
                result[0] += v[:, :, 1] / (100 + v[:, :, 0])
                result[1] += v[:, :, 2] / (100 + v[:, :, 0])
                result[2] += v[:, :, 4] / (100 + v[:, :, 3])
            return result.flatten()

        return np.r_[x, strength(a) - strength(b)]

    def update(self, match, f, winner, prices=None):
        """Optional wicket prices align to every first-innings delivery, including extras."""
        sentinel = object()
        price_iter = iter(prices) if prices is not None else None
        day = date.fromisoformat(match["info"]["dates"][-1]).toordinal()
        ids = match["info"]["registry"]["people"]
        a, b = f["teams"]
        if winner:
            delta = 24 * ((winner == a) - self.prob(a, b))
            self.elo[a] += delta
            self.elo[b] -= delta
        self.last.update(f["xi"])
        for t in (a, b):
            self.ground[t, f["venue"]] += 1
        self.through = max(self.through, match["info"]["dates"][-1])
        wickets = [0, 0]
        for inn, over, ball in balls(match):
            phase = 0 if over < 6 else 1 if over < 15 else 2
            bat, bowl = ids[ball["batter"]], ids[ball["bowler"]]
            for p in (bat, bowl):
                if p not in self.players or self.players[p][0] != day:
                    self.players[p] = day, self.stats(p, day)
            u = self.players[bat][1][0, phase]
            v = self.players[bowl][1][1, phase]
            outs = [w for w in ball.get("wickets", []) if w["kind"] != "retired hurt"]
            credit = any(w["kind"] not in ("run out", "retired out", "obstructing the field")
                         for w in outs)
            if inn == 0 and price_iter is not None:
                price = next(price_iter, sentinel)
                if price is sentinel:
                    raise ValueError("too few prices")
            else:
                price = 5
            value = ball["runs"]["total"] - price * credit
            base = self.context[phase]
            mean = (base[0] + 100) / (base[1] + 100)
            cells = [self.context[key] for key in (
                (phase, inn, wickets[inn] // 3), (phase, f["venue"]), (phase, f["date"][:4]))]
            expected = sum((s + 150 * mean) / (n + 150) for s, n in cells) / len(cells)
            error = value - expected
            bat_skill, bowl_skill = u[1] / (100 + u[0]), v[1] / (100 + v[0])
            u += (1, error + bowl_skill, value - mean, 1, error + bowl_skill)
            v += (1, -error + bat_skill, mean - value, 1, -error + bat_skill)
            for cell in [base, *cells]:
                cell += (value, 1)
            wickets[inn] += len(outs)
        if price_iter is not None and next(price_iter, sentinel) is not sentinel:
            raise ValueError("unused prices")

    def prob(self, a, b):
        return 1 / (1 + 10 ** ((self.elo[b] - self.elo[a]) / 400))


def replay(matches, cutoff="9999-12-31"):
    state, rows = Ratings(), []
    pending = []
    def release(day):
        pending.sort(key=lambda item: item[0]["info"]["dates"][-1])
        while pending and pending[0][0]["info"]["dates"][-1] < day:
            state.update(*pending.pop(0))

    for day, games in groupby(matches, lambda item: item[1]["info"]["dates"][0]):
        if day >= cutoff:
            break
        release(day)
        for mid, match in games:
            if match["info"]["dates"][-1] >= cutoff:
                continue
            f = fixture(match)
            outcome = match["info"]["outcome"]
            winner = team(outcome.get("winner") or outcome.get("eliminator"))
            if winner:
                if winner not in f["teams"]:
                    raise ValueError(mid)
                rows.append(dict(id=mid, date=day, teams=f["teams"], through=state.through,
                                 y=int(winner == f["teams"][0]), elo=state.prob(*f["teams"]),
                                 pre=state.features(f, False), post=state.features(f, True)))
            pending.append((match, f, winner))
    release(cutoff)
    return state, rows
