import argparse, glob, hashlib, json, warnings
from pathlib import Path
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from progression_data import stream
from progression_fit import evaluate, MODELS
from sequence_report import summarize

LEAGUES = ("ipl", "bbl", "psl", "cpl", "sma", "t20s_male")
TARGETS = ("loss", "boundary", "wicket")
PAIRS = (
    "first-base",
    "faced-first",
    "faced-base",
    "watched-base",
    "runs-base",
    "full-other",
    "full-faced",
    "curve-full",
    "player-curve",
)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def manifest(league, train, test):
    names = (
        [f"{league}_json.zip"]
        + sorted(glob.glob("progression*.py"))
        + ["sequence_report.py"]
    )
    return {**{n: sha256(n) for n in names}, "train": train, "test": test}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--league", choices=LEAGUES, required=True)
    parser.add_argument("--out", default="progression-results")
    args = parser.parse_args()
    out = Path(args.out) / args.league
    if out.exists():
        raise FileExistsError(out)
    rows = list(stream(f"{args.league}_json.zip"))
    train = sum(r[1] < 2023 for r in rows)
    test = sum(r[1] >= 2023 for r in rows)
    print(f"rows={len(rows)} train={train} test={test}", flush=True)
    with threadpool_limits(1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        records = evaluate(rows)
    report = [
        {"id": r["id"], "year": r["year"], "target": t, "n": r["n"], "loss": r[t]}
        for r in records
        for t in TARGETS
    ]
    metrics = summarize(report, list(MODELS), PAIRS)
    out.mkdir(parents=True, exist_ok=False)
    for name, value in (
        ("matches.json", records),
        ("metrics.json", metrics),
        ("manifest.json", manifest(args.league, train, test)),
    ):
        write(out / name, value)


if __name__ == "__main__":
    main()
