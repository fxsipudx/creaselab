import argparse, hashlib, json
from pathlib import Path
from cricket import load
from resource_replay import replay
from forecast import predict
from metrics import evaluate

YEARS = range(2018, 2027)
KEYS = ("fixed", "constant", "dynamic")
CONTROLS = (
    Path("backtest/post_predictions.json"),
    Path("holdout/post_predictions.json"),
)


def probabilities(train, test):
    out = [{} for _ in test]
    for key in KEYS:
        copied = lambda rows: [{**r, "post": r[key]} for r in rows]
        preds = predict(copied(train), copied(test), "post", calibrate=False)
        if len(preds) != len(test):
            raise ValueError("prediction count mismatch")
        for row, pred in zip(out, preds):
            row[key] = pred["adjusted"]
    return out


def control_map():
    out = {}
    for path in CONTROLS:
        rows = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(rows, list):
            raise ValueError(f"{path} must contain a list")
        for row in rows:
            if row["id"] in out:
                raise ValueError(f"duplicate control {row['id']}")
            out[row["id"]] = row
    return out


def backtest(rows):
    saved, out = control_map(), []
    for year in YEARS:
        season = str(year)
        train = [r for r in rows if r["date"][:4] < season]
        test = [r for r in rows if r["date"][:4] == season]
        if not test:
            continue
        for row, probs in zip(test, probabilities(train, test)):
            if row["id"] not in saved:
                raise ValueError(f"missing control {row['id']}")
            control = saved[row["id"]]
            if any(row[k] != control[k] for k in ("teams", "date", "y", "through")):
                raise ValueError(f"control mismatch {row['id']}")
            if abs(control["probs"]["adjusted"] - probs["fixed"]) >= 1e-10:
                raise ValueError("adjusted probability mismatch")
            base = {k: row[k] for k in ("id", "date", "through", "teams", "y")}
            base["probs"] = {"coin": 0.5, "trees": control["probs"]["trees"], **probs}
            out.append(base)
    if len(out) != len(saved) or {r["id"] for r in out} != set(saved):
        raise ValueError("incomplete control match")
    return out


def paired(rows, baseline):
    transferred = [
        {**r, "probs": {**r["probs"], "transfer": r["probs"][baseline]}} for r in rows
    ]
    return evaluate(transferred)["models"]["dynamic"]["log_loss_difference_vs_transfer"]


def manifest():
    names = [str(p) for p in sorted(Path(".").glob("resource*.py"))]
    names += [
        "cricket.py",
        "forecast.py",
        "metrics.py",
        "ipl_json.zip",
        *map(str, CONTROLS),
    ]
    return {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in names}


def fixture_report(rows, query):
    train = [r for r in rows if r["date"][:4] < query["date"][:4]]
    return {
        "teams": query["teams"],
        "through": query["through"],
        "probs": probabilities(train, [query])[0],
    }


def write(path, value):
    path.write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--out", type=Path, default=Path("resource-results"))
    args = parser.parse_args()
    target = (
        json.loads(args.fixture.read_text(encoding="utf-8")) if args.fixture else None
    )
    rows, query, audits = replay(load("ipl_json.zip"), target)
    if query is not None:
        print(json.dumps(fixture_report(rows, query), indent=2, allow_nan=False))
        return
    predictions = backtest(rows)
    periods = {
        "2018-25": [r for r in predictions if r["date"][:4] < "2026"],
        "exploratory_2026": [r for r in predictions if r["date"][:4] == "2026"],
    }
    metrics = {name: evaluate(group) for name, group in periods.items()}
    metrics["paired_dynamic_differences"] = {
        name: {b: paired(group, b) for b in ("fixed", "constant", "trees")}
        for name, group in periods.items()
    }
    args.out.mkdir(parents=True, exist_ok=False)
    outputs = [
        ("predictions.json", predictions),
        ("metrics.json", metrics),
        ("tables.json", audits),
        ("manifest.json", manifest()),
    ]
    for name, value in outputs:
        write(args.out / name, value)


if __name__ == "__main__":
    main()
