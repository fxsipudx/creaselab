import argparse, hashlib, json
import warnings
from pathlib import Path
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
import delivery_study
from cricket import load
from delivery_study import design
from shot_labels import load_labels
from shot_replay import build
from shot_report import summarize


def counts(items, key):
    vals = [x.get(key) for x in items if isinstance(x, dict)]
    return {v: vals.count(v) for v in ("0", "1")}


def native(x):
    return x.item() if isinstance(x, np.generic) else x


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if isinstance(x, np.ndarray):
        return x.tolist()
    if isinstance(x, np.generic):
        return native(x)
    return x if x is None or isinstance(x, (str, int, float, bool)) else str(x)


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(path, obj):
    with path.open("w") as f:
        json.dump(clean(obj), f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="shot-results")
    args = parser.parse_args()
    out = Path(args.out)
    if out.exists():
        raise SystemExit(f"output exists: {out}")
    matches = load("ipl_json.zip")
    labels = load_labels(matches)
    items = list(labels.values()) if isinstance(labels, dict) else list(labels)
    with_ctrl = sum(isinstance(x, dict) and "ctrl" in x for x in items)
    both = sum(
        isinstance(x, dict)
        and x.get("control") in ("0", "1")
        and x.get("ctrl") in ("0", "1")
        for x in items
    )
    print(
        "labels total",
        len(items),
        "with ctrl",
        with_ctrl,
        "control",
        counts(items, "control"),
        "ctrl",
        counts(items, "ctrl"),
        "both control/ctrl strings 0/1",
        both,
    )
    rows, X, n = build(matches, labels)
    X, n = np.asarray(X), np.asarray(n)
    base = np.asarray(design(rows)["history"])
    if base.ndim == 1:
        base = base[:, None]
    years = np.array([int(str(r["date"])[:4]) for r in rows])
    y = np.array([r["y"] for r in rows], dtype=np.int16)
    cuts = {"A": 0, "B": 24, "C": 29, "D": 35, "E": 42}
    matrices = {k: np.concatenate((base, X[:, :v]), axis=1) for k, v in cuts.items()}
    matrices["alternate"] = np.concatenate((base, X[:, :29], X[:, 42:48]), axis=1)
    groups = {}
    with threadpool_limits(limits=2), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        for test_year in range(2021, 2027):
            train_idx = np.flatnonzero((years >= 2019) & (years < test_year))
            test_idx = np.flatnonzero(years == test_year)
            if len(train_idx) == 0 or len(test_idx) == 0:
                raise ValueError(test_year)
            print(test_year, len(train_idx), len(test_idx), flush=True)
            loss_map = {
                k: np.asarray(
                    delivery_study.losses(m, train_idx, test_idx, y), dtype=float
                )
                for k, m in matrices.items()
            }
            for pos, row_idx in enumerate(test_idx):
                row = rows[row_idx]
                for subset in ("all", "experienced"):
                    if subset == "experienced" and n[row_idx] < 50:
                        continue
                    mid = native(row["id"])
                    rec = groups.setdefault(
                        (mid, subset),
                        {
                            "id": mid,
                            "date": str(row["date"]),
                            "subset": subset,
                            "n": 0,
                            "loss": {k: 0.0 for k in matrices},
                        },
                    )
                    rec["n"] += 1
                    for k, vals in loss_map.items():
                        rec["loss"][k] += float(vals[pos])
    records = sorted(
        groups.values(), key=lambda r: (r["date"], str(r["id"]), r["subset"])
    )
    out.mkdir(parents=True, exist_ok=False)
    dump(out / "matches.json", records)
    dump(out / "metrics.json", summarize(records))
    patterns = "shot*.py delivery*.py profiles.py cricket.py eras.py matchup.py player_meta.csv ipl_json.zip .local_verified_shots.csv .local_ipl_labels.csv".split()
    manifest = {}
    for pattern in patterns:
        for path in sorted(Path(".").glob(pattern)):
            if path.is_file():
                manifest[path.name] = sha256(path)
    dump(out / "manifest.json", manifest)


if __name__ == "__main__":
    main()
