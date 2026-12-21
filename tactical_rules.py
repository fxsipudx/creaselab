"""Season-scoped rules for uninterrupted, post-Powerplay regulation chases."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Rules:
    version: str
    event: str
    first: str
    last: str
    history_from: str
    opening_overs: int = 6
    surge_from: int | None = None
    outside_caps: tuple = (4, 5)

    def windows(self, completed, surge, outside):
        if outside is not None and (
            type(outside) is not int or outside not in self.outside_caps
        ):
            raise ValueError(f"Unsupported outside-circle cap for {self.version}")
        if self.surge_from is None:
            if surge != "none":
                raise ValueError(f"{self.version} has no Power Surge")
            return {"regulation": set()}
        if surge == "unknown":
            return {"unknown": None}
        if surge == "unused":
            if completed >= 19:
                raise ValueError("Confirm the actual Surge start")
            return {
                f"start_{s}": {s, s + 1}
                for s in range(max(self.surge_from, completed + 1), 20)
            }
        if type(surge) is not int or not self.surge_from <= surge <= min(
            completed + 1, 19
        ):
            raise ValueError("Supply the observed or announced Surge start over")
        return {"announced": {s for s in (surge, surge + 1) if s > completed}}


# The historical cohort may predate the tactical version. Never use those
# earlier matches to infer that a future season has the same playing rules.
PROFILES = {
    "bbl": (
        Rules(
            "BBL16",
            "Big Bash League",
            "2026-12-12",
            "2027-01-26",
            "2020-12-10",
            4,
            11,
            (2, 5),
        ),
    ),
    "ipl": (
        Rules(
            "IPL2018-replay",
            "Indian Premier League",
            "2018-04-07",
            "2018-05-27",
            "2008-04-18",
            outside_caps=(5,),
        ),
        Rules(
            "IPL2026", "Indian Premier League", "2026-03-28", "2026-05-31", "2023-03-31"
        ),
    ),
    "psl": (
        Rules(
            "PSL11", "Pakistan Super League", "2026-03-26", "2026-05-03", "2023-02-13"
        ),
    ),
    "cpl": (
        Rules(
            "CPL2026",
            "Caribbean Premier League",
            "2026-08-07",
            "2026-09-20",
            "2025-08-14",
        ),
    ),
    "sma": (
        Rules(
            "SMAT2026/27",
            "Syed Mushtaq Ali Trophy",
            "2026-11-14",
            "2026-12-06",
            "2024-11-23",
        ),
    ),
}


def profile(league, day):
    if date.fromisoformat(day).isoformat() != day:
        raise ValueError("Use a local YYYY-MM-DD fixture date")
    for rules in PROFILES.get(league, ()):
        if rules.first <= day <= rules.last:
            return rules
    raise ValueError(f"No supported tactical rules for {league} on {day}")
