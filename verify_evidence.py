import csv, hashlib, json, math
from datetime import date
from pathlib import Path

WHEADER = "id,date,team_a,team_b,y,pre_trees,post_fixed,post_trees,constant,dynamic,linked,domestic,shuffled,franchise,break_simple".split(
    ","
)
RHEADER = "id,year,over,actual,pooled,five,dynamic".split(",")
WM = WHEADER[5:]
RM = RHEADER[4:]
PERIODS = ("2018-25", "2026")


def per(y):
    if 2018 <= y <= 2025:
        return "2018-25"
    if y == 2026:
        return "2026"
    raise ValueError(f"year outside evidence periods: {y}")


def num(x, label, prob=False):
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"bad numeric value in {label}") from None
    if not math.isfinite(v) or (prob and not 0 < v < 1):
        raise ValueError(f"bad numeric value in {label}")
    return v


def rows(path, head, blank=()):
    with path.open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != head:
            raise ValueError(f"bad header in {path.name}")
        out = []
        for ln, row in enumerate(rd, 2):
            if None in row or any(row[h] is None for h in head):
                raise ValueError(f"malformed row in {path.name}:{ln}")
            row = {h: row[h].strip() for h in head}
            if any(row[h] == "" for h in head if h not in blank):
                raise ValueError(f"missing value in {path.name}:{ln}")
            out.append(row)
    return out


def check_manifest(root):
    try:
        man = json.loads((root / "manifest.json").read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError("invalid manifest.json") from e
    files = man.get("files", man) if isinstance(man, dict) else None
    if not isinstance(files, dict) or {
        "winners.csv",
        "remaining.csv",
        "metrics.json",
    } != set(files):
        raise ValueError("manifest lacks data files")
    for name, want in files.items():
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"unsafe manifest path: {name}")
        try:
            data = (root / rel).read_bytes()
        except OSError as e:
            raise ValueError(f"cannot read {name}") from e
        if hashlib.sha256(data).hexdigest() != str(want).lower():
            raise ValueError(f"sha256 mismatch: {name}")


def summarize(root):
    wr = rows(root / "winners.csv", WHEADER, {"break_simple"})
    if len(wr) != 601:
        raise ValueError("winners.csv must contain 601 matches")
    out = {
        p: {
            "winners": {m: {"n": 0, "log_loss": 0.0, "correct": 0.0} for m in WM},
            "remaining": {},
        }
        for p in PERIODS
    }
    ids = set()
    for row in wr:
        if row["id"] in ids:
            raise ValueError(f"duplicate match id: {row['id']}")
        ids.add(row["id"])
        try:
            d = date.fromisoformat(row["date"])
        except ValueError:
            raise ValueError(f"invalid date: {row['date']}") from None
        if row["y"] not in ("0", "1"):
            raise ValueError("y must be binary")
        y = int(row["y"])
        win = out[per(d.year)]["winners"]
        for m in WM:
            if row[m] == "":
                continue
            pr = num(row[m], m, True)
            z = win[m]
            z["n"] += 1
            z["log_loss"] += -(y * math.log(pr) + (1 - y) * math.log(1 - pr))
            z["correct"] += 0.5 if pr == 0.5 else 1 if (pr > 0.5) == bool(y) else 0
    for p, total, btotal in (("2018-25", 528, 520), ("2026", 73, 71)):
        for m in WM:
            z = out[p]["winners"][m]
            want = btotal if m == "break_simple" else total
            if z["n"] != want:
                raise ValueError(f"bad {m} count for {p}")
            z["log_loss"] = round(z["log_loss"] / z["n"], 8)
            z["correct"] = round(z["correct"], 8)
    rr = rows(root / "remaining.csv", RHEADER)
    seen = set()
    acc = {}
    for row in rr:
        try:
            year = int(row["year"])
            over = int(row["over"])
        except ValueError:
            raise ValueError("year and over must be integers") from None
        if over not in (6, 10, 15):
            raise ValueError("invalid checkpoint")
        key = (row["id"], over)
        if key in seen:
            raise ValueError(f"duplicate id+over: {row['id']} {over}")
        seen.add(key)
        pp = per(year)
        a = num(row["actual"], "actual")
        ps = [num(row[m], m) for m in RM]
        for m, pr in zip(RM, ps):
            k = (pp, over, m)
            s, n = acc.get(k, (0.0, 0))
            acc[k] = (s + (pr - a) ** 2, n + 1)
    for period, counts in (("2018-25", (521, 521, 520)), ("2026", (71, 71, 71))):
        for over, n in zip((6, 10, 15), counts):
            if acc.get((period, over, "dynamic"), (0, 0))[1] != n:
                raise ValueError("bad checkpoint count")
    for (p, over, m), (s, n) in acc.items():
        out[p]["remaining"].setdefault(str(over), {})[m] = round(math.sqrt(s / n), 8)
    return out


def main():
    root = Path("evidence")
    check_manifest(root)
    got = summarize(root)
    try:
        want = json.loads((root / "metrics.json").read_text())
    except (OSError, json.JSONDecodeError) as e:
        raise ValueError("invalid metrics.json") from e
    match = got == want
    print(
        json.dumps(
            {"manifest": "ok", "metrics_match": match},
            separators=(",", ":"),
            sort_keys=True,
        )
    )
    return 0 if match else 1


if __name__ == "__main__":
    raise SystemExit(main())
