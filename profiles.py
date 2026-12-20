import numpy as np
import datetime


class Profiles:
    def __init__(self):
        self.prior = np.array([30, 45, 11, 5, 5, 4], float)
        self.population = np.zeros((3, 6))
        self.piw, self.phase_venue, self.phase_year = {}, {}, {}
        self.players = {}
        self.through = ""

    @staticmethod
    def _date(day):
        if isinstance(day, datetime.date):
            return day.date() if isinstance(day, datetime.datetime) else day
        return datetime.date.fromisoformat(str(day))

    def _shrunk(self, counts, phase):
        popc = self.population[phase]
        pop = (popc + self.prior) / (popc.sum() + self.prior.sum())
        return (counts + 200.0 * pop) / (counts.sum() + 200.0)

    def _expected(self, phase, innings, bucket, venue, year):
        z = np.zeros(6)
        a = self.piw.get((phase, innings, bucket), z)
        v = self.phase_venue.get((phase, venue), z)
        y = self.phase_year.get((phase, year), z)
        return sum(self._shrunk(x, phase) for x in (a, v, y)) / 3.0

    def _decayed(self, pid, role, day):
        row = self.players.get((pid, role))
        if row is None:
            return np.zeros(3), np.zeros((3, 6))
        n, r, t = row
        f = 0.5 ** ((day - t).days / 540.0)
        return n * f, r * f

    def _phase_rate(self, pid, role, phase, day):
        n, r = self._decayed(pid, role, day)
        return r[phase] / (n[phase] + 100.0)

    def update(self, day, records):
        d = self._date(day)
        if self.through and d < self._date(self.through):
            raise ValueError("nonchronological completion date")
        eye, exp_cache, rate_cache = np.eye(6), {}, {}
        pending, pop_add = {}, np.zeros((3, 6))
        piw_add, pv_add, py_add, year = {}, {}, {}, d.year
        for rec in records:
            bat, bowl, phase, innings, venue, lost, y = rec
            if (
                phase not in (0, 1, 2)
                or innings not in (0, 1)
                or y not in range(6)
                or lost < 0
            ):
                raise ValueError("invalid record")
            phase, innings, y, lost = int(phase), int(innings), int(y), int(lost)
            bucket = lost // 3
            key = (phase, innings, bucket, venue, year)
            if key not in exp_cache:
                exp_cache[key] = self._expected(phase, innings, bucket, venue, year)
            exp = exp_cache[key]
            bw, bt = (bowl, 1, phase), (bat, 0, phase)
            for k in (bw, bt):
                if k not in rate_cache:
                    rate_cache[k] = self._phase_rate(k[0], k[1], phase, d)
            one = eye[y]
            residuals = (one - exp - rate_cache[bw], one - exp - rate_cache[bt])
            for (pid, role), res in zip(((bat, 0), (bowl, 1)), residuals):
                k2 = (pid, role)
                if k2 not in pending:
                    pending[k2] = [np.zeros(3), np.zeros((3, 6))]
                pending[k2][0][phase] += 1.0
                pending[k2][1][phase] += res
            pop_add[phase, y] += 1.0
            for table, k3 in (
                (piw_add, (phase, innings, bucket)),
                (pv_add, (phase, venue)),
                (py_add, (phase, year)),
            ):
                table.setdefault(k3, np.zeros(6))[y] += 1.0
        for k, (dn, dr) in pending.items():
            row = self.players.get(k)
            if row is None:
                self.players[k] = [dn, dr, d]
            else:
                f = 0.5 ** ((d - row[2]).days / 540.0)
                row[0][:], row[1][:] = row[0] * f + dn, row[1] * f + dr
                row[2] = d
        for src, dst in (
            (piw_add, self.piw),
            (pv_add, self.phase_venue),
            (py_add, self.phase_year),
        ):
            for k, v in src.items():
                dst[k] = dst.get(k, np.zeros(6)) + v
        self.population += pop_add
        self.through = d.isoformat()

    def vector(self, day, pid, role, phase):
        d = self._date(day)
        if self.through and d <= self._date(self.through):
            raise ValueError("day must be after through")
        if role not in (0, 1) or phase not in (0, 1, 2):
            raise ValueError("invalid role or phase")
        role, phase = int(role), int(phase)
        out = np.zeros(12)
        n, r = self._decayed(pid, role, d)
        out[:6] = r[phase] / (n[phase] + 100.0)
        out[6:] = r.sum(axis=0) / (n.sum() + 150.0)
        return out
