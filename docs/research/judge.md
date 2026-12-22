# Do things go better when captains do what the brain wants?

Written 22 December 2026, before this test was run. IPL, overs 7-20, bowlers
already used, 2010-26.

**Why.** Every tactical number so far is the brain marking its own work. The
simulator would inherit that. This uses what happened.

**Idea.** The captain model says how likely each bowler was (honest: 3.5% said,
3.0% happened). For each option the brain gives a price. Take the price of the man
who bowled minus the average price of the options, weighted by how likely each
was. Among captains facing the same choice, that difference is close to luck, as
in a lottery whose odds we know. Then ask how much of it shows in the result.

**Slope.** 1 means a run promised is a run delivered. 0 means the brain is useless.

- *Primary:* next over, runs conceded minus 5.5 per bowler's wicket, against the
  price of that over with the same 5.5. Ratings from before each season.
  **Pass:** 95% interval above 0 and slope between 0.5 and 1.5.
- *Planning:* rest of the innings, same measure, against the full plan's price.
  Does looking ahead explain it better than the next-over price alone?
- *Size:* slope times how much captains gave up.

The situation (over, score, wickets, target, scoring level) is removed first with
trees fitted on other seasons. Intervals resample whole matches.

**Cannot rule out:** a captain who knows something we do not, such as an injury or
a bowler in rhythm. A second check adds the bowler's figures today and quota.
**Not clean:** the brain's few blending weights were fitted on 2018-26. A version
using raw pre-season ratings only, with no fitted weights, is reported beside it.

## Result, 22 December 2026: primary passes, planning unproven

23,787 choices, 1,095 matches. Slope, 95% interval.

| Test | Slope |
| --- | --- |
| **Next over, primary** | **1.05 [0.84, 1.23]** |
| Raw pre-season ratings, no fitted weights | 0.75 [0.58, 0.91] |
| 2010-17, outside the seasons that fitted the weights | 1.06 [0.73, 1.39] |
| 2024-26 | 1.07 [0.67, 1.45] |
| Overs 16-20 | 1.37 [0.94, 1.81] |
| Added after: allowing for who is batting and how set | 1.05 [0.84, 1.21] |
| Added after: the over before the choice (should be 0) | 0.00 [-0.18, 0.21] |
| Bowlers drawn at random from the captain odds (should be 0) | -0.01, sd 0.11 |
| Added after: wickets per promised run | 0.00 [-0.02, 0.02] |
| Added after: win-chance points per promised run | 1.12 [0.87, 1.37] |
| **Rest of innings, full plan** | **0.89 [-0.38, 2.29]** |
| Rest of innings, plan beside next-over price | -0.94 [-2.52, 0.75] |

- The gain is in runs. No wicket gain was seen.
- Looking ahead has not been shown to add anything. The test is too weak to say it does not.
- Captains gave up 0.20 promised runs an over on the plan measure, about 2.2 an innings.
- The best option leads the second by a median of 0.31 runs, and by over 1 run 9% of the time.
- Not covered: overs 1-6, a bowler's first over, batting, selection, Impact Player.
- Hidden reasons for a choice remain possible. These seasons have been studied before.

# Part 2. Does the next batter the simulator wants do better?

Written before any batting result was seen. IPL, 2012-23. Seasons 2024-26 are
opened once afterwards, whatever this says, with nothing changed.

**Price.** `futures.py`, trained on earlier seasons, plays on from the wicket with
each waiting batter sent in: real strike, target, balls, partner and bowler.
Odds of each batter come from the choice model fitted without that season. A man
first named on the very ball he appears (a substitute) is removed.

- *Primary:* team runs minus 5.5 a wicket over the next 12 legal balls, against
  the simulator's price for the same 12 balls. **Pass:** 95% interval above 0 and
  slope from 0.5 to 1.5.
- *Chases:* did they win, against the simulated win chance. Two independent halves
  of the simulations are used, so simulation noise does not shrink the slope.
- *Fake check:* the 12 balls before the wicket. Should be 0.

Intervals allow for matches being the unit. A captain's hidden reasons stay possible.

## Result, 2012-23: fails

7,635 wickets, 755 matches. 161 substitutes first named on arrival were removed
(all seasons).

