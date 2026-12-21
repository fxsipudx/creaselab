"""Single-operator binary exchange pilot. Never writes to the forecast ledger."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from ledger import LEAGUES, POINTS, append, digest, folder, stamp


RULES = {
    "super_over": True,
    "dls": True,
    "no_result_void": True,
    "unresolved_tie_void": True,
}
FIELDS = {
    "team",
    "provider",
    "market_id",
    "rules",
    "source",
    "ball_settled_utc",
    "quote_utc",
    "bid",
    "ask",
    "bid_size",
    "ask_size",
}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate(issue, book, captured):
    if not isinstance(book, dict) or set(book) != FIELDS:
        raise ValueError("Expected one binary probability book")
    if not all(text(book[k]) for k in ("team", "provider", "market_id", "source")):
        raise ValueError("Missing book identity or source")
    if book["team"] not in issue["input"]["teams"]:
        raise ValueError("Unknown contract team")
    rules = book["rules"]
    if (
        not isinstance(rules, dict)
        or set(rules) != set(RULES)
        or not all(v is True for v in rules.values())
    ):
        raise ValueError("Settlement rules do not match")
    if not all(
        type(book[k]) in (int, float) and math.isfinite(book[k])
        for k in ("bid", "ask", "bid_size", "ask_size")
    ):
        raise ValueError("Invalid numeric book")
    bid, ask = book["bid"], book["ask"]
    if not (0 < bid <= ask < 1 and min(book["bid_size"], book["ask_size"]) > 0):
        raise ValueError("Need positive two-sided probability liquidity")
    settled = stamp(book["ball_settled_utc"])
    quoted = stamp(book["quote_utc"])
    if not (
        stamp(issue["input"]["start"])
        <= settled
        <= stamp(issue["input"]["cutoff"])
        <= stamp(issue["issued"])
        < quoted
        <= captured
    ):
        raise ValueError("Quote must follow an issued, settled checkpoint")
    mid = (bid + ask) / 2
    return dict(
        spread=ask - bid, p_first=mid if book["team"] == issue["team"] else 1 - mid
    )


def read_issue(directory, point):
    if point not in POINTS:
        raise ValueError("In-play only")
    raw = (directory / f"{point}.jsonl").read_bytes()
    issue = json.loads(raw)
    if (
        issue["league"] != directory.parent.name
        or issue["id"] != directory.name
        or issue["point"] != point
        or issue["model"] != "scoreboard-v1"
        or issue["input"]["state"]["point"] != point
        or issue["team"] != issue["input"]["state"]["first"]
    ):
        raise ValueError("Wrong fixture or forecast")
    return issue, digest(raw)


def capture(directory, side, point, book):
    issue, pin = read_issue(directory, point)
    if (directory / "result.jsonl").exists() or any(
        (directory / f"{p}.jsonl").exists() for p in POINTS[POINTS.index(point) + 1 :]
    ):
        raise ValueError("Closed checkpoint")
    now = datetime.now(timezone.utc)
    row = dict(
        ledger_sha256=pin,
        captured_utc=now.isoformat(),
        book=book,
        **validate(issue, book, now),
    )
    append(side / f"{point}.jsonl", row)
    return row


def read_quote(directory, side, point):
    issue, pin = read_issue(directory, point)
    raw = (side / f"{point}.jsonl").read_bytes()
    row = json.loads(raw)
    captured = stamp(row["captured_utc"])
    expected = validate(issue, row["book"], captured)
    if row["ledger_sha256"] != pin or any(row[k] != v for k, v in expected.items()):
        raise ValueError("Ledger or quote mismatch")
    return issue, row, digest(raw)


def window(row, next_ball, source, now):
    if (
        not text(source)
        or not stamp(row["book"]["ball_settled_utc"]) < stamp(next_ball) <= now
    ):
        raise ValueError("Need an observed next delivery and its source")
    return stamp(row["captured_utc"]) < stamp(next_ball)


def confirm(directory, side, point, next_ball, source):
    _, row, pin = read_quote(directory, side, point)
    now = datetime.now(timezone.utc)
    valid = window(row, next_ball, source, now)
    record = dict(
        quote_sha256=pin,
        next_ball_utc=stamp(next_ball).isoformat(),
        confirmed_utc=now.isoformat(),
        source=source,
        in_window=valid,
    )
    append(side / f"{point}.window.jsonl", record)
    return record


def audit(directory, side):
    result = json.loads((directory / "result.jsonl").read_bytes())
    if (result["league"], result["id"]) != (directory.parent.name, directory.name):
        raise ValueError("Unmatched settlement")
    points = set(result["scores"]) - {"pre"}
    if points != {p for p in POINTS if (directory / f"{p}.jsonl").exists()}:
        raise ValueError("Incomplete settlement")
    status = {}
    pairs = []
    for point in POINTS:
        if point not in points:
            continue
        issue, pin = read_issue(directory, point)
        if pin != result["scores"][point]["sha256"]:
            raise ValueError("Settled forecast changed")
        if not (side / f"{point}.jsonl").exists():
            status[point] = "missing"
            continue
        _, row, quote_pin = read_quote(directory, side, point)
        path = side / f"{point}.window.jsonl"
        if not path.exists():
            status[point] = "unconfirmed"
            continue
        proof = json.loads(path.read_bytes())
        valid = window(
            row, proof["next_ball_utc"], proof["source"], stamp(proof["confirmed_utc"])
        )
        if proof["quote_sha256"] != quote_pin or proof["in_window"] is not valid:
            raise ValueError("Window or quote changed")
        if not valid or stamp(proof["next_ball_utc"]) > stamp(result["settled"]):
            status[point] = "outside_window"
            continue
        winner = result["winner"]
        if winner == "void":
            status[point] = "void"
            continue
        if winner not in issue["input"]["teams"]:
            raise ValueError("Unknown winner")

        def loss(p):
            return -math.log(max(1e-15, p if winner == issue["team"] else 1 - p))

        pair = dict(model=loss(issue["p"]), market=loss(row["p_first"]))
        if pair["model"] != result["scores"][point]["loss"]:
            raise ValueError("Settlement loss mismatch")
        status[point] = pair
        pairs.append(pair)
    return dict(
        points=status,
        paired=len(pairs),
        issued=len(points),
        model_minus_market=sum(p["model"] - p["market"] for p in pairs) / len(pairs)
        if pairs
        else None,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ledger", type=Path, default=Path("ledger"))
    parser.add_argument("--root", type=Path, default=Path("benchmarks"))
    parser.add_argument("league", choices=LEAGUES)
    parser.add_argument("id")
    commands = parser.add_subparsers(dest="action", required=True)
    quote = commands.add_parser("capture")
    quote.add_argument("point", choices=POINTS)
    quote.add_argument("book", type=Path)
    check = commands.add_parser("confirm")
    check.add_argument("point", choices=POINTS)
    check.add_argument("next_ball")
    check.add_argument("source")
    commands.add_parser("audit")
    args = parser.parse_args()
    directory = folder(args.ledger, args.league, args.id)
    side = folder(args.root, args.league, args.id)
    if args.root.resolve().is_relative_to(args.ledger.resolve()):
        parser.error("Benchmarks must be outside the ledger")
    if args.action == "capture":
        row = capture(directory, side, args.point, json.loads(args.book.read_bytes()))
    elif args.action == "confirm":
        row = confirm(directory, side, args.point, args.next_ball, args.source)
    else:
        row = audit(directory, side)
    print(json.dumps(row, indent=2))


if __name__ == "__main__":
    main()
