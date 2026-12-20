import glob, hashlib, json, math, random
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def loss(y, p):
    p = min(max(float(p), 1e-15), 1 - 1e-15)
    return -(int(y) * math.log(p) + (1 - int(y)) * math.log(1 - p))


def percentile(xs, q):
    xs = sorted(xs)
    pos = (len(xs) - 1) * q / 100
    lo, hi = int(pos), min(int(pos) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


rows = json.loads((ROOT / "market-results/matched.json").read_text(encoding="utf-8"))
if not rows:
    raise ValueError("market-results/matched.json is empty")
by_date = {}
for row in rows:
    d = loss(row["y"], row["probs"]["dynamic"]) - loss(row["y"], row["probs"]["market"])
    by_date.setdefault(row["date"], []).append(d)

dates = sorted(by_date)
observed = sum(x for ds in by_date.values() for x in ds) / len(rows)
rng = random.Random(0)
boot = []
for _ in range(5000):
    sample = [x for date in rng.choices(dates, k=len(dates)) for x in by_date[date]]
    boot.append(sum(sample) / len(sample))
lo, hi = percentile(boot, 2.5), percentile(boot, 97.5)
print(f"n={len(rows)} difference={observed:.6f} bounds=({lo:.6f},{hi:.6f})")

patterns = (
    "quotes/*.json",
    "kalshi_ipl.json",
    "strength-results/predictions.json",
    "market*.py",
)
files = sorted(
    {p for pat in patterns for p in glob.glob(str(ROOT / pat)) if Path(p).is_file()}
)
manifest = {
    str(Path(p).relative_to(ROOT)): hashlib.sha256(Path(p).read_bytes()).hexdigest()
    for p in files
}
audit = {
    "n": len(rows),
    "n_dates": len(dates),
    "difference": observed,
    "bounds": [lo, hi],
    "bootstrap": {"reps": 5000, "seed": 0, "unit": "date", "weights": "equal_match"},
    "sha256": manifest,
}
out = ROOT / "market-results/audit.json"
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("x", encoding="utf-8") as f:
    json.dump(audit, f, indent=2, sort_keys=True)
