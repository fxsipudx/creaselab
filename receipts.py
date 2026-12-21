"""RFC 3161 commitments for exact forecast and quote bytes. No ledger writes."""

import argparse
import json
import os
import re
import subprocess
from datetime import datetime, timedelta, timezone
from http.client import HTTPSConnection
from pathlib import Path
from urllib.parse import urlsplit

from benchmark_sidecar import read_issue, read_quote, window
from ledger import LEAGUES, POINTS, digest, folder, stamp


def ts(*args):
    result = subprocess.run(
        ["openssl", "ts", *args],
        capture_output=True,
        timeout=10,
        env={**os.environ, "LC_ALL": "C"},
    )
    if result.returncode:
        raise ValueError(
            "OpenSSL timestamp operation failed: "
            + result.stderr.decode(errors="replace")
        )
    return result.stdout


def submit(url, query):
    endpoint = urlsplit(url)
    if (
        endpoint.scheme != "https"
        or not endpoint.hostname
        or endpoint.username is not None
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("Supply a public HTTPS TSA endpoint without credentials")
    conn = HTTPSConnection(endpoint.hostname, endpoint.port, timeout=5)
    try:
        conn.request(
            "POST",
            endpoint.path or "/",
            query,
            {
                "Content-Type": "application/timestamp-query",
                "Accept": "application/timestamp-reply",
            },
        )
        response = conn.getresponse()
        if (
            response.status != 200
            or response.headers.get_content_type() != "application/timestamp-reply"
        ):
            raise ValueError(f"Unexpected TSA response ({response.status})")
        data = response.read(1_000_001)
        if not 0 < len(data) <= 1_000_000:
            raise ValueError("Invalid timestamp response size")
        return data
    finally:
        conn.close()


def signed_time(text):
    lines = re.findall(r"^Time stamp: (.+) GMT$", text, re.MULTILINE)
    if len(lines) != 1:
        raise ValueError("Expected one UTC timestamp")
    fmt = "%b %d %H:%M:%S" + (".%f" if "." in lines[0] else "") + " %Y"
    return datetime.strptime(lines[0], fmt).replace(tzinfo=timezone.utc)


def accuracy_ms(text):
    lines = re.findall(r"^Accuracy: (.+)$", text, re.MULTILINE)
    if lines == ["unspecified"]:
        return None
    unit = r"(unspecified|0x[0-9A-Fa-f]+|\d+)"
    match = (
        re.fullmatch(f"{unit} seconds, {unit} millis, {unit} micros", lines[0])
        if len(lines) == 1
        else None
    )
    if not match:
        raise ValueError("Unrecognized timestamp accuracy")
    sec, ms, us = (0 if v == "unspecified" else int(v, 0) for v in match.groups())
    return sec * 1000 + ms + (us + 999) // 1000


def verify(prefix, pin, ca, chain=None):
    response = prefix.with_suffix(".tsr")
    query = prefix.with_suffix(".tsq")
    args = ["-verify", "-in", response, "-CAfile", ca]
    if chain:
        args.extend(["-untrusted", chain])
    # Bind the nonce to the original query AND the signed SHA-256 to current bytes.
    ts(*args, "-queryfile", query)
    ts(*args, "-digest", pin, "-sha256")
    text = ts("-reply", "-in", response, "-text").decode(errors="replace")
    return signed_time(text), accuracy_ms(text)


def record(prefix, pin, url, ca, chain=None):
    prefix.parent.mkdir(parents=True, exist_ok=True)
    query = ts("-query", "-sha256", "-digest", pin, "-cert")
    with prefix.with_suffix(".tsq").open("xb") as out:
        out.write(query)
    reply = submit(url, query)
    with prefix.with_suffix(".tsr").open("xb") as out:
        out.write(reply)
    issued, accuracy = verify(prefix, pin, ca, chain)
    return dict(
        sha256=pin,
        signed_utc=issued.isoformat(),
        accuracy_ms=accuracy,
        response_sha256=digest(reply),
    )


def check_times(issue, quote, proof, forecast_time, quote_time, uncertainty_ms):
    if type(uncertainty_ms) is not int or uncertainty_ms < 0:
        raise ValueError("Provide a nonnegative authority clock uncertainty")
    margin = timedelta(milliseconds=uncertainty_ms)
    # Allow one full second for OpenSSL's whole-second time display.
    upper = margin + timedelta(seconds=1)
    quoted = stamp(quote["book"]["quote_utc"])
    next_ball = stamp(proof["next_ball_utc"])
    if not (
        proof["in_window"] is True
        and window(
            quote,
            proof["next_ball_utc"],
            proof["source"],
            stamp(proof["confirmed_utc"]),
        )
    ):
        raise ValueError("Not a confirmed dead-ball window")
    if forecast_time + upper < stamp(issue["issued"]) or quote_time + upper < stamp(
        quote["captured_utc"]
    ):
        raise ValueError("Signed times conflict with recorded chronology")
    if forecast_time + upper >= quoted or quote_time + upper >= next_ball:
        raise ValueError("Cannot prove commitments strictly before both deadlines")


def audit(directory, side, receipts, point, ca, chain, uncertainty_ms):
    issue, quote, quote_pin = read_quote(directory, side, point)
    proof = json.loads((side / f"{point}.window.jsonl").read_bytes())
    if proof["quote_sha256"] != quote_pin:
        raise ValueError("Window does not bind this quote")
    forecast_time, forecast_accuracy = verify(
        receipts / point / "forecast", quote["ledger_sha256"], ca, chain
    )
    quote_time, quote_accuracy = verify(
        receipts / point / "quote", quote_pin, ca, chain
    )
    if uncertainty_ms < max(forecast_accuracy or 0, quote_accuracy or 0):
        raise ValueError("Clock allowance below the authority's signed accuracy")
    check_times(issue, quote, proof, forecast_time, quote_time, uncertainty_ms)
    return dict(
        forecast_utc=forecast_time.isoformat(),
        quote_utc=quote_time.isoformat(),
        ledger_sha256=quote["ledger_sha256"],
        quote_sha256=quote_pin,
        uncertainty_ms=uncertainty_ms,
        deadlines_met=True,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ledger", type=Path, default=Path("ledger"))
    p.add_argument("--quotes", type=Path, default=Path("benchmarks"))
    p.add_argument("--root", type=Path, default=Path("receipts"))
    p.add_argument("--ca", type=Path, required=True)
    p.add_argument("--chain", type=Path)
    p.add_argument("league", choices=LEAGUES)
    p.add_argument("id")
    p.add_argument("point", choices=POINTS)
    commands = p.add_subparsers(dest="action", required=True)
    send = commands.add_parser("stamp")
    send.add_argument("kind", choices=("forecast", "quote"))
    send.add_argument("--tsa", required=True)
    commands.add_parser("audit").add_argument(
        "--uncertainty-ms", type=int, required=True
    )
    args = p.parse_args()
    directory, side, root = [
        folder(path, args.league, args.id)
        for path in (args.ledger, args.quotes, args.root)
    ]
    if args.action == "audit":
        result = audit(
            directory, side, root, args.point, args.ca, args.chain, args.uncertainty_ms
        )
    else:
        if (directory / "result.jsonl").exists() or (
            side / f"{args.point}.window.jsonl"
        ).exists():
            p.error("Checkpoint already closed")
        if args.kind == "forecast":
            if (side / f"{args.point}.jsonl").exists():
                p.error("Quote already captured")
            _, pin = read_issue(directory, args.point)
        else:
            _, _, pin = read_quote(directory, side, args.point)
        result = record(
            root / args.point / args.kind, pin, args.tsa, args.ca, args.chain
        )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
