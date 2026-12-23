# Wicket warning: is the next over riskier than usual?

Written 22 December 2026, before any of these results were seen. It follows
[horizon.md](horizon.md), where a next-over wicket forecast passed in first innings only.

**What the page would say.** At the end of overs 1 to 18 of the first innings, for the next over, one of:
*higher than usual*, *lower than usual*, *about usual*. "Usual" means usual for that over in that
league, so "it is the 18th over" is never a warning.

**Model.** One logistic regression on IPL and Big Bash first innings together, from things the page
has: over, wickets, score against the scoring level, the last over, balls faced by each batter,
time since a wicket, an empty end, and the two batters' ratings. If an end is empty, the next man
in by usual position stands in. The bowler is left out: he did not help with wickets.
Higher and lower are the top and bottom fifth of the gap to usual in the training seasons.

**Test.** Each season 2018-26 from earlier seasons only (first training season 2012), ratings from before
that year. Whole-match intervals. The leagues are judged apart, and each needs all of:

1. After "higher", wickets come more often than that over's own average, 95% interval above 0,
   and at least 1.15 times as often.
2. After "lower", less often, interval below 0.
3. 2023-26 alone: "higher" is still above average with an interval above 0.

A league that fails gets no warning. **Shown beside, whatever it says:** the simple fan's rule (a man who
has faced under 6 balls is in), our "higher" when no such man is in, the scoreboard alone, and chases.

## Result: passes in both leagues

First innings, 2018-26, 592 IPL and 427 Big Bash matches. Percent of overs with a wicket.

| | How often said | Happened | Usual for those overs | Gap |
| --- | --- | --- | --- | --- |
| **IPL, higher** | 15% | 33.1% | 26.1% | **+7.1 [5.1, 9.2]**, 1.27 times |
| **IPL, lower** | 26% | 20.5% | 26.4% | **-6.0 [-7.4, -4.4]** |
| IPL, about usual | 59% | 27.3% | 26.6% | +0.8 [-0.3, 1.8] |
| IPL, higher, 2023-26 | 16% | 32.5% | 26.2% | **+6.3 [3.6, 9.4]** |
| **Big Bash, higher** | 18% | 34.5% | 27.1% | **+7.4 [5.1, 9.9]**, 1.27 times |
| **Big Bash, lower** | 26% | 22.2% | 27.5% | **-5.3 [-7.1, -3.4]** |
| Big Bash, about usual | 56% | 28.6% | 28.5% | +0.1 [-1.2, 1.5] |
| Big Bash, higher, 2023-26 | 15% | 37.5% | 29.5% | **+8.1 [4.4, 12.4]** |

- After "higher" there is still no wicket two times in three. The page says so.
- **The simple fan's rule is backwards here.** With a man on under 6 balls, wickets in the next over are rarer: 2.0 points in both
  leagues. With both men on 12 or more, they are 2 to 6 points commoner.
- The batters matter: the scoreboard alone gives 1.11 times in the IPL and 1.19 in the Big Bash.
- **Chases** also move the right way (IPL +5.0, Big Bash +4.4), and would mostly meet the same rule, but
  [horizon.md](horizon.md) found no gain over the scoreboard there and they were not the thing judged. Not shown.
- These seasons have been used in many studies. The honest test is the matches still to come.

## The real test, from 23 December 2026

Fixed before the first live warning was saved. `companion/record.py` saves each warning before its over
starts, with the page's own code, and marks it at the innings break. Saved late or not at all counts as missed.
**Judged once, when 200 "higher" warnings have been saved in time**, both leagues together: wickets
after "higher" must beat the usual rate for those overs with a 95% interval above 0, over whole matches.
If not, the warning comes off the page. About 3 come in a match, so this needs about 70 matches. Until then the tally
(`python -m companion.warned`) is only for interest. If the model or wording changes, the count starts again.

**Checked.** Removing everything after a random over changed no input (0 of 50 matches). On eight real ESPN ball lists
the page's inputs equal Python's from Cricsheet at all 144 over ends. The wording's two other
reasons were checked on their own numbers before use. The page is refitted on every season to date.
