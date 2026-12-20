"""Check the 2018-24 IPL workbook against Cricsheet. Keep label files local."""

import argparse
import csv
import json

import openpyxl

from cricket import load


def _i(x):
    value = float(x)
    if not value.is_integer():
        raise ValueError(f"Nonintegral identifier or count: {x}")
    return int(value)


def audit(rows, matches, people, writer=None):
    """Return {year: counts} for 2018..2024 verifying strict key alignment."""
    blank = {"", "NA", "UNKNOWN", "N/A", "NAN", "NULL"}
    fields = ("line", "length", "shot", "control")
    years = {
        str(y): {
            "cricsheet_deliveries": 0,
            "source_rows": 0,
            "key_matches": 0,
            "verified": 0,
            "line": 0,
            "length": 0,
            "shot": 0,
            "control": 0,
            "all_four": 0,
            "verified_games": 0,
        }
        for y in range(2018, 2025)
    }
    games = {y: set() for y in years}
    meta = {}
    for mid, m in matches:
        dates = m.get("info", {}).get("dates") or []
        if dates:
            meta[str(_i(mid))] = (str(_i(str(dates[0])[:4])), m)
    src, deliv = {}, {}
    for r in rows:
        mid = str(_i(r["p_match"]))
        if mid in meta:
            src.setdefault(
                (mid, _i(r["inns"]), _i(r["over"]), _i(r["ball"])), []
            ).append(r)
            if meta[mid][0] in years:
                years[meta[mid][0]]["source_rows"] += 1
    for mid, (y, m) in meta.items():
        if y not in years:
            continue
        reg = m.get("info", {}).get("registry", {}).get("people", {})
        n = 0
        for inns in m.get("innings", []):
            if inns.get("super_over"):
                continue
            n += 1
            for ov in inns.get("overs", []):
                for ball, d in enumerate(ov.get("deliveries", []), 1):
                    if y in years:
                        years[y]["cricsheet_deliveries"] += 1
                    deliv.setdefault((mid, n, ov["over"] + 1, ball), []).append(
                        (d, reg)
                    )
    for k, rs in src.items():
        ds = deliv.get(k)
        if len(rs) != 1 or not ds or len(ds) != 1:
            continue
        y = meta[k[0]][0]
        if y not in years:
            continue
        years[y]["key_matches"] += 1
        r, (d, reg) = rs[0], ds[0]
        ex = d.get("extras") or {}
        bat = people.get(str(_i(r["p_bat"])), 0) == reg.get(d.get("batter"), 1)
        bowl = people.get(str(_i(r["p_bowl"])), 0) == reg.get(d.get("bowler"), 1)
        if not (
            bat
            and bowl
            and _i(r["score"]) == d["runs"]["total"]
            and _i(r.get("wide") or 0) == ex.get("wides", 0)
            and _i(r.get("noball") or 0) == ex.get("noballs", 0)
        ):
            continue
        years[y]["verified"] += 1
        if writer is not None:
            writer.writerow(
                {
                    "id": k[0],
                    "inns": k[1],
                    "over": k[2],
                    "ball": k[3],
                    **{f: r.get(f) for f in fields},
                }
            )
        games[y].add(k[0])
        good = [
            r.get(f) is not None and str(r.get(f)).strip().upper() not in blank
            for f in fields
        ]
        for f, ok in zip(fields, good):
            if ok:
                years[y][f] += 1
        if all(good):
            years[y]["all_four"] += 1
    for y in years:
        years[y]["verified_games"] = len(games[y])
    return years


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook")
    parser.add_argument("--out", default=".local_verified_shots.csv")
    args = parser.parse_args()
    wb = openpyxl.load_workbook(args.workbook, read_only=True, data_only=True)
    values = iter(wb.active.values)
    header = [str(x).strip() for x in next(values)]
    cols = "p_match inns over ball p_bat p_bowl score wide noball line length shot control".split()
    pos = [header.index(c) for c in cols]
    rows = [
        dict(zip(cols, (row[i] for i in pos)))
        for row in values
        if row[pos[0]] is not None
    ]
    wb.close()
    with open("player_meta.csv", newline="") as f:
        people = {
            r["cricinfo_id"]: r["cricsheet_id"]
            for r in csv.DictReader(f)
            if r["cricsheet_id"]
        }
    with open(args.out, "x", newline="") as f:
        writer = csv.DictWriter(f, "id inns over ball line length shot control".split())
        writer.writeheader()
        print(json.dumps(audit(rows, load("ipl_json.zip"), people, writer)))


if __name__ == "__main__":
    main()
