"""Cache public ESPN fixture times and IEM routine airport observations."""
import json
from datetime import date, timedelta
from pathlib import Path
from time import sleep

import requests

from cricket import load

ROOT = Path("weather-results")
SERIES = dict(
    enumerate(
        (
            968923,
            1078425,
            1131611,
            1165643,
            1210595,
            1249214,
            1298423,
            1345038,
            1410320,
            1449924,
            1510719,
        ),
        2016,
    )
)
STATIONS = {
    "Wankhede": "VABB",
    "Brabourne": "VABB",
    "Dr DY": "VABB",
    "Eden Gardens": "VECC",
    "Rajiv Gandhi": "VOHS",
    "M Chinnaswamy": "VOBL",
    "MA Chidambaram": "VOMM",
    "Narendra Modi": "VAAH",
    "Dubai": "OMDB",
    "Sawai Mansingh": "VIJP",
    "Maharashtra Cricket": "VAPO",
    "Sheikh Zayed": "OMAA",
    "Arun Jaitley": "VIDP",
    "Feroz Shah": "VIDP",
    "Bharat Ratna": "VILK",
    "Punjab Cricket": "VICG",
    "Sharjah": "OMSJ",
    "Maharaja Yadavindra": "VICG",
    "Andhra Cricket": "VOVZ",
    "Saurashtra": "VARK",
    "Himachal Pradesh": "VIGG",
    "Barsapara": "VEGT",
    "Holkar": "VAID",
    "Green Park": "VIKA",
    "Shaheed Veer": "VERP",
}


def station(venue):
    return next(code for name, code in STATIONS.items() if venue.startswith(name))


def cached(path, url, params):
    if path.exists():
        return path.read_text()
    sleep(6 if path.suffix == ".csv" else 0.5)
    r = requests.get(url, params=params, timeout=65)
    if r.status_code == 429:
        sleep(max(60, int(r.headers.get("Retry-After", "60"))))
        r = requests.get(url, params=params, timeout=65)
    r.raise_for_status()
    if path.suffix == ".json":
        r.json()["events"]
    elif not r.text.startswith("station,valid"):
        raise ValueError(r.text[:160])
    with path.open("x") as f:
        f.write(r.text)
    return r.text


def schedules(year, items):
    url = f"https://site.api.espn.com/apis/site/v2/sports/cricket/{SERIES[year]}/scoreboard"
    found = {}

    def add(path, params):
        try:
            data = json.loads(
                cached(
                    path,
                    url if params else url.replace(str(SERIES[year]), "8048"),
                    params or {"season": year},
                )
            )
        except requests.RequestException as exc:
            print(path, exc, flush=True)
            return
        for e in data["events"]:
            if e.get("id") in items and e.get("date"):
                found.setdefault(e["id"], set()).add((e["date"], e["name"]))

    add(ROOT / f"espn{year}.json", "")
    for size in (4, 7, 10):
        dates = {
            info["dates"][0][:size].replace("-", "")
            for mid, info in items.items()
            if mid not in found
        }
        for d in sorted(dates):
            add(ROOT / f"series{d}.json", {"dates": d})
    return found


def observations(year, items):
    dates = [date.fromisoformat(i["dates"][0]) for i in items.values()]
    a, end = min(dates) - timedelta(days=8), max(dates) + timedelta(days=1)
    while a < end:
        b = min(end, a + timedelta(days=14))
        codes = sorted(
            {
                station(i["venue"])
                for i in items.values()
                if a <= date.fromisoformat(i["dates"][0]) < b + timedelta(days=7)
            }
        )
        if codes:
            params = dict(
                station=codes,
                data=["tmpc", "dwpc", "sknt"],
                year1=a.year,
                month1=a.month,
                day1=a.day,
                year2=b.year,
                month2=b.month,
                day2=b.day,
                tz="Etc/UTC",
                format="onlycomma",
                latlon="yes",
                missing="M",
                trace="T",
                direct="no",
                report_type=3,
            )
            try:
                cached(
                    ROOT / f"metar{a}.csv",
                    "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py",
                    params,
                )
            except requests.RequestException as exc:
                print(a, exc, flush=True)
        a = b


def seasons():
    matches = load("ipl_json.zip")
    for year in SERIES:
        yield year, {
            mid: m["info"]
            for mid, m in matches
            if m["info"]["dates"][0].startswith(str(year))
        }


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    for year, items in seasons():
        fixtures = schedules(year, items)
        observations(year, items)
        print(year, len(fixtures), len(items), flush=True)