| Test | Slope |
| --- | --- |
| **Next 12 balls, primary** | **0.75 [-0.25, 1.75]** |
| Fake check, 12 balls before (should be 0) | 0.85 [0.16, 1.54] |
| Chases won, two noise-free readings | 2.54 [-4.93, 10.01], 4.73 [-2.45, 11.92] |

- The interval includes zero, so there is no advice to give yet.
- The fake check also fails. Captains choose differently when an innings is going
  well, and the odds model does not see that. Even a positive slope could not be trusted.
- The test is weak because options are close: the best man leads the second by a
  median 0.13 runs over 12 balls. This does not show batting order is unimportant.
- The chase-only slope was 1.58 [0.17, 2.99], one of four subgroups. Not a finding.
- The simulator itself has not taken its own exam (futures.md).

**2024-26, opened once:** 2,086 wickets, 211 matches. Slope 1.34 [-0.29, 2.97],
also not a pass. Fake check 0.83 [-0.52, 2.18]. Chases: uninformative. One thing
differed from 2012-23: the situation model used three folds, not four, because
there are only three seasons.

# Part 3. Bowling, all 20 overs, every bowler in the side

Written before any of these results were seen. IPL 2010-26.

Options are everyone in the side with six or more past T20 overs or an over today,
under four overs, who did not bowl the last one. This includes bowlers not used
yet, which part 1 left out. Substitutes count only from the over after they first
appear. A new odds model covers all 20 overs, fitted without the season it is used on.

- *Primary A:* overs 1-6. *Primary B:* overs 7-20. Next-over price against runs
  minus 5.5 a bowler's wicket, as in part 1. **Pass:** 95% interval above 0, slope
  0.5 to 1.5, and the fake check (the over before) includes 0.
- *Runs and wickets apart:* bowler runs against the runs part of the price, bowler
  wickets against the wicket part, fitted together. A wicket slope whose interval
  is above 0 means the brain does find wicket-takers.
- *Honesty of the odds:* said against happened, by phase.

# Part 4. Is it worth saving a bowler?

Written before it was run, after part 3. A plan only helps if a bowler's edge
depends on the phase. Split each bowler's price (no match-up, no form) into his
average over the three phases and what is special to this phase.

- **Pass:** the phase-special slope has a 95% interval above 0.
- *Size:* for every innings that lasted 20 overs, the cheapest legal split of overs
  among the side's own bowlers (four each, at most three in overs 1-6 and three in
  16-20) against what the captain did, by the same prices. This is a promise, not a
  result, and assumes no fitness limits.

## Result, part 3: both primaries pass

42,133 choices. Slope [95%], then the fake check.

| Overs | Slope | Over before |
| --- | --- | --- |
| **1-6** | **0.82 [0.56, 1.07]** | -0.15 [-0.35, 0.05] |
| **7-20** | **0.93 [0.76, 1.09]** | 0.05 [-0.11, 0.20] |
| 16-20 | 1.27 [0.84, 1.70] | 0.02 [-0.37, 0.41] |
| 2024-26, all overs | 1.16 [0.84, 1.48] | 0.23 [-0.05, 0.52] |

Apart: runs 0.96 [0.85, 1.07], **wickets 1.08 [0.46, 1.71]**. Part 1's "no wicket
gain" came from asking about runs and wickets together and is withdrawn. This
supports gaps between bowlers, not the absolute wicket % on the page.

## Result, part 4: fails

| | A bowler's average | Special to the phase |
| --- | --- | --- |
| All overs | 0.99 [0.82, 1.15] | **0.47 [-0.15, 1.08]** |

Who bowls is proven. A bowler being specially suited to a phase is not. The best
split promises 3.1 runs an innings, 1.5 of it from timing alone, which is the
unproven part. The fake check for the average was -0.15 [-0.29, -0.00], small and
the opposite sign, so not a cause of the pass.

**Lead, seen afterwards:** the average counts for 1.48 [1.01, 1.95] at the death
and 0.72 [0.48, 0.96] in overs 7-15. If that holds on new matches, good bowlers
should be saved because the death magnifies everyone's quality, not because some
are specialists.

# Part 5. Four ideas about what batting was missing

