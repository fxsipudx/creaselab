import argparse, glob, hashlib, json, warnings
from pathlib import Path
import sklearn.exceptions
from threadpoolctl import threadpool_limits
from cricket import load
from shot_labels import load_labels
from sequence_data import events
from sequence_features import features
from sequence_fit import score
from sequence_report import summarize


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def manifest():
    names = sorted(glob.glob("sequence*.py")) + [
        "cricket.py",
        "shot_labels.py",
        ".local_ipl_labels.csv",
        ".local_verified_shots.csv",
        "ipl_json.zip",
    ]
    return {name: sha256(name) for name in names}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="sequence-results")
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists():
        raise FileExistsError(out)
    matches = load("ipl_json.zip")
    labels = load_labels(matches)
    rows = list(events(matches, labels))
    x = [features(r) for r in rows]
    records = []
    with threadpool_limits(1), warnings.catch_warnings():
        warnings.simplefilter("error", sklearn.exceptions.ConvergenceWarning)
        for year in range(2021, 2025):
            print(year, flush=True)
            records.extend(score(rows, x, year))
    out.mkdir(parents=True, exist_ok=False)
    write(out / "matches.json", records)
    write(out / "metrics.json", summarize(records))
    write(out / "manifest.json", manifest())


if __name__ == "__main__":
    main()
