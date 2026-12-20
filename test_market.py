import contextlib, json, os, socket, tempfile, unittest
from unittest import mock
from market_study import quote
from market_fetch import cutoff

TICKER = "KXIPLGAME-26MAY291000RRGT-RR"
TS = 1780041600


def candle(ts, bid, ask):
    return {"end_period_ts": ts, "yes_bid": {"close": bid}, "yes_ask": {"close": ask}}


class MarketTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(contextlib.chdir(directory))
        os.mkdir("quotes")
        error = AssertionError("network use")
        self.enterContext(mock.patch.object(socket, "socket", side_effect=error))
        self.enterContext(
            mock.patch.object(socket, "create_connection", side_effect=error)
        )

    def write_quotes(self, rows):
        with open(os.path.join("quotes", TICKER + ".json"), "w") as f:
            json.dump({"ticker": TICKER, "candlesticks": rows}, f)

    def test_cutoff(self):
        self.assertEqual(TS, cutoff(TICKER))

    def test_exact_cutoff_and_later_price_not_used(self):
        self.write_quotes(
            [
                candle(TS + 60, "0.90", "0.91"),
                candle(TS, "0.44", "0.46"),
                candle(TS + 120, "0.70", "0.71"),
            ]
        )
        want = {"bid": 0.44, "ask": 0.46, "end_period_ts": float(TS)}
        self.assertEqual(want, quote(TICKER))

    def test_bad_quotes_return_none(self):
        cases = [
            [],
            [candle(TS + 60, "0.44", "0.46")],
            [candle(TS, "0.40", "0.61")],
            [candle(TS, "0.61", "0.60")],
        ]
        for rows in cases:
            with self.subTest(rows=rows):
                self.write_quotes(rows)
                self.assertIsNone(quote(TICKER))


if __name__ == "__main__":
    unittest.main()