Written 22 December 2026, before any of these results were seen. All 14 competitions,
men's full 20-over matches with no rain rule, 2012-23. Seasons 2024-26 are opened once,
only for ideas that pass, with nothing changed. (IPL 2024-26 was already opened for
part 2, so it is not fully fresh.) Ratings from before 1 January each season. A net run
is a run minus 5.5 for a dismissal. Intervals resample or cluster by match.

**Idea 1, intent.** IPL and BBL balls with commentary facts (2015 on). At a batter's
10th ball: does his share of attacking shots and of balls not controlled so far improve
the forecast of his next 10 own balls, beyond runs so far, rating and situation?
Trained on other seasons. *Pass:* squared error on net runs falls, 95% interval below 0.
Runs and dismissals are shown apart.

**Idea 2, his own balls.** At each wicket, edge = rating of the man sent in minus the
average over those waiting, weighted by the odds of each. Score his own first 12 balls.
*Pass:* slope 0.5 to 1.5, 95% interval above 0, and his partner's balls in the same
spell (which he should not change) include 0. The old team measure is shown beside it.

**Idea 3, flow.** Add recent runs and wickets, score against par and the required rate
to the odds of who comes in. *Pass:* the odds improve on seasons left out, and the fake
check on the 12 balls before the wicket goes from failing to including 0. Also rerun
part 2's simulator prices with the new odds.

**Idea 4, early or late.** The order is mostly planned, so when the wicket falls is
close to luck. Three traits, each learned only from earlier seasons, judged on the next:
(a) specially suited to a phase; (b) quick or slow to settle, first 10 balls against
later ones; (c) a personal gain or loss from coming in later. *Pass, each:* 98.3%
interval above 0 (three tries). Also shown for planned arrivals only, where the man sent
in was the most likely one.

## Results, part 5, 2012-23

63,646 arrivals (7,662 in the IPL), 1.19M balls faced.

| Idea | Main result | Verdict |
| --- | --- | --- |
| 1 intent | squared error on net runs -.0007 [-.0028, .0014] | **Fails** |
| 2 his own balls | slope 0.41 [0.34, 0.49]; IPL 0.50 [0.29, 0.72] | **Fails**: real, but under 0.5 |
| 3 flow | log loss -.0110 [-.0123, -.0096]; fake check 0.17 [0.07, 0.27] to -0.04 [-0.14, 0.06] | **Passes** |
| 4a suited to a phase | 0.83 [0.64, 1.01]; planned 0.87 [0.57, 1.16] | **Passes** |
| 4b settling speed | 1.34 [0.90, 1.79]; planned 1.30 [0.59, 2.02] | **Passes** |
| 4c personal gain from coming late | 1.12 [-0.40, 2.63] | **Fails** |

- Idea 1: runs and dismissals each improve on their own (-.0024 and -.00004, both
  intervals below 0). Each extra mis-hit in the first 10 balls adds 0.5 points a ball of
  dismissal risk, but the runs rise too, so the net does not move.
- Idea 2: the partner check includes 0 over all leagues (-0.06 [-0.16, 0.04]) but not in
  the IPL (0.31 [0.06, 0.57]). The team measure was 0.24 [0.10, 0.39].
- Part 2's simulator prices with flow in the odds: 0.60 [-0.40, 1.60]. Still no pass, but
  its fake check goes from 0.84 [0.20, 1.49] to 0.31 [-0.34, 0.96].
- Tougher check added after seeing 4b: beside average rating, phase suit, past level and
  the trait itself, settling speed keeps 0.88 [0.44, 1.33].

**Opening 2024-26, once:** ideas 3, 4a and 4b only. 4b is judged on the tougher check.
Planned arrivals there use usual position, as the odds file stops at 2023.

## 2024-26, opened once

36,590 arrivals (2,101 in the IPL).

| Idea | Result | Verdict |
| --- | --- | --- |
| 3 flow | log loss -.0075 [-.0095, -.0054]; 12 balls before 0.18 [0.06, 0.29] to -0.03 [-0.15, 0.09] | **Holds as written** |
| 4a suited to a phase | 0.62 [0.38, 0.85]; planned 0.69 [0.34, 1.05] | **Holds** |
| 4b settling, tougher check | 0.71 [-0.36, 1.78] | **Not confirmed** |

- Flow is not a full cure: balls 13-36 before the wicket still show 0.33 [0.17, 0.49]
  over all leagues. Some hidden reason for choices remains.
