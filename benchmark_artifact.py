"""Local timing diagnostic; never issues a forecast into the ledger."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter_ns

from scoreboard_artifact import LEAGUES, load_artifact


STATE = dict(point="chase10", score=82, wickets=3, target=176, limit=120)


def measure(fn, n):
    timings = []
    for _ in range(n):
        start = perf_counter_ns()
        fn()
        timings.append((perf_counter_ns() - start) / 1e6)
    return dict(
        n=n,
        median_ms=median(timings),
        p95_ms=quantiles(timings, n=100, method="inclusive")[94],
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("digest")
    parser.add_argument("league", choices=LEAGUES)
    parser.add_argument("year", type=int)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()

    def load():
        return load_artifact(args.path, args.digest, args.league, args.year)

    artifact = load()
    artifact.predict(STATE)
    if args.once:
        return
    command = [sys.executable, "-S", __file__, *sys.argv[1:], "--once"]
    print(
        json.dumps(
            dict(
                bytes=args.path.stat().st_size,
                warm=measure(lambda: artifact.predict(STATE), 10000),
                verified_load_predict=measure(lambda: load().predict(STATE), 200),
                new_process=measure(lambda: subprocess.run(command, check=True), 30),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
