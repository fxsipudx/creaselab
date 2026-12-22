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