- Phase suit at the death alone: 0.85 [0.39, 1.31] in 2012-23, 0.44 [-0.12, 1.00] in
  2024-26. The pooled result holds; the death on its own is not settled.
- Settling speed passed the easier version, 1.33 [0.27, 2.38]. The gaps are tiny for IPL
  batters (sd 0.16 net runs over 10 balls), so it would matter little even if true.
- These show who bats better when. They do not show that a changed order wins more.

# Part 6. The rebuilt batting brain

Written 22 December 2026, before any of these results were seen.

**Brain.** A batter's effect on runs and on dismissals a ball is `a` times his average
rating plus `c` times what is special to the phase. `a` and `c` come only from earlier
seasons, from what happened when captains chose (own first 12 balls, odds with flow).
The rest of the innings is then played out with each waiting man sent in now and the
others in their usual order: real strike, balls left, partner, a new man's slow start.
The price is expected runs by the end.

- *Primary A, who suits this moment:* own first 12 balls, slope on the new edge.
  **Pass:** 95% interval above 0 and slope 0.5 to 1.5.
- *Primary B, who should come in:* first innings, the team's runs from here to the end
  against the promised runs. **Pass:** the same, and both fake checks (12 balls before
  the wicket, 13-36 before) include 0.
- *Beside them:* chases won per promised run, IPL alone, without T20 internationals,
  partner's balls, the site's old weights put through the same play-out, and the size of
  the choice.

Judged on 2015-23. Then 2024-26 once, whatever happens, with nothing changed. Those
seasons were already used for parts 2 and 5, so they are a second look, not fresh. In
that run the odds are fitted leaving out groups of seasons, as in part 1.

**The site may say "should" only if B passes on both. It may say who suits the moment if
A passes on both.** Fresh proof can only come from matches from now on.

## Results, part 6

| | 2015-23 | 2024-26 | Verdict |
| --- | --- | --- | --- |
| **A, who suits this moment** | 0.88 [0.71, 1.06] | 0.79 [0.61, 0.98] | **Passes both** |
| A, IPL only | 0.99 [0.45, 1.53] | 1.11 [0.49, 1.74] | |
| A, the site's old weights | 0.57 [0.46, 0.69] | 0.54 [0.40, 0.68] | |
| **B, who should come in** | 0.77 [-1.02, 2.56] | -0.13 [-1.96, 1.70] | **Fails both** |
| Chases, win points per promised run | 2.30 [-0.17, 4.77] | 1.97 [-0.43, 4.36] | not a finding |

- Learned weights for 2026: average rating 0.52 for runs and 0.53 for dismissals, phase
  suit 0.98 and 1.25. An average rating counts for about half; phase suit counts in full.
- The choice is small. The best man leads the second by a median 0.10 to 0.14 runs an
  innings, and by over 1 run about 1% of the time. Captains give up 0.23 to 0.28 promised
  runs a wicket. That is why B cannot be settled: the promised gaps are tiny beside the
  noise of an innings. It is not evidence that batting order never matters.
- B's fake check on balls 13-36 before the wicket also fails in 2024-26, 0.55 [0.09, 1.01].

**So the site may say who suits the moment. It must not say who should come in.**
The site uses the 2026 weights exactly as judged.

# Part 7. A bowling planner that uses only real bowlers

Written 22 December 2026, before any of these results were seen. IPL 2010-26, overs 7-20.

**Change.** The old plan could give any number of overs to a made-up "someone new" and
never named the team's unused bowlers. Now the choices are the men on the team sheet with
a bowling record. Nobody is planned for more than he usually bowls: the second-highest
number of overs in his last 15 T20s in the side (known before the match), or one more
than he has bowled today if he is already past that. If no legal plan fits, those limits
are lifted, and only then is an unknown bowler allowed.

- *Legal:* every plan is legal and has no made-up bowler when the sheet can fill the overs.
- *Plan price:* the rest of the innings against the plan's price, as in part 1. **Pass:**
  95% interval above 0, slope 0.5 to 1.5, and the over before the choice includes 0.
- *Chance of each new man:* the site's chance of "someone new" is shared among the unused
  men, by usual overs a match alone or also by how often he bowls near this over.
  Chosen on 2010-23, and must beat equal shares on 2024-26.
