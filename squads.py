import csv
from datetime import date

import cricket

HOW = {"auction", "rtm", "retained", "draft", "traded", "carried"}


def iso_day(day):
    if not isinstance(day, str) or len(day) != 10 or day[4] != "-" or day[7] != "-":
        raise ValueError("day must be a complete ISO date")
    date.fromisoformat(day)
    return day


class Squads:
    def __init__(
        self, players="auction_players.csv", contracts="auction_player_seasons.csv"
    ):
        self.meta = {}
        self.rosters = {}
        self.starts = {}
        self.through = "2007-12-31"
        auction_ids = {}
        with open(players, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                player_id = row["player_id"].strip()
                pid = row["cricsheet_id"].strip() or "auction:" + player_id
                auction_ids[player_id] = pid
                self.meta[pid] = dict(
                    name=row["name"].strip(),
                    role=row["role"].strip(),
                    overseas=row["country"].strip() != "India",
                )
        with open(contracts, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                season, player_id, how = (
                    row["season"].strip(),
                    row["player_id"].strip(),
                    row["how"].strip(),
                )
                if not season or not player_id or how not in HOW:
                    continue
                pid = auction_ids.get(player_id, "auction:" + player_id)
                team = cricket.team(row["team_name"].strip())
                self.rosters.setdefault((season, team), set()).add(pid)

    def update(self, day, xi):
        day = iso_day(day)
        if day < self.through:
            raise ValueError("out-of-order update")
        if not isinstance(xi, dict):
            raise TypeError("xi must map teams to lists of starting IDs")
        prepared = []
        for team_name, starters in xi.items():
            if not isinstance(starters, list):
                raise TypeError("starting IDs must be a list")
            prepared.append((cricket.team(team_name), set(starters)))
        year = day[:4]
        for team, starters in prepared:
            for pid in starters:
                self.meta.setdefault(pid, dict(name=pid, role="Unknown", overseas=True))
            key = (year, team)
            self.starts.setdefault(key, []).append(starters)
            self.rosters.setdefault(key, set()).update(starters)
        self.through = day

    def candidates(self, day, team):
        day = iso_day(day)
        if day <= self.through:
            raise ValueError("day is not after the through date")
        key = (day[:4], cricket.team(team))
        if key not in self.rosters:
            raise ValueError("missing roster")
        return set(self.rosters[key])

    def recent(self, day, team):
        day = iso_day(day)
        key = (day[:4], cricket.team(team))
        return list(reversed(self.starts.get(key, [])))[:5]

    def retained(self, day, team):
        day = iso_day(day)
        team = cricket.team(team)
        previous = set()
        previous.update(*self.starts.get((str(int(day[:4]) - 1), team), []))
        if not previous:
            return 0
        current = self.rosters.get((day[:4], team), set())
        return len(previous & current) / len(previous)
