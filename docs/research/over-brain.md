# What happens if this bowler bowls the next over?

Written before scoring. The old tool separated bowlers on runs but gave them
all nearly the same wicket chance, and ignored phase.

**Ratings.** One joint ridge fit of runs and bowler wickets on every ball since
the archives begin, in 14 competitions: batter, bowler, each by phase, with
league season, phase and innings removed. Older balls count less (half weight
after 1,000 days). Refitted each 1 January from earlier balls only.

**Data.** Every over from the third, IPL and BBL 2018-26, both innings, in full
matches. Known at the start: score, wickets, target, over, recent runs, the two
batters (a vacancy if one just fell) and the bowler who starts the over.

- S: state only. Small trees on over, innings, wickets, run rate so far,
  required rate, runs in the last two overs, balls faced, scoring level.
- B: S plus the pair's rating.
- W: B plus the bowler's rating. Runs and any bowler wicket are separate models.
  Weights on the ratings are fitted, one per phase.

Fit on earlier seasons of both leagues, score 2020-26.

**Pass, for showing a bowler's number**, tested in each league on its own:

1. Runs: squared error of W minus B, upper 95% endpoint below zero.
2. Wickets: log loss of W minus B, upper 95% endpoint below zero.
3. Honesty: when W says one bowler will cost a run more than another, the
   actual difference is between 0.6 and 1.4 runs (slope on held-out overs).

A league that fails shows runs only, or nothing.

**Plan.** If runs pass, the page may show the cheapest legal way to share the
remaining overs: four each, nobody twice in a row. It is a sum of these over
estimates, not proof that a captain should follow it. A captain sees injuries,
match-ups and conditions that the model does not.

## Result: runs pass in both leagues, wickets only in the BBL

27,846 overs from 803 matches, 2020-26.

| | IPL | BBL |
| --- | --- | --- |
| Runs, W minus B | **-.227 [-.294, -.161]** | **-.169 [-.233, -.108]** |
| Wicket log loss, W minus B | -.0002 [-.0005, +.0002] | **-.0008 [-.0012, -.0004]** |
| One run said, actual difference | 1.02 [0.86, 1.19] | 0.97 [0.75, 1.20] |
| Bowler effect on runs, 5th to 95th percentile | -1.2 to +0.3 | -0.7 to +0.4 |

So the page shows runs for both leagues. Wickets are not shown yet, even for the
BBL, where the effect passed but is small.

**Bowlers out of position**, checked afterwards. In overs 16-20, bowlers with
under 60 earlier balls there but 300 in all cost -0.06 runs against our number,
give or take 0.9 (140 overs). Captains choose when to try this, so it does not
show that anyone can bowl at the death. The page says when its plan is unusual.

**Brave calls** use the next-bowler model in NEXT_OVER.md. For 2022-26, named
bowlers given 2-5% started the over 3.4% of the time in the IPL and 3.8% in the
BBL (said 3.7% and 4.0%). The page speaks up below 7% for a bowler already used
and 5% for a new one, about once a match. The 147 IPL picks under 5% cost 9.12
runs against 8.78 expected, much like ordinary picks (9.31 against 8.84), so
brave is not shown to be better or worse.
