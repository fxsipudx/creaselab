import argparse, glob, hashlib, json, math, os
from itertools import product
from threadpoolctl import threadpool_limits
from environment_data import games
from environment_state import forecast, snapshots
from environment_fit import evaluate

CUTS = (3, 6, 10, 15, 20)
TARGETS = ("runs", "boundaries", "wickets")
MODELS = ("A", "B", "C", "D", "E", "placebo")
PAIRS = (("E", "B"), ("E", "placebo"), ("D", "B"), ("C", "B"))


def rmse(rows, t, m):
    return math.sqrt(
        sum((r["pred"][m][t] - r["actual"][t]) ** 2 for r in rows) / len(rows)
    )


def diff(rows, t, a, b):
    return rmse(rows, t, a) - rmse(rows, t, b)


def quantile(xs, q):
    p = (len(xs) - 1) * q
    lo = math.floor(p)
    hi = math.ceil(p)
    return xs[lo] if lo == hi else xs[lo] * (hi - p) + xs[hi] * (p - lo)


def exact_ci(rows, t, a, b):
    years = sorted({r["year"] for r in rows})
    by = {y: [r for r in rows if r["year"] == y] for y in years}
    stat = [
        (
            len(by[y]),
            sum((r["pred"][a][t] - r["actual"][t]) ** 2 for r in by[y]),
            sum((r["pred"][b][t] - r["actual"][t]) ** 2 for r in by[y]),
        )
        for y in years
    ]
    vals = []
    for sample in product(stat, repeat=len(stat)):
        n, sa, sb = [sum(x[i] for x in sample) for i in range(3)]
        vals.append(math.sqrt(sa / n) - math.sqrt(sb / n))
    vals.sort()
    return [quantile(vals, 0.025), quantile(vals, 0.975)]


def compare(rows, t, a, b):
    z = rows
    years = sorted({r["year"] for r in z})
    loo = [
        {
            "year": y,
            "diff": diff([r for r in z if r["year"] != y], t, a, b)
            if len(years) > 1
            else None,
        }
        for y in years
    ]
    return {
        "diff": diff(z, t, a, b),
        "ci95": exact_ci(z, t, a, b),
        "loo": loo,
        "n": len(z),
    }


def build_metrics(records):
    out = {}
    for cut in CUTS:
        rows = [r for r in records if r["cut"] == cut]
        out[cut] = {}
        for t, name in enumerate(TARGETS):
            means = {}
            for m in MODELS:
                means[m] = rmse(rows, t, m)
            comp = {f"{a}-{b}": compare(rows, t, a, b) for a, b in PAIRS}
            out[cut][name] = {"means": means, "comparisons": comp}
    return out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def manifest():
    root = os.path.dirname(os.path.abspath(__file__))
    names = sorted(glob.glob(os.path.join(root, "environment*.py")))
    names += [
        os.path.join(root, p)
        for p in (
            "cricket.py",
            "resource_value.py",
            "progression_data.py",
            "progression_fit.py",
        )
    ]
    return {os.path.basename(p): sha256(p) for p in dict.fromkeys(names)}


def dump(path, obj):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--league", choices=("ipl", "bbl", "cpl", "psl", "sma"), required=True
    )
    ap.add_argument("--out", default="environment-results")
    args = ap.parse_args()
    records = []
    archive = os.path.join(args.out, args.league)
    if os.path.exists(archive):
        raise FileExistsError(archive)
    path = args.league + "_json.zip"
    with threadpool_limits(1):
        gs = list(games(path))
        forecast(gs)
        for cut in CUTS:
            records.extend(evaluate(snapshots(gs, cut)))
        result = build_metrics(records)
    os.makedirs(archive, exist_ok=False)
    dump(os.path.join(archive, "matches.json"), records)
    dump(os.path.join(archive, "metrics.json"), result)
    dump(os.path.join(archive, "manifest.json"), {**manifest(), path: sha256(path)})
    print(archive)


if __name__ == "__main__":
    main()
