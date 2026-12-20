from datetime import date
from math import exp, pi, sqrt

from scipy.special import ndtr

MEGA_YEARS = (2011, 2014, 2018, 2022, 2025)


class Strength:
    def __init__(self, half_life=365.0, sigma=0.24, reset=0.50):
        self.half_life = half_life
        self.sigma = sigma
        self.reset = reset
        self.mean = {}
        self.variance = {}
        self.last = {}
        self.through = ""

    @staticmethod
    def _date(day):
        return day if isinstance(day, date) else date.fromisoformat(day)

    def _prior_at(self, day, team):
        if team not in self.mean:
            return 0.0, self.sigma**2
        last = self.last[team]
        days = (day - last).days
        if days < 0:
            raise ValueError("day is before team's previous match")
        retention = 0.5 ** (days / self.half_life)
        crossed = sum(last.year < y <= day.year for y in MEGA_YEARS)
        retention *= self.reset**crossed
        base_variance = self.sigma**2
        variance = base_variance + retention**2 * (
            self.variance[team] - base_variance
        )
        return retention * self.mean[team], variance

    def prior(self, day, t):
        return self._prior_at(self._date(day), t)

    def predict(self, day, a, b):
        if a == b:
            raise ValueError("a and b must be distinct")
        day = self._date(day)
        if self.through and day <= date.fromisoformat(self.through):
            raise ValueError("day is not after the training period")
        ma, va = self._prior_at(day, a)
        mb, vb = self._prior_at(day, b)
        return ndtr((ma - mb) / sqrt(1 + va + vb))

    def update(self, day, winner, loser):
        day = self._date(day)
        if winner == loser:
            raise ValueError("winner and loser must differ")
        if self.through and day < date.fromisoformat(self.through):
            raise ValueError("day is before the training frontier")
        mw, vw = self._prior_at(day, winner)
        ml, vl = self._prior_at(day, loser)
        c2 = 1.0 + vw + vl
        c = sqrt(c2)
        z = (mw - ml) / c
        lam = exp(-0.5 * z * z) / (sqrt(2 * pi) * ndtr(z))
        contraction = lam * (lam + z)
        self.mean[winner] = mw + vw * lam / c
        self.mean[loser] = ml - vl * lam / c
        self.variance[winner] = vw * (1 - vw * contraction / c2)
        self.variance[loser] = vl * (1 - vl * contraction / c2)
        self.last[winner] = self.last[loser] = day
        self.through = day.isoformat()
