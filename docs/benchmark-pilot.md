# Manual benchmark pilot

Optional [feed preview and RFC 3161 receipt steps](receipts.md) run
separately from this local audit.

Operational BBL rehearsal only. Never pool pilot results into the IPL
protocol. This is not a feed adapter or an independent timestamp service.
Use a provider you are authorized to record. Agree on one provider, binary
contract, size units, maximum spread, minimum depth and fixture list **before**
collecting. Record gaps and suspensions. Never shop for a better quote.
The CLI checks only positive two-sided size and a non-crossed book, not
provider-specific liquidity or whether the market is currently open.

## Sequence

Use the [ledger instructions](../INPLAY.md) and [artifact guard](artifacts.md).
For synthetic runs keep separate temporary roots, passing `--root` to
the ledger and `--ledger` plus `--root` to the sidecar before the league.
For live operations, use the same stable fixture ID throughout.

1. At an eligible checkpoint, record when the ball settled (or innings
   ended), observe the score, and issue the ledger prediction first.
   Never backfill from an existing result or the next ball.
2. Capture the first eligible **new** quote before the next attempt,
   including a wide or no-ball. Do not wait to learn the next-ball time.
   Example input for a single team's binary contract, illustrative only:

```json
{
  "provider": "example", "market_id": "match-winner-A", "team": "A",
  "source": "provider event and scoreboard references",
  "rules": {"super_over": true, "dls": true, "no_result_void": true,
            "unresolved_tie_void": true},
  "ball_settled_utc": "2027-01-01T08:05:10Z",
  "quote_utc": "2027-01-01T08:05:15Z",
  "bid": 0.48, "ask": 0.50, "bid_size": 40, "ask_size": 35
}
```

`team` must exactly match a ledger team. Prices are probabilities in
(0,1), not decimal odds. Midpoint is (bid+ask)/2, complemented if the
contract names the chasing team. This is **not** bookmaker de-vigging,
an executable price or a fee-adjusted return. The four flags attest to
official tiebreak and DLS winners counting and undecided outcomes voiding.
Check the actual contract terms separately. Use timezone-aware UTC times.

```sh
python -S benchmark_sidecar.py bbl MATCH_ID capture first6 book.json
```

3. After observing the next delivery start, record its actual timestamp
   and source, not the time the feed reported its outcome.

```sh
python -S benchmark_sidecar.py bbl MATCH_ID confirm first6 "$NEXT_BALL_UTC" "$SOURCE"
```

4. Settle the forecast through the original ledger only after an official
   result. Then inspect the pairings:

```sh
python -S benchmark_sidecar.py bbl MATCH_ID audit
```

The required order is start <= settled <= cutoff <= issued < quote <=
local capture < next ball <= confirmation. Unsynchronized clocks or
coarse timestamps can prevent pairing. A late capture remains recorded
as outside the window. If no next ball occurs, leave the quote unconfirmed;
the underlying forecast still counts under the original ledger protocol.
Audit lists missing, unconfirmed, late or void entries and averages paired
model minus midpoint natural log loss only within this fixture. Negative
favors the model. Reconcile missing **forecasts** separately against the
schedule; the sidecar can only see issued checkpoints.

## Evidence limits

`benchmarks/LEAGUE/ID/POINT.jsonl` pins ledger bytes; `POINT.window.jsonl`
pins quote bytes. Files use exclusive creation and are ignored by Git by
default. Protect raw provider data and keep independent receipts for the
exact forecast and quote digests before play resumes. Verify receipt times
and source event times externally. Local hashes detect inconsistent edits,
not wholesale replacement, and cannot prove issuance time. No live request,
publication, independent receipt or provider settlement check is automated.
