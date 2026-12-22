# Can we play out the rest of the match, ball by ball?

Written 22 December 2026, before any simulator score was seen.

**Why again.** Earlier engines looked two overs ahead, had no powerplay, treated
the incoming batter as an average man, learned from IPL balls and simple
averages, produced too many repeat wickets (14.1% against 12.3% for 2+ in two
overs) and too few big overs (16.7% against 18.1% for 25+). The joint player
ratings, batting order and captain models that later passed were never inside a
simulator.

**The simulator.** From any over end it plays the innings, and the chase, to the
finish. Every ball draws from: dot, 1, 2, 3, 4, 6, wicket, wide, no-ball. Inputs:
over, wickets, required rate, scoring level, the actual batter's and bowler's
ratings, balls faced, time since a wicket. The side's real remaining batters
come in, by usual position. Bowlers are drawn as captains choose them, four overs
each, never two in a row. Each future draws a hidden match-day scoring factor,
narrowed by what has been seen so far.

**Time order.** Season Y uses balls and ratings from before 1 January Y.
Seasons 2020-23 are for building. 2024-26 is opened once.

**Exam, IPL 2024-26, every over end from 1 to 18, full matches.**

1. *Warnings, next two overs:* a wicket, 2+ wickets, 25+ runs, 10 or fewer. Log
   loss against a direct model (the average of a logistic regression and small
   trees, trained on earlier seasons). Pass: upper 95% endpoint of the difference
   below +.003 for each event.
2. *Honesty:* in the simulator's most worried tenth of moments, said and happened
   differ by 5 points or less, for each event.
3. *Realism:* overall frequency within 1.5 points for 2+ wickets and 25+ runs.
4. *Win chance:* log loss against the live curve v3.1, trained on earlier
   seasons. Pass: upper 95% endpoint below +.005.

All four are needed before it goes on the website. Whole-match resampling.
Known weakness: the direct model was already looked at on 2024-26 (fitted once,
to see if warnings were possible), and these seasons were used by other studies.
The simulator has not been scored there. An honest final test is the next season.
