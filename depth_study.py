import argparse, glob, hashlib, json, warnings
from pathlib import Path
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from depth_features import MODELS
from depth_fit import evaluate
from depth_replay import build
from sequence_report import summarize


def clean(obj):
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    return obj.item() if hasattr(obj, "item") else obj


def write_json(path, obj):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(clean(obj), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--league", choices=("ipl", "bbl", "cpl", "psl", "sma"), default="ipl"
    )
    parser.add_argument("--out", type=Path, default=Path("depth-results"))
    args = parser.parse_args()
    out = args.out / args.league
    if out.exists():
        raise FileExistsError(out)
    warnings.simplefilter("error", ConvergenceWarning)
    targets = ("loss", "boundary", "wicket", "runs")
    comparisons = [
        "B-A",
        "striker-B",
        "C-striker",
        "role-C",
        "D-role",
        "E-D",
        "E-C",
        "E-role",
        "E-shuffled",
    ]
    with threadpool_limits(1):
        rows, skipped = build(load(args.league + "_json.zip"))
        records = evaluate(rows)
        data = [{**r, "target": t, "loss": r[t]} for r in records for t in targets]
        report = summarize(data, list(MODELS), comparisons)
    files = sorted(glob.glob("depth*.py")) + [
        "progression_data.py",
        "progression_fit.py",
        "sequence_report.py",
        "cricket.py",
        args.league + "_json.zip",
    ]
    counts = {
        "train": sum(year < 2023 for _, year, _, _, _ in rows),
        "test": sum(year >= 2023 for _, year, _, _, _ in rows),
        "skipped": len(skipped),
    }
    manifest = {
        "league": args.league,
        "counts": counts,
        "sha256": {name: sha256(name) for name in files},
    }
    manifest["skipped"] = skipped
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "metrics.json", report)
    write_json(out / "matches.json", records)
    write_json(out / "manifest.json", manifest)


if __name__ == "__main__":
    main()