- *Wicket %:* said against happened, by phase and by fifths. The column stays only if
  every phase is within 3 points and the fifths rise in order. (The levels were set on
  2018-26, so 2010-17 is the outside check.)

**What the page may say.** "Best" only if the plan price passes. Otherwise the list is in
order of the proven number, this over, and the plan is marked as not proven.

## Results, part 7

| | Result | Verdict |
| --- | --- | --- |
| Legal | 29,202 plans, 0 illegal, 25 needed an unknown bowler | **Passes** |
| **This over**, runs and wickets | 0.92 [0.75, 1.09]; 2024-26 1.10 [0.72, 1.47] | Holds again |
| **Plan price**, rest of innings | 0.70 [-0.58, 1.98]; over before 0.31 [0.04, 0.58] | **Fails** |
| Chance of each new man | log loss 0.729 against 1.297 for equal shares, 2024-26 | **Passes** |
| Wicket % | phases within 3 points; fifths out of order in 2018-26 | **Fails** |

- A scoring mistake was fixed after the first run. It dropped every choice with an option
  the planner ignores, 64% of them. The table compares the men it does consider, 28,758
  choices. The first run said 1.47 [-0.69, 3.63], also a fail. The captain used a man the
  planner ignores 405 times.
- New men share the chance by usual overs a match plus 0.05. Habit by over did not help.

**So the page ranks bowlers by this over, calls the plan a guess, says nothing is "best",
and drops the wicket %.**

**Seen afterwards, and used.** A man not bowled yet costs more than his price, given equal
prices: 0.24 runs [0.01, 0.47] for regulars and 0.73 [0.27, 1.20] for men who average
under 1.5 overs a match. The page adds these. They were found on the same data, so they
need new matches to confirm. In the plan they are charged on all his overs, which is cautious.

**Correction, after a second outside review.** The planner turned to an unknown bowler
when any one starting choice led nowhere, even if another gave a legal plan with real men.
Fixed in `judge/planner.js` and checked against trying every plan. Of the 25 plans above, 4
did not need an unknown bowler, so the figure is 21. The plan price is now 0.74
[-0.54, 2.02], still a fail. The plan has been taken off the site.

**What these results are.** Comparisons of past choices, not a trial. A captain may know
something that is not in the data, and the fake checks catch only some of that. "Passes"
means backed by past matches. The scripts are in `judge/`. This file was written section by
section before scoring, but it was not committed at the time, so git cannot show that.

# Part 8. Overs 1-6 on the page, and the Big Bash

Written 22 December 2026, before any of these results were seen. Part 3 passed overs 1-6
on the IPL only. The page also shows the Big Bash, where the bowling brain has never been
judged, not even in overs 7-20.

**New odds for overs 1-6.** Every man on the team sheet who may legally bowl, one model
per league: how often he bowls near this over (last 40 overs in any T20), how much he
bowls, his rating, and what he has bowled today. Each season is scored by a model
fitted without it.

- *Odds, each league:* **pass** if log loss beats "habit alone" with a 95% interval below
  0, and said is within 3 points of happened in every band (0-2, 2-5, 5-15, 15-40,
  40-100%) with 100 or more cases.
- *Brain, overs 1-6, each league:* part 3's test with these odds. **Pass:** slope 95%
  interval above 0, slope 0.5 to 1.5, over before includes 0.
- *Brain, Big Bash overs 7-20:* the same rule, with the site's next-bowler odds fitted
  the same way as part 3 (part 3's inputs, Big Bash only).
- *Shown beside:* 2024-26, over 1 alone, and the cost of a man not used yet.

**What the page may do.** A league gets overs 1-6 only if its odds and its brain both
pass. The extra charge for unused men is not added in overs 1-6, because the price that
is being tested does not have it. If Big Bash overs 7-20 fails, its "This over" numbers
come off the page.

The brain's eight weights were fitted on overs since 2018 from both leagues, so 2012-17 is
the clean check for the Big Bash. It is shown beside the main number.

## Results, part 8

| | IPL | Big Bash |
| --- | --- | --- |
| Odds, overs 1-6, log loss against habit alone | 1.171 against 1.527, **passes** | 1.402 against 1.735, **passes** |
| **Brain, overs 1-6** | 0.84 [0.59, 1.10], **passes** | 0.46 [0.08, 0.84], **fails**: under 0.5 |
| Over before | -0.07 [-0.28, 0.13] | -0.08 [-0.39, 0.23] |
| 2024-26 | 1.10 [0.34, 1.85] | 0.59 [-0.41, 1.58] |
| **Brain, overs 7-20** | part 3 | 0.89 [0.67, 1.12], **passes** |
| Over before | part 3 | 0.201 [-0.004, 0.407], only just |

- Said is within 3 points of happened in every band in both leagues. Over 1 alone is
  rougher: the IPL's 15-40% band said 26% and 20% happened.
- Big Bash overs 7-20 in 2012-17, before the brain's weights were fitted: 0.92 [0.48,
  1.37], over before -0.17 [-0.58, 0.23]. In 2018-23 the over before does not include 0,
  0.26 [0.02, 0.51], so some hidden reason for choices may remain there.
