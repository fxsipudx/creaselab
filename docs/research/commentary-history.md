# Commentary on every match it exists for

Written before any history text was read by a model. The first commentary test
had only 71 matches, because it needed market prices. This one asks what
happened next, so it needs none.

**Data.** ESPN ball text for IPL from 2015 and BBL from 2018, matched by fixture
ID. Commentary styles differ by season, so every fit uses earlier seasons only.

**Text score.** No language model. At the end of each over, take the words and
word pairs from the ball text and notes of the last five overs of this innings,
and separately of the innings so far. Player and team names, numbers and the
words for runs and dismissals (four, six, out, single, wicket and similar) are
removed, because the score already holds them. Notes on the last three balls
are left out.

**Fit.** Ridge regression from those words to v3's error: result minus v3's
chance, scaled by its own uncertainty. The penalty is chosen on the season
before the test season. The text score is then added to v3's log-odds with one
weight, also fitted on earlier seasons.

**Primary.** Winner loss against v3 at every over, IPL 2020-25 and BBL 2021-26,
pooled, whole matches resampled. **Pass:** upper 95% endpoint below zero, and
better than 95% of 200 runs with text swapped between matches of one season.

**Secondary.** The same for runs in the next 30 balls against the table's
expectation; each league alone; the chase alone. IPL 2026 is kept unread as a
final check, used once, and only if the primary passes.

ESPN's text stays local and is not published.

## Result: fail

1,118 of 1,251 matches had commentary, 939 were usable and 612 were scored.

| Winner loss against v3 | Change |
| --- | --- |
| **Primary, all** | **+.0006 [-.0006, +.0017]** |
| IPL, 363 matches | +.0016 [+.0000, +.0032] |
| BBL, 249 matches | -.0009 [-.0024, +.0005] |
| Chase only | +.0007 [-.0009, +.0023] |

Real text beat 64% of 200 swaps, where 95% was needed. In three of seven
seasons the earlier data chose to give the words no weight at all. One change
from the plan: text was swapped when scoring, not before refitting.

**Runs in the next 30 balls** first looked promising: squared error -1.46
[-2.10, -0.80] against the resource table. That baseline was weak. Against small
trees given the full scorecard, recent form and player ratings (added after
seeing the first result), the words changed nothing: -0.02 [-0.31, +0.28],
beating 58% of swaps. The IPL looked better (-0.44) and the BBL worse (+0.60),
which is what splitting noise produces.

IPL 2026 was not used here, because the primary failed.

**Decision:** stop using commentary to improve forecasts. A larger language
model is not justified by these results. The text can still describe a match
to a reader, which needs no predictive value.
