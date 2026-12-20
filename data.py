"""Download a new snapshot without overwriting an existing experiment."""

import argparse
import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path
from urllib.request import urlopen

from cricket import load
from eras import LEAGUES


URL = "https://cricsheet.org/downloads/{}_json.zip"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["download", "players"])
    parser.add_argument("archive", type=Path)
    parser.add_argument("--league", choices=LEAGUES, default="ipl")
    args = parser.parse_args()
    if args.action == "download":
        url = URL.format(args.league)
        with urlopen(url, timeout=60) as response:
            data = response.read()
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            count = sum(n.endswith(".json") for n in archive.namelist())
            if not count or archive.testzip() or "README.txt" not in archive.namelist():
                raise ValueError("Incomplete archive")
        with args.archive.open("xb") as out:
            out.write(data)
        print(url, count, hashlib.sha256(data).hexdigest())
    else:
        players = set()
        for _, match in load(args.archive):
            info = match["info"]
            for lineup in info["players"].values():
                players.update((name, info["registry"]["people"][name]) for name in lineup)
        writer = csv.writer(sys.stdout)
        writer.writerow(["name", "cricsheet_id"])
        writer.writerows(sorted(players))


if __name__ == "__main__":
    main()