- The Big Bash early slope is above 0, so the brain points the right way but its gaps
  are about twice too big. Halving them now would be fitting to the answer.

**So the IPL gets overs 1-6. The Big Bash stays at overs 7-20.**

**The charge for unused men is dropped.** Part 7 found it on the IPL and said it needed
new matches. Big Bash overs 7-20, checked after the results above: regulars 0.04 [-0.26,
0.34] where the page added 0.24, and part-timers -0.21 [-0.79, 0.37] where it added 0.73.
The first is undecided and the second is ruled out there. The price with the charge was
never what passed, so the page now uses the price alone in every over.

# Part 9. The Impact Player

Written 22 December 2026, after looking at eight 2026 matches and before the test sample.

**Finding.** ESPN's match notes list each team's five options and, after the swap, who came
in, who went off and when. The page can read this, so it does not have to guess.

**Reader.** `website/js/impact.js` turns a match summary into, for each team: the options,
who came in, who went off. Names are matched to the team sheet, and a name that fits no
one, or more than one man, counts as not known.

- *Sample:* every third IPL match from 2023 to 2026, plus those eight, against Cricsheet.
- **Pass:** of the swaps it reads, at least 99% have both men right. *Shown beside:* how
  many real swaps it reads at all.
- If it passes, a man who went off leaves the bowling and batting lists, and the friend
  may name unused men again. Where nothing is read, everything stays as it is now: a
  warning, and no unused men named.
- *Limit:* these notes were read after the matches. How soon they appear live is unknown.

**After the first sample.** The first reader got 121 of 121 right but read only 121 of 203
swaps, because the notes have typos (87 of 107 in 2025-26). It now also accepts "Player Sub" or "Sub"
without "Impact", and a missing "innings" or "ov". As those matches have now been seen, the
new reader is judged on the next third of matches, not looked at before.

## Results, part 9

| Matches not looked at before | Real swaps | Read | Both men right |
| --- | --- | --- | --- |
| 2023 (notes had another form) | 46 | 0 | |
| 2024 | 44 | 32 | 32 |
| 2025 | 45 | 42 | 42 |
| 2026 | 46 | 41 | 41 |

**Passes:** 115 of 115. Cricsheet also lists one concussion substitute as an Impact Player
(match 1426292); ESPN's note names the real one, so it is left out of the table. In 2025-26
the reader sees 83 of 91 swaps, 91%. One match had no team sheet and is not counted.

**The rule, as played, 2023-26, 556 swaps.** 396 came at the start of an innings or an
over, 155 after a wicket and 5 at another point. Over 130 came after over 14, so the
14-over limit some guides give is not an IPL rule. No man who went off came back.
Fielding sides brought on a man who bowled at once 0 times in a first innings; in a
second, 24 of 217 first overs, 4 of 249 in overs 2-6 and 11 of 123 later, while the swap
was still to be made. The page gives that share to "Anyone else". It is a count, not a
tested forecast.

# Part 10. The Impact Player picker

Written 22 December 2026, before any of these results were seen.

**Problem.** There are about 550 real swaps. With innings varying by 28 runs and a swap
promising a few, they cannot settle whether a pick was right. But a swap trades one kind
of player for another, and sides do that whenever the eleven changes between matches.

**What a man is worth.** From what is known before 1 January and before the match:
- *Batting:* for each place in the order (by usual position), the usual balls faced in
  each phase, times his net runs a ball with the batting brain's weights (part 6).
