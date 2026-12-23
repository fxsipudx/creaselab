# The next six balls: runs and wickets together, updated after every ball

Written on 23 December 2026, before any table or model was made.

**Question.** At any moment in an innings: how many runs, and does a wicket fall, in the next six legal balls (or fewer, if
the innings ends first)? One joint answer, not two. It must move sensibly after each ball. And does what *just
happened*, beyond the score, change it?

**Table.** `leap-results/next6.pkl`: one row before every ball of the first two innings. IPL 2016-26, BBL 2018-26, full
20-over matches with no revised target. No super overs. A row knows only what the live page would know at that moment:

- **A, scoreboard:** league, innings, legal balls bowled, balls into the over, score, wickets, scoring level (par),
  runs needed and rate needed in a chase, legal balls left, runs and wickets in the last six and last 12 legal balls.
- **B, crease:** balls faced and runs of striker and partner, legal balls since the last wicket, whether a new
  batter is still to be known, whether the striker is known (after an over ends we work out who is on strike).
- **C, players:** ratings of striker and partner, runs and wickets, for the phase. The bowler's ratings and special match-ups, only
  if this over has begun. At an over's start the next bowler is not known, so the average over those who have
  bowled and have overs left. All ratings fitted on days before 1 January of that year.
- **D, what just happened:** in the last six and 12 balls: dots, boundaries, mis-hits (read from descriptions), extras.
  The striker's and the partner's last six balls: runs, dots, mis-hits. This bowler's spell today against what
  was expected. Runs so far in this over. The last ball: its runs, whether a mis-hit, whether a wicket.

Outcome: runs (all runs) and wickets (all but retired hurt or not out) in the next six legal balls, extras between
them included, and the same for the rest of this over.

**Answer.** Chances over ten boxes: runs 0-3, 4-6, 7-9, 10-14, 15 or more, each with no wicket or at least one.

**Two kinds of model,** built apart: *Direct* (from the row straight to the boxes) and *Chain* (one ball at a time, the
state moved on after each, by exact sums or simulation). Each year uses only years before. Settings from development only.

**Development, 2020-23.** Log loss over the ten boxes, equal weight to each match, whole matches drawn again.

1. Pick Direct, Chain or their plain average by log loss.
2. Ladder A, A+B, A+B+C, A+B+C+D for the one picked. A step stays only if its 90% upper endpoint is below zero.
3. *Memory check for D:* D's columns taken from another match at a like moment (same league, innings, over,
   wickets; close score and same phase of the over). If real D does not beat borrowed D, it is not about this match.
4. *Updating check:* after 1, 2, 3, 4 and 5 balls of an over, the forecast of the rest of the over against the one made
   before the over began.

**Exam, 2024-26, opened once,** by me and not by a helper. **Pass, for each league apart:** 95% upper endpoint below zero against A; and in
the tenth of moments most worried about a wicket, and the tenth most expecting 10 or more, said and happened are
within 4 points. A league that fails is not shown. These seasons were seen in other studies, so the last word is with live matches.

## Changed on 23 December, before any score was seen by the judge

After an outside review of the plan and the half-built models. Each point was checked first.

- **Mis-hits are out.** The reader that finds them learned from labels up to 2024, so a 2020 forecast would lean on later
  seasons. The scramble test cannot see that. D is now D1 (runs, dots, boundaries, extras, last ball) and D2 (this bowler's
  spell today), and each must earn its place. The full brain is A+B+C+D1+D2.
- **Free hits are in,** in block A. A wicket falls on 0.5% of them and 5.1% of other balls.
- **Two questions, two forecasts,** never compared with each other: the next six legal balls, and the rest of this over. The
  over's final total is what has been scored plus the second. The updating check uses only the rest of the over: the forecast before the
  over, with the balls already bowled taken as known, against the fresh one.
- **Fairer memory check.** The borrowed match must agree on league, innings, balls into the over, wickets, runs and wickets in the last six
  balls, and be within one over. Runs this over stay the row's own. So the borrowed numbers never contradict the scoreboard.
- **Before the exam** these are fixed and committed: both models, settings, average weight, steps kept, the scorer, and how
  many settings were tried. The development gain of the one picked is flattered by that search; the exam is not.
- 2024-26 is a held-back set for this model only. Other studies have used those seasons.
