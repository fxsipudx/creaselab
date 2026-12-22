"""Export the site's data files from the engine's own outputs.

Run from anywhere: python website/build_data.py
Needs ipl_json.zip and the local result folders described in REPRODUCE.md.
"""

import json
import random
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from scoreboard_artifact import load_artifact, sha  # noqa: E402
from tactical_rules import profile  # noqa: E402
from tactical_stats import matches_state, observation, rate, summarize  # noqa: E402
from tactics import leverage  # noqa: E402

DAY = "2026-05-31"  # evidence stops before the 2026 final
POINTS = ("first6", "first10", "first15", "break", "chase6", "chase10", "chase15")


def write(name, var, data):
    text = json.dumps(data, separators=(",", ":"), allow_nan=False)
    (HERE / name).write_text(f"var {var}={text};\n")
    print(name, len(text) // 1024, "KB")


def engine():
    path = ROOT / "artifact-parity-results/ipl-2026.json"
    raw = path.read_bytes()
    pin = json.loads((path.parent / "manifest.json").read_text())
    if sha(raw) not in json.dumps(pin):
        raise SystemExit("ipl-2026.json does not match its manifest")
    model = load_artifact(path, sha(raw), "ipl", 2026)
    rules = profile("ipl", DAY)
    index = {n: [] for n in range(6, 20)}
    with zipfile.ZipFile(ROOT / "ipl_json.zip") as z:
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            match = json.loads(z.read(name))
            for n in index:
                row = observation(rules, DAY, n, match)
                if row:
                    w, need, group, values = row
                    index[n].append((w, need, group, values))
    write(
        "data/engine-data.js",
        "ENGINE",
        dict(
            since=rules.history_from,
            before=DAY,
            through=model.through,
            table=model.table,
            mean=model.mean,
            scale=model.scale,
            coef=model.coef,
            intercept=model.intercept,
            index={
                n: [
                    [w, need, r, int(fell), int(met), -1 if won is None else int(won)]
                    for w, need, _, (r, fell, met, won) in rows
                ]
                for n, rows in index.items()
            },
        ),
    )
    rng = random.Random(42)
    cases = []
    for _ in range(400):
        n = rng.randint(6, 19)
        score = rng.randint(3 * n, 12 * n)
        d = dict(
            completed=n,
            score=score,
            wickets=rng.randint(0, 9),
            target=score + rng.randint(1, 15 * (20 - n)),
        )
        rows = [v for w, need, _, v in index[n] if matches_state(d, w, need)]
        cases.append(
            dict(
                state=d,
                leverage=leverage(model, n, score, d["wickets"], d["target"]),
                evidence=summarize(rows),
            )
        )
    write("test/vectors.js", "VECTORS", cases)


def csk():
    season = json.loads((ROOT / "csk-2018-results/season.json").read_text())
    cards = []
    for c in season["cards"]:
        cards.append(
            dict(
                id=c["id"],
                date=c["date"],
                opponent=c["opponent"],
                won=c["won"],
                late=(c.get("late_chase") or {}).get("state"),
                chase=c["chase"],
                decisions=[
                    dict(
                        over=x["over"],
                        score=x["score"],
                        wickets=x["wickets"],
                        actual=x["actual"],
                        category=x["category"],
                        top=x["top"],
                        probs={k: round(v, 6) for k, v in x["probs"].items()},
                        runs=x["runs"],
                        falls=x["dismissals"],
                    )
                    for x in c["decisions"]
                ],
            )
        )
    write("data/csk-data.js", "CSK", cards)


def evidence():
    rows = json.loads((ROOT / "scoreboard-results/ipl/predictions.json").read_text())
    rows = [r for r in rows if r["y"] is not None]
    points = []
    for p in POINTS:
        pool = [r for r in rows if r["state"]["point"] == p]
        points.append(
            dict(
                point=p,
                n=len(pool),
                correct=sum((r["p"] > 0.5) == bool(r["y"]) for r in pool),
            )
        )
    bins = []
    pool = [(1 - r["p"], 1 - r["y"]) for r in rows if r["state"]["point"] == "chase10"]
    for i in range(5):
        part = [(p, y) for p, y in pool if i / 5 <= p < (i + 1) / 5 or (i == 4 and p == 1)]
        s = rate([bool(y) for _, y in part])
        bins.append(
            dict(
                n=len(part),
                won=s["count"],
                predicted=sum(p for p, _ in part) / len(part),
                low=s["wilson95"][0],
                high=s["wilson95"][1],
            )
        )
    write(
        "data/evidence-data.js",
        "EVIDENCE",
        dict(matches=len({r["id"] for r in rows}), points=points, bins=bins),
    )
    print(points, bins, sep="\n")


if __name__ == "__main__":
    engine()
    csk()
    evidence()
