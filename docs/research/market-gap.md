# What does the market see that we do not?

Exploratory, 22 December 2026. Not pre-specified: several ideas were tried and
the combination was chosen after seeing its parts. Nothing here is live.
Working files and data are local, in `leap-results/` (not published).

## The market knows something

One-minute Kalshi prices for IPL 2026 were matched to ESPN's per-ball time
stamps: 71 matches, 16,976 balls, compared with curve v3.

- After 6 overs of the chase: market loss .332, v3 .371, difference -.039
  [-.074, -.002]. Other checkpoints favour the market slightly, unproven.
- When they disagree, about 30% of the gap appears in v3 five overs later. It
  survives prices from two minutes earlier (.26 [.09, .45]) and skipping the
  next 12 balls (.27 [.09, .44]), so it is not only speed.
- Before the first ball the market did no better than a coin (.697).
- v3 looks timid beside the market in chases, but against winners in 2,344
  matches it needs no stretching (0.97 to 1.05).

## A false leap

A first version scored -.0144 against v3. Its "balls faced" counter was shared
across a match, so each over saw how long the batters would last. The check
that now guards this deletes everything after a random ball and requires the
inputs to be unchanged: 118 of 118 pass.

## What is left after the fix

Player ratings: one joint fit over 2.34 million balls in 14 competitions,
adjusting batters, bowlers, league seasons and phases for each other, refitted
each 1 January. Match form: recent runs and wickets, dots, boundaries, time
since a wicket. Change in winner loss against v3 at every over:

| Model | Change | Matches |
| --- | --- | ---: |
| Player ratings alone | -.0007 [-.0014, -.0000] | 1,665 |
| Average of linear players and small trees | -.0030 [-.0050, -.0011] | 1,665 |
| Lesson from 2026 market prices only, half weight | -.0030 [-.0040, -.0020] | 2,272 |
| **Both, excluding IPL 2026** | **-.0066 [-.0092, -.0040]** | 1,593 |

| Combined, by group | Change |
| --- | --- |
| SMAT | -.0168 [-.0224, -.0111] |
| PSL | -.0117 [-.0184, -.0047] |
| CPL | -.0071 [-.0133, -.0010] |
| IPL | -.0003 [-.0058, +.0049] |
| BBL | +.0023 [-.0024, +.0069] |
| Chase, overs 1-6 | -.0097 [-.0146, -.0050] |

The market lesson uses 2026 prices to score earlier seasons. Those prices do
not contain earlier results, but this is not a forecast made in time order.

## Next

1. Freeze this as v4 and test it on matches not yet played.
2. No gain in the IPL or BBL. Find out why before using it there.
3. Collect market prices beside ball times for every new match.
