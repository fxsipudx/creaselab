import csv
import json
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from math import acos, cos, degrees, radians, sin, tan

from cricket import team
from weather_fetch import ROOT, seasons, station


def reports():
    stations = defaultdict(dict)
    for path in sorted(ROOT.glob("metar*.csv")):
        with path.open() as f:
            for r in csv.DictReader(f):
                try:
                    values = tuple(
                        float(r[k]) for k in ("tmpc", "dwpc", "sknt", "lat", "lon")
                    )
                except (TypeError, ValueError):
                    continue
                t, d, w, lat, lon = values
                if not (
                    -10 <= d <= t <= 55
                    and 0 <= w <= 80
                    and 5 < lat < 40
                    and 50 < lon < 100
                ):
                    continue
                when = datetime.fromisoformat(r["valid"]).replace(tzinfo=timezone.utc)
                data = stations[r["station"]]
                if when in data and data[when] != values:
                    data[when] = None
                else:
                    data[when] = values
    return {
        code: sorted((t, v) for t, v in data.items() if v)
        for code, data in stations.items()
    }


def prior(series, start):
    cutoff = start - timedelta(minutes=30)
    i = bisect_right(series, cutoff, key=lambda r: r[0]) - 1
    if i < 0 or start - series[i][0] > timedelta(minutes=120):
        return None
    when, (temp, dew, wind, lat, lon) = series[i]
    return dict(
        time=when.isoformat(), temp=temp, spread=temp - dew, wind=wind, lat=lat, lon=lon
    )


def sunset_offset(start, lat, lon):
    # Approximate solar sunset in UTC; not an observation of surface cooling.
    day = start.timetuple().tm_yday
    b = radians(360 * (day - 81) / 365)
    eq = 9.87 * sin(2 * b) - 7.53 * cos(b) - 1.5 * sin(b)
    decl = radians(23.44 * sin(b))
    hour = degrees(acos(-tan(radians(lat)) * tan(decl)))
    return start.hour + start.minute / 60 - (12 + (hour - lon) / 15 - eq / 60)


def joined():
    events = defaultdict(set)
    for path in sorted([*ROOT.glob("espn*.json"), *ROOT.glob("series*.json")]):
        for e in json.loads(path.read_text())["events"]:
            if e.get("id") and e.get("date") and e.get("name"):
                events[e["id"]].add((e["date"], e["name"]))
    stations = reports()
    result = {}
    excluded = {}
    for year, items in seasons():
        for mid, info in items.items():
            if len(events[mid]) != 1:
                excluded[mid] = "missing or conflicting schedule"
                continue
            stamp, name = next(iter(events[mid]))
            start = datetime.fromisoformat(stamp).astimezone(timezone.utc)
            if (
                start.date().isoformat() != info["dates"][0]
                or set(map(team, name.split(" v "))) != set(map(team, info["teams"]))
                or not 8 <= start.hour <= 17
            ):
                excluded[mid] = "fixture mismatch"
                continue
            code = station(info["venue"])
            series = stations.get(code, [])
            obs = prior(series, start)
            fake = prior(series, start - timedelta(days=7))
            if obs is None or fake is None:
                excluded[mid] = (
                    "missing observation" if obs is None else "missing control"
                )
                continue
            result[mid] = dict(
                start=stamp,
                station=code,
                obs=obs,
                fake=fake,
                sunset=sunset_offset(start, obs["lat"], obs["lon"]),
            )
    return result, excluded


if __name__ == "__main__":
    matches, missing = joined()
    print(
        len(matches),
        Counter(m["start"][:4] for m in matches.values()),
        Counter(missing.values()),
    )
