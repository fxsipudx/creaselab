# Feed preview and external commitments

BBL operational pilot only. No effect on the official IPL protocol.
The offline test uses a temporary local signer and simulated feed; neither
is independent evidence. `python -S -m unittest test_receipts` exercises
the integration with OpenSSL 3 or 4 on PATH.

## Prepare before play

Use an authorized [Sportmonks Cricket v2](https://docs.sportmonks.com/v2/cricket-api/relationships/scoreboards)
plan that permits local storage. Configure `SPORTMONKS_API_TOKEN` in the
operator environment, not in arguments, Git or ledger inputs. Set the
provider fixture ID and league ID separately from the stable ledger ID.
Check venue timezone, competition mapping and the approved annual
[artifact and hash](artifacts.md). The example assumes Melbourne.

Choose an independent HTTPS RFC 3161 authority accepting SHA-256 requests
with nonces. Before collection, approve the endpoint, timestamp policy,
clock uncertainty and dedicated PEM trust root independently of the
response. Pin and archive the approved configuration outside the working
tree. Set `TSA`, `CA`, `CLOCK_MS` accordingly; add `--chain FILE` before
the league if an intermediate is needed. Use a conservative clock budget
including source timestamp uncertainty, never fit this after observing
the window. If bounds are unknown, do not claim verified timing.

## Workflow

The following are live operator commands, not test data. Fetching consumes
provider quota; stamping sends a digest and nonce to the chosen service.
The files themselves are not submitted. Use fresh private paths and
observe provider licensing.

```sh
python -S sportmonks_feed.py bbl "$FIXTURE" --league-id "$LEAGUE_ID" \
  --venue-zone Australia/Melbourne --artifact "$ARTIFACT" \
  --artifact-hash "$PIN" --out "feed-observations/$ID/$POINT"
```

This previews one regulation T20 checkpoint, saves the exact fixture
response, and drafts `request.json` with its hash and local receipt time.
The default maximum age for the current innings update is 10 seconds.
The feed is not an event clock: an illegal delivery at the start of a new
over can leave the legal count unchanged. Confirm the displayed teams,
score, target, allocation, checkpoint and absence of a subsequent attempt
against the live source. Never issue a stale preview. Revised conditions,
unrecognized schemas or ambiguous years require manual review. Test the
actual provider payload in preview mode before relying on it.

1. Issue via the [ledger](artifacts.md) using the reviewed request.
   Immediately timestamp the exact ledger bytes.

```sh
python -S receipts.py --ca "$CA" bbl "$ID" "$POINT" stamp forecast --tsa "$TSA"
```

2. Capture the first eligible new quote under the [pilot rules](benchmark-pilot.md).
   Timestamp it immediately. Do not replace an early or late quote to
   obtain a passing comparison.

```sh
python -S receipts.py --ca "$CA" bbl "$ID" "$POINT" stamp quote --tsa "$TSA"
```

3. Confirm next-ball time using the sidecar, then audit both commitments:

```sh
python -S receipts.py --ca "$CA" bbl "$ID" "$POINT" audit --uncertainty-ms "$CLOCK_MS"
```

4. Settle and run the sidecar score audit separately. That command does
   not filter for receipts. Count a timing-verified pair only when both
   audits pass and external event sources and contract terms check out.
   Keep missing/late receipts in the operational failure count.

## What a receipt establishes

`receipts/LEAGUE/ID/POINT/{forecast,quote}.{tsq,tsr}` stores the original
queries and responses exclusively. Preserve them with the ledger and
benchmark files. A failed POST can leave a query only; retain the failure,
do not backfill. `--ledger`, `--quotes` and `--root` override those three
roots before the league argument.

The offline audit uses [OpenSSL ts](https://docs.openssl.org/3.6/man1/openssl-ts/)
to verify the signing chain, original query including nonce, and the
current file digest. It rejects a budget below an explicit signed
accuracy and adds one second for timestamp display precision. The
forecast's upper time bound must precede the quote timestamp and the
quote's must precede the next delivery. Verification uses current
certificate validity; this is not a long-term archival validation or
revocation service.

A trusted timestamp supports existence by a deadline, not the accuracy
of a submitted scoreboard, the market's actual timestamp, the claimed
local issuance instant, or completeness of published forecasts. Keep
the original independent event sources and schedule reconciliation.
