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

## Result: selection improves; no clear runs advantage

Plan `c7b0a3f`. The original alternative probabilities reproduced exactly
in all five archives. Change in match-mean log loss (nats; lower better):

| League | Matches | Decisions | Original | Primary change | Paired 95% CI | Style increment vs primary |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| IPL | 605 | 16,132 | 1.21433 | -.01696 | [-.01964, -.01426] | -.00361 |
| BBL | 464 | 11,914 | 1.39940 | -.01150 | [-.01532, -.00739] | -.00833 |
| CPL | 297 | 7,668 | 1.25722 | -.01337 | [-.01696, -.00973] | -.00887 |
| PSL | 310 | 8,115 | 1.21232 | -.01414 | [-.01856, -.00956] | -.00929 |
| SMAT | 739 | 18,916 | 1.16662 | -.00782 | [-.00993, -.00584] | -.00948 |
| All | 2,415 | 62,745 | 1.24031 | -.01231 | [-.01371, -.01089] | -.00769 |

All five pass. Removing the 16 CSK fixtures from scoring gives -.01230
[-.01368, -.01089]. Descriptively, 41/43 league-years improved; CPL 2020
and SMAT 2024 did not. The extra style column improves pooled loss by
-.00769 [-.00880, -.00659] but uses undated attributes. Keep separate.
These are retrospective results on a reused panel. This joint test
does not identify which interactions drove the gain. In particular,
role times rest and role times quota may help without any scoreboard cue.

### What the archive actually says about Chahar

He completed his fourth over against SRH in overs 8, 8, 11 and 10;
no 2018 IPL spell extended beyond over 11. That is a season-end
description, never an input. Across 2018 he finished four overs in
4/4 appearances against SRH and 2/8 against everyone else.

| Recall | State before recall | Original | Context | With styles |
| --- | --- | ---: | ---: | ---: |
| 1136617, over 11 | 64/4, previous over 3 runs | 2.18% | 2.63% | 2.57% |
| 1136620, over 10 | 70/2, previous over 8 runs and a wicket | 2.25% | 4.52% | 4.54% |

Dhawan fell at 8.3, not 8.6. Shakib faced 8.4 and 8.5. The preceding
wicket flag fires but the fresh slot does not. Jadeja was blocked in over
10 by the consecutive-over rule regardless of Shakib's hand. His 17-run
11th is not a counterfactual for the 10th. Both calls remain rare. We
cannot infer motive or conclude the old model regarded Chahar as a death
specialist. It already included individual phase and over usage.

### Surprise decisions

5,542 of 52,323 named decisions had original probability below 10%.
Run residuals below are actual minus expected charges. The intervals
compare surprises to ordinary picks within the same trigger, not to zero
expected charges. Wicket differences are percentage points.

| Trigger | Surprises / ordinary | Run residuals (surprise / ordinary) | Run difference [95%] | Wicket difference [95%] |
| --- | ---: | ---: | --- | --- |
| Quiet or wicket only | 2,302 / 17,811 | +.018 / +.028 | -.010 [-.181, +.164] | -1.30 [-3.16, +.53] |
| Pressure only | 1,269 / 11,544 | +.362 / +.399 | -.037 [-.312, +.235] | +.58 [-2.02, +3.25] |
| Both | 599 / 6,957 | +.129 / +.188 | -.059 [-.433, +.312] | +4.07 [+.17, +8.06] |
| Neither | 1,372 / 10,469 | +.266 / +.206 | +.060 [-.181, +.303] | +.31 [-2.03, +2.73] |

The pressure group's positive residual is shared by ordinary choices:
the outcome model underpredicts charges here. No trigger separates
surprises on runs. One of eight exploratory contrasts excludes zero
before multiplicity adjustment; the overlap wicket result warrants
replication, not a tactical recommendation. Groups may differ by league,
phase, bowler and batter quality. Surprise is not a deliberate override.

### Reproduction

From the repo root with the five historical ZIPs, `player_meta.csv` and
saved `over-results` from [NEXT_OVER](../../NEXT_OVER.md), run
`python captain_context.py` with a fresh `captain-context-results` output
path. `decisions.json` gives actual-choice probabilities in original,
primary, style order and frozen run/wicket residuals; `metrics.json`
contains all intervals. The model code, live selection artifacts, official
winner model and ledger are unchanged by this experiment.
