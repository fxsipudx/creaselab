import argparse, hashlib, json, warnings
from pathlib import Path
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
from cricket import load
from live_data import build
from live_fit import scores
from live_types import adapt, encode, predict_types, FIELDS, LEVELS, OFFSETS
from sequence_report import summarize
from shot_labels import load_labels

PATTERNS = (
    "live*.py",
    "sequence*.py",
    "shot_labels.py",
    "delivery*.py",
    "profiles.py",
    "eras.py",
    "cricket.py",
    "matchup.py",
    "ipl_json.zip",
    "player_meta.csv",
    ".local_verified_shots.csv",
    ".local_ipl_labels.csv",
)
TARGETS = ("loss", "wicket", "boundary")
MODELS = ("A", "B", "C", "D", "E", "shuffled")
PAIRS = ("E-B", "E-D", "E-shuffled", "D-B", "C-B", "B-A")


def write_json(path, obj):
    with path.open("x", encoding="utf-8") as f:
        f.write(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n")


def shuffled_matrix(rows, B, p):
    # Permute category names, never delivery times, to avoid future updates.
    rng = np.random.default_rng(42)
    mappings = {}
    fake = []
    for r in rows:
        if r["id"] not in mappings:
            mappings[r["id"]] = {
                field: dict(zip(levels, rng.permutation(levels)))
                for field, levels in zip(FIELDS, LEVELS)
            }
        targets = {f: mappings[r["id"]][f].get(v, v) for f, v in r["targets"].items()}
        fake.append({**r, "targets": targets})
    return np.column_stack((B, p, adapt(fake, p)))


def manifest(root):
    groups = [[p for p in root.glob(pat) if p.is_file()] for pat in PATTERNS]
    missing = [pat for pat, hits in zip(PATTERNS, groups) if not hits]
    if missing:
        raise FileNotFoundError(",".join(missing))
    files = sorted({p for hits in groups for p in hits})
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in files
    }


def run(out):
    out = Path(out)
    if out.exists():
        raise FileExistsError(out)
    with threadpool_limits(1), warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        matches = load("ipl_json.zip")
        rows, A, B, C, y = build(matches, load_labels(matches))
        p = predict_types(rows)
        q = adapt(rows, p)
        truth = encode(rows)
        recent = np.array([r["year"] >= 2020 for r in rows])
        for probabilities in (p, q):
            for lo, hi in zip(OFFSETS, OFFSETS[1:]):
                block = probabilities[recent, lo:hi]
                if np.any(block < 0) or not np.allclose(block.sum(axis=1), 1):
                    raise ValueError("invalid type probabilities")
        matrices = {
            "A": A,
            "B": B,
            "C": C,
            "D": np.column_stack((B, p)),
            "E": np.column_stack((B, p, q)),
            "shuffled": shuffled_matrix(rows, B, p),
        }
        records = scores(rows, y, matrices, truth)
        metrics = {}
        for subset in ("all", "complete_legal"):
            models, pairs = (
                (MODELS, PAIRS)
                if subset == "all"
                else (("B", "diagnostic"), ("diagnostic-B",))
            )
            scoped = [
                {**r, "target": t, "loss": r[t]}
                for r in records
                if r["subset"] == subset
                for t in TARGETS
            ]
            metrics[subset] = summarize(scoped, models, pairs)
        hashes = manifest(Path.cwd())
        out.mkdir(parents=True, exist_ok=False)
        write_json(out / "matches.json", records)
        write_json(out / "metrics.json", metrics)
        write_json(out / "manifest.json", hashes)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="live-results")
    run(parser.parse_args(argv).out)


if __name__ == "__main__":
    main()
