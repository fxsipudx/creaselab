# Does situation change which bowler a captain selects?

Development specification before scoring. The two 2018 CSK playoff
recalls motivated this test; those are illustrations, not validation.
Use every decision and annual refit in NEXT_OVER.md. Keep the previous
17-feature choice, candidate construction, regularization and outcome
models frozen. No live promotion, no new winner experiment.

Primary: add a single block to the choice model. For a previously seen
bowler let E, M, D be attempts in overs 1-6, 7-15, 16-20 before match
day divided by (all attempts + 30). These are usage bands, not the
competition's fielding rules. OTHER gets zero. Add:

- E times fresh slot (a missing survivor or surviving batter with zero
  balls faced); E times any dismissal in the last over.
- (E+M) times rebuilding (at least three down or below seven runs per
  over); (E+M) times previous over at most six runs.
- D times teammates' remaining overs weighted by D, excluding self.
  Include all bowlers already seen, even if blocked next. No inferred
  XI, eventual death spells, forthcoming batter or next selection.
- D times overs rested, and D times three overs used.

Separate sensitivity: add stock spin direction times surviving batting
hands (signed sum, positive turning away). Unknowns zero. Player styles
are a modern undated metadata snapshot so cannot establish historical
availability. Not eligible to rescue a failed primary.

Score negative log probability of actual category, mean per match, then
equal matches. Require primary delta <= -0.005 nats and upper paired 95%
endpoint below zero in **each** league for a universal pass. Report
pooled results and a diagnostic omitting the entire 2018 CSK season
from scoring, not training. Bootstrap whole fixtures within league/year,
10,000 draws, seed 42. No threshold search.

Secondary diagnostic: named actual picks with original probability <0.10
versus other named picks. A quiet/wicket trigger means the last over cost
<=6 or lost a wicket. A pressure trigger means >=12 runs or the preceding
bowler reached four distinct overs. Keep overlaps and neither separate.
Compare observed starter charges and credited wicket indicators minus
the frozen `announced` expectations conditional on actual choice. Report
decision-weighted residuals, and surprise minus ordinary within trigger,
with whole-match bootstrap intervals. Preserve partial overs. These are
descriptive labels, not private intent or causal treatment effects.
