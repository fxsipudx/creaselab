import json, os, re, time, urllib.request
from datetime import datetime, timezone

BASE = "https://api.elections.kalshi.com/trade-api/v2/historical/markets"
TICKER_RE = re.compile(r"KXIPLGAME-26[A-Z]{3}[0-9]{2}[A-Z0-9]+-[A-Z0-9]+")


def get_json(url):
    for attempt in range(3):
        time.sleep(0.21)
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1 + attempt)


def cutoff(ticker):
    d = datetime.strptime(ticker.split("-")[1][:7], "%y%b%d")
    return int(d.replace(hour=8, tzinfo=timezone.utc).timestamp())


def write_x(path, data):
    text = json.dumps(data, separators=(",", ":"))
    with open(path, "x", encoding="utf-8") as f:
        f.write(text)


def load_markets():
    if not os.path.exists("kalshi_ipl.json"):
        data = get_json(BASE + "?series_ticker=KXIPLGAME&limit=1000")
        write_x("kalshi_ipl.json", data)
        return data
    with open("kalshi_ipl.json", encoding="utf-8") as f:
        return json.load(f)


def main():
    data = load_markets()
    if data.get("cursor"):
        raise RuntimeError("refusing nonempty cursor")
    os.makedirs("quotes", exist_ok=True)
    for m in data.get("markets", []):
        ticker = m.get("ticker", "")
        if not TICKER_RE.fullmatch(ticker):
            continue
        path = os.path.join("quotes", ticker + ".json")
        if os.path.exists(path):
            continue
        end = cutoff(ticker)
        url = "%s/%s/candlesticks?start_ts=%d&end_ts=%d&period_interval=60" % (
            BASE,
            ticker,
            end - 3600,
            end,
        )
        out = get_json(url)
        if out.get("ticker") != ticker:
            raise RuntimeError("response ticker mismatch: " + ticker)
        try:
            write_x(path, out)
        except FileExistsError:
            pass


if __name__ == "__main__":
    main()
