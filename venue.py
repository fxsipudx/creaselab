import datetime

import cricket
import eras
import numpy as np

ALIASES = {
    "M Chinnaswamy Stadium, Bangalore": "M Chinnaswamy Stadium, Bengaluru",
    "Feroz Shah Kotla, Delhi": "Arun Jaitley Stadium",
    "Punjab Cricket Association Stadium, Mohali, Chandigarh": "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh",
    "Subrata Roy Sahara Stadium, Pune": "Maharashtra Cricket Association Stadium, Pune",
}
HALF_LIFE = 730.0
PRIOR_BALLS = 900.0
SHAPE = (2, 3, 9)


def canonical(name):
    return ALIASES.get(name, name)


def _date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    return datetime.date.fromisoformat(str(value)[:10])


class Venue:
    def __init__(self):
        self.last = None
        self.league = []
        self.venues = {}

    @staticmethod
    def _phase(over):
        if over < 6:
            return 0
        if over < 15:
            return 1
        return 2

    @staticmethod
    def _decayed(rows, day):
        total = np.zeros(SHAPE, dtype=float)
        for ended, counts in rows:
            if ended >= day:
                break
            weight = 0.5 ** ((day - ended).days / HALF_LIFE)
            total += counts * weight
        return total

    def update(self, match):
        info = match["info"]
        day = _date(info["dates"][-1])
        if self.last is not None and day < self.last:
            raise ValueError("nonchronological update")

        counts = np.zeros(SHAPE, dtype=float)
        for innings, over, ball in cricket.balls(match):
            phase = self._phase(over)
            counts[innings, phase, eras.outcome(ball)] += 1.0

        self.last = day
        self.league.append((day, counts))
        venue = canonical(info["venue"])
        self.venues.setdefault(venue, []).append((day, counts.copy()))

    def adjust(self, f, base):
        day = _date(f["date"])
        if self.last is not None and self.last >= day:
            raise ValueError("out-of-order fixture")
        venue = canonical(f["venue"])
        local = self._decayed(self.venues.get(venue, ()), day)
        if not np.any(local):
            return base.copy()

        league_counts = self._decayed(self.league, day)
        league = eras.normalize(league_counts + eras.PRIOR)
        exposure = local.sum(axis=-1, keepdims=True)
        posterior = (local + PRIOR_BALLS * league) / (exposure + PRIOR_BALLS)
        return eras.normalize(base * posterior / league)
