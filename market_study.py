import json
import os
from collections import Counter
from datetime import datetime, timezone

from market_fetch import cutoff, TICKER_RE
from metrics import evaluate


def quote(ticker):
    try:
        with open(f"quotes/{ticker}.json") as f:
            data = json.load(f)
        if data["ticker"] != ticker:
            raise ValueError("Mismatched ticker")
        end = int(cutoff(ticker))
        matches = [c for c in data["candlesticks"] if c["end_period_ts"] == end]
        if len(matches) != 1:
            return None
        c = matches[0]
        bid = float(c["yes_bid"]["close"])
        ask = float(c["yes_ask"]["close"])
    except (OSError, KeyError, TypeError, ValueError):
        return None
    if not 0 < bid <= ask < 1 or ask - bid > 0.10 + 1e-12:
        return None
    return {"bid": bid, "ask": ask, "end_period_ts": end}


def main():
    with open("kalshi_ipl.json") as f:
        markets = json.load(f)["markets"]
    events = {}
    for m in markets:
        if TICKER_RE.fullmatch(m["ticker"]):
            events.setdefault(m["event_ticker"], {})[m["yes_sub_title"]] = m["ticker"]
    by_key = {}
    for teams in events.values():
        if len(teams) == 2:
            ts = int(cutoff(next(iter(teams.values()))))
            day = datetime.fromtimestamp(ts, timezone.utc).date().isoformat()
            by_key.setdefault((day, frozenset(teams)), []).append(teams)
    with open("strength-results/predictions.json") as f:
        rows = [r for r in json.load(f) if r["date"].startswith("2026")]
    counts = Counter((r["date"], frozenset(r["teams"])) for r in rows)
    matched, excluded = [], []
    for row in rows:
        key = (row["date"], frozenset(row["teams"]))
        matches = by_key.get(key, [])
        if counts[key] > 1 or len(matches) > 1:
            reason = "duplicate"
        elif not matches:
            reason = "missing_event"
        else:
            reason = None
            tickers = [matches[0][team] for team in row["teams"]]
            quotes = [quote(t) for t in tickers]
            if any(q is None for q in quotes):
                reason = "missing_quote"
        if reason:
            excluded.append({**row, "reason": reason})
            continue
        midpoints = [(q["bid"] + q["ask"]) / 2 for q in quotes]
        probs = {**row["probs"], "market": midpoints[0] / sum(midpoints)}
        matched.append({**row, "probs": probs, "quotes": quotes, "tickers": tickers})
    os.makedirs("market-results", exist_ok=False)
    outputs = (
        ("matched.json", matched),
        ("excluded.json", excluded),
        ("metrics.json", evaluate(matched)),
    )
    for name, data in outputs:
        with open(os.path.join("market-results", name), "x") as f:
            json.dump(data, f, indent=2)


if __name__ == "__main__":
    main()