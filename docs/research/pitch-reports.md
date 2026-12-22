# Do pitch reports predict the score?

Written before any report was read by the scoring model.

**Data.** ESPN text published before the second ball: pitch reports, captains at
the toss, writers' notes. IPL 2015-26 and the few BBL matches that have it.
Names of players, teams, grounds and years are hidden and matches shuffled, so
the reader cannot recall a result.

A small language model turns each into facts: how good for batting (-2 to 2),
help for spin, help for pace, grass, dryness, soil, fresh or used, short
boundaries, dew expected, a score if one is suggested, and confidence.

**Primary.** IPL first-innings totals in full, unadjusted matches.

- A: recent scoring level (last 100 first innings) plus the ground's earlier
  difference from it, shrunk by six matches, fitted on earlier seasons.
- B: A plus one number, batting quality times confidence.

Fit on earlier seasons, score 2019-26. **Pass:** squared error of B minus A has
a 95% upper endpoint below zero over whole matches.

**Secondary.** All facts together by ridge regression. For the chase: does
expected dew help the side batting second, beyond v3 at the innings break? Does
B improve v3 after 6 overs? Each is a lead to retest, not a finding.

About 350 matches can be scored. An effect worth less than roughly 6 runs
between a good and a poor batting pitch would probably be missed.