- *Bowling:* the side's 20 overs shared by usual overs a match, four at most, times his
  price an over (part 3), averaged over the phases.
- One multiplier for batting and one for bowling, fitted on 2010-17 and then frozen.

**Test 1, does a changed eleven change the runs?** All men's T20 archives, first innings,
full matches, no Impact Players. Runs against the promised batting of one side and bowling
of the other, *within* each team's own season, so only changes of eleven count. Judged on
2018-26. **Pass, each of batting and bowling:** slope 0.5 to 1.5 and 95% interval above 0.
Both are needed, because a swap compares the two.

**Test 2, real swaps.** Promised gain against what happened in the rest of the match, 2023-26.
Expected to be too noisy to decide. Shown, whatever it says.

**Test 3, who captains bring on.** Among the five named at the toss, 2025-26, where ESPN
lists them. Each match scored by a model fitted without it. **Pass:** log loss beats equal
shares with a 95% interval below 0, and said is within 5 points of happened in each third.

**What the page may do.** If test 1 passes: list the five with the runs each should add,
now and at the innings break, called an estimate and not a proven call. If test 3 passes:
show how often captains would pick each. If neither passes, nothing is added.

The saved ratings start in 2012, so the multipliers are fitted on 2012-17, not 2010-17.

## Results, part 10

**Test 1 fails.** 8,566 first innings, 6,812 judged. Multipliers from 2012-17: batting 1.11
(se 0.79), bowling 0.28 (se 0.73).

| Within a side's own season, 2018-26 | Slope | Promised change, typical |
| --- | --- | --- |
| Batting | 0.58 [-0.13, 1.28] | 1.4 runs |
| Bowling | 2.10 [-0.59, 4.79] | 0.3 runs |

- Not a coding fault: between sides in the same league and year, before the multipliers,
  the same worths give 2.64 [2.46, 2.82] and 1.97 [1.72, 2.22]. Strong sides are strong.
- Changes of eleven are simply too small beside the noise. This is "not shown", not
  "shown to be nothing".
- **Test 2 was not run.** Test 1 had already decided the page, and 550 swaps could not
  have changed that.

**Test 3 passes.** 233 choices, IPL 2025-26, of 246 lists read (12 never used it, 1 brought on a man
not on the list).

| | Log loss (equal shares 1.609) | First choice right | Top two |
| --- | --- | --- | --- |
| **Left-out matches, judged** | 0.975, gap -0.635 [-0.740, -0.523] | 61% | 82% |
| 2025 predicts 2026 | 1.217 | 49% | 73% |
| Data a month old | 1.104 | 57% | 76% |

Thirds, said and happened: 2 and 3%, 10 and 9%, 48 and 49%. Trained on 2025 alone it is
too sure: when it said over 50% it averaged 73% and was right 60%. Weakest for a side
batting first that swaps during its own innings: 39% right of 33. In the first two weeks
of a season with month-old data: 52% right of 63 (all seen afterwards).

**When sides swap, 2023-26.** Batting first (288): 25% in their own innings, 57% at the
break, 18% later. Bowling first (265): 31% in the first innings, 27% at the break, 42% later.

**So the page shows who captains would bring on, and when they usually do. It does not
say who they should.**

**Reader, corrected.** The last 45 matches of 2025-26 held one ESPN note with the two men
the wrong way round (1529270). A man who comes on must be one of the five, so the reader
now turns such a note round. Over all 193 matches with a sheet: 329 of 329 right, and 260
of 280 swaps read in 2025-26.

# Part 8 again, with the right players

Written 22 December 2026, before the rerun. An outside review found that the overs 1-6
builder stopped reading each innings at over 6, so swaps made later in the first innings
never reached the second. 367 of 1,637 second-innings IPL choices since 2023 offered a man
who had gone off, in 65 matches, and 23 overs by men who had come on were lost. Checked and
true. A swap made just before an over was also applied only after it, which the review
did not mention.

Both are fixed. **Same rules as part 8.** If the IPL fails now, overs 1-6 come off the page.
The overs 7-20 test (part 3) had only the second fault, so it is rerun too, by its own rules.
Shown beside: odds for each season from a model fitted on earlier seasons only.

## Results, part 8 again

