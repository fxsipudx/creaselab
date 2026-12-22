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
