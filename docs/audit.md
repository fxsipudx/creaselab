# Code and research audit, 22 December 2026

The live path was reviewed directly. The research scripts were read by four
assisting reviewers, who changed nothing; not every file was read line by line.
No leakage or wrong-side probability was reproduced in the files reviewed.

## Fixed

- The ledger accepted shortened innings, which v1 was never fitted on (a level
  30-ball contest read as 79% for one side). It now refuses them.
- The simple run-rate rule was never compared with v1. See
  [every ball](research/every-ball.md): v1 does not clearly beat it.

## Fix next

- **"If this bowler bowls next"** separates bowlers on runs (IPL 8.6 to 11.2
  an over) but not on wickets (.261 to .264 across 93 bowlers). Show runs only.
  It ignores phase, and refuses fixtures outside listed season windows.
- Venue names are matched as raw text in the pre-match model. An unknown ground
  is accepted, and renamed grounds lose their history.
- 54 tagged deliveries in the mixed source name a different player from the
  scorecard. Join on batter or bowler before building player pages.
- Six of 64 input hashes in `evidence/manifest.json` are out of date.

## What player pages can honestly show

Batter scoring against full and short balls repeats moderately (split-half .43
and .47). Good and short-of-good length are weak. Per-batter yorkers, full
tosses, dismissals by length and line splits are noise. Show ball counts, pull
small samples towards average, and state that tags end in 2024.

## Market

On 71 matches in 2026 the Kalshi pre-toss price did worse than a coin (.710
against .693), with an interval including zero. That shows no edge for us.

## Archive

Nothing needs deleting. Finished studies import each other and CI runs their
tests, so they should move as groups after shared helpers are extracted.

## Saved live scores, 22 December 2026

Nine six-over checkpoints from two BBL matches were compared with the ball list. Two were
saved with a score that was not the score at the end of the over:

| Match | Checkpoint | Saved | True |
| --- | --- | --- | --- |
| 1545506 | first6 | 95/1 | 100/1 |
| 1545505 | chase10 | 85/4 | 87/4 |

In 1545506 the scoreboard ticked over to 6.0 overs before adding the last boundary. The
chase10 score was also behind, but its polls were not kept. **The saved files are left as
they were. Leave these two out of any score.** The recorder now saves a checkpoint only if
the ball list agrees, which also stops a wide in the next over from getting in. From
22 December 2026 the same check covers the target at the innings break, the ball list is put in
order first, a late ball list is asked for again, and a checkpoint that still cannot be saved
is written to `missed.jsonl` with the match, so gaps can be counted.