| | IPL | Big Bash |
| --- | --- | --- |
| Odds, log loss against habit alone | 1.175 against 1.527, **passes** | 1.401 against 1.734, **passes** |
| The same, earlier seasons only | 1.175 against 1.519 | 1.398 against 1.723 |
| Top man, earlier seasons only: said, happened | 54%, 56% | 47%, 46% |
| **Brain, overs 1-6** | 0.83 [0.57, 1.09], **passes** | 0.48 [0.10, 0.85], **fails**: under 0.5 |
| Over before | -0.08 [-0.29, 0.13] | -0.08 [-0.39, 0.23] |
| Brain, overs 7-20 | 0.93 [0.76, 1.09], **passes** | 0.90 [0.67, 1.13], **passes** |

Nothing changes on the page. No choice now offers a man who has gone off, and none is lost.
The old inputs are kept in `leap-results/fun/opt/before-fix/`. Still not strictly forward:
the brain's eight weights, fitted on 2018 on. The years before that score 0.98 [0.63, 1.33].

# Part 10 again: the picker

Written 22 December 2026. The 2025 to 2026 numbers for the old model were already known
(says 63%, right 49%), and so was the simple model's score. The rules below were not.

- *Names.* Three of 233 men who came on had another man's record. Names are now matched to
  ESPN's full names, and a doubtful match counts as not known. **Pass:** no wrong man among
  those who came on.
- *Which model.* Simple (role and place on the list) or full. Trained on 2025, judged on
  2026, with player data a month old, as the site would have. **The simple one is used
  unless the full one beats it with a 95% interval below 0.**
- *Honest numbers.* One softening number, fitted inside 2025 on matches left out.
  **Percentages are shown only if**, on 2026, the top man's said and happened differ by 5
  points or less. Otherwise the page gives the order in words, without percentages.

## Results, part 10 again

- **Names pass.** 233 men came on: 223 right, 10 not known, 0 wrong. The first version of
  the new matcher still had one wrong (Musheer Khan as M Shahrukh Khan), so the rule on
  initials was tightened after seeing it.
- **The simple model is used.** Full minus simple -0.043 [-0.119, 0.027]: not clearly better.
- **Percentages fail.** 123 choices in 2026, simple model, month-old data: said 58.9%,
  happened 48.8%, a gap of 10.1 points. The page gives the order in words.
- First choice right 60 of 123. By place in our order, the man who came on: 49%, 22%, 16%, 7%, 6%.

The list is now also shown at the innings break, when most swaps by sides batting first happen.

# Part 10, test 2: real swaps

Written 22 December 2026, before any of these results were seen. This was promised in part 10
and then skipped. Whatever it says, the page does not change: test 1 already failed.

- *Swaps:* every IPL Impact Player swap, 2023-26, in matches with a winner and no rain rule.
- *Promised gain, in runs:* the man who came on minus the man who went off, worths as in part 10.
  Batting counts only for the part of the side's innings still to come, and nothing for a
  man already out. Bowling shares out only the overs still to come, and the man going off
  could bowl only what was left of his four. The frozen multipliers (1.11 and 0.28) apply.
- *In win chance:* the win curve, fitted on earlier years only, with those runs added at the
  moment of the swap, minus the curve without them.
- *Outcome:* won (1) or lost (0), minus the curve's win chance just before the swap.
- *Slope* of outcome on promise, with an intercept: 1 perfect, 0 useless. Intervals
  resample whole matches. Shown beside: the same without the multipliers, and split by
  swaps that added batting or bowling.
- *Is it too noisy?* The interval's width is reported. If it holds both 0 and 1, the test
  cannot decide, and we say that.

## Results, part 10 test 2

**It cannot decide.** 537 swaps, 281 matches. 12 matches left out.

| | Swaps | Slope |
| --- | --- | --- |
| **All, judged** | 537 | 0.89 [-3.44, 5.42] |
| Without the multipliers | 537 | 1.80 [-2.05, 5.89] |
| Promise mostly batting | 384 | 0.88 [-3.57, 5.86] |
| Promise mostly bowling | 153 | 12.75 [-12.45, 37.81] |

- The interval holds both 0 and 1, and much more. The 0.89 is not evidence that it works.
- Why: the typical promise differs by 1 point of win chance between swaps, and a match is
  won or lost by 100.
- The curve itself was fair before the swaps: said 48.2%, happened 48.0%.
- The page still does not say who a side should bring on.
