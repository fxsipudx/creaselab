"""Reproducible python -S warm and verified-load timings on the 2018 final."""

import argparse
import json
import statistics
import time
import zipfile
from pathlib import Path

from tactical_artifact import evidence_from, load_bundle, probabilities
from tactical_stats import lost


def measure(fn, n):
    times = []
    for _ in range(n):
        start = time.perf_counter_ns()
        fn()
        times.append((time.perf_counter_ns() - start) / 1e6)
    return dict(
        samples=n,
        median_ms=statistics.median(times),
        p95_ms=sorted(times)[int(0.95 * n)],
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("pin")
    args = parser.parse_args()
    with zipfile.ZipFile("ipl_json.zip") as z:
        m = json.loads(z.read("1136620.json"))
    ids = m["info"]["registry"]["people"]
    inn = m["innings"][1]
    prefix = [o["deliveries"] for o in inn["overs"][:10]]
    balls = [b for over in prefix for b in over]
    for b in balls:
        for key in ("bowler", "batter", "non_striker"):
            b[key] = ids[b[key]]
        for w in b.get("wickets", []):
            w["player_out"] = ids[w["player_out"]]
    state = dict(
        league="ipl",
        date="2018-05-27",
        completed=10,
        surge="none",
        score=sum(b["runs"]["total"] for b in balls),
        wickets=sum(map(lost, balls)),
        target=inn["target"]["runs"],
    )

    def read():
        return load_bundle(args.bundle, args.pin, "ipl", state["date"])

    bundle = read()
    print(
        json.dumps(
            dict(
                bytes=args.bundle.stat().st_size,
                verified_load=measure(read, 30),
                selection=measure(
                    lambda: probabilities(
                        bundle, state["score"], state["wickets"], prefix
                    ),
                    1000,
                ),
                evidence=measure(lambda: evidence_from(bundle, state), 1000),
            ),
            indent=2,
        )
    )
