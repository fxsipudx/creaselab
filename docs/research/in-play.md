# In-play models and conditions

[Research index](../../RESEARCH.md) | [Reproduction guide](../../REPRODUCE.md)

## Does player information beat the in-play scoreboard?

**No IPL improvement.** The [protocol](../../INPLAY.md) and A were published
at `3348d73`. This anchors A, not when work on B began. Development only;
the precise player columns were not independently preregistered.
2018-26 natural log loss, averaged within match then across matches:

| Competition | Matches | A | B | B minus A, paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| IPL | 601 | .543724 | .547831 | +.004107 [-.001760, +.010001] |
| BBL | 457 | .522132 | .530398 | +.008266 [-.005558, +.022493] |
| PSL | 308 | .529321 | .592108 | +.062787 [+.023015, +.107746] |
| CPL | 296 | .547762 | .555742 | +.007980 [-.011855, +.028452] |
| SMAT | 741 | .464172 | .432906 | -.031267 [-.052796, -.008280] |

IPL: 4,157 scored checkpoints and 14 void. Only chase over 15 had
a lower B point estimate (-.000542); no checkpoint is a separate test.
SMAT cleared the numeric margin but is a separate development pilot.
PSL's large loss was concentrated in 2018 (33 matches, year delta +.418).
IPL B was worse in five of nine years; this does not establish harm.
The six rating coefficients are shared across checkpoints, so the test
does not address fading player effects or isolate which block helped SMAT.
Keep A. This does not reject every player representation.

B appends six first-batting minus chasing team contrasts (adjusted,
decayed batting and bowling skill by phase) and four signed batting
values. Player histories update only from games completed before match
day. Use the last reconstructed starting XI, not today's final scorecard;
missing lineups and unknown player skills contribute zero. This proxy
can be stale. Order the two batters by descending balls faced then runs;
record those two values for each, negated in the chase. Count no-balls
but not wides as faced; zero the departing player on the checkpoint
delivery. Use four zeros at break. No next-delivery lookup. The fitted
regression and resource table use prior years only. B has no live ledger
integration and this replay is not a prospective test.

## Do pre-start airport observations improve chase predictions?

**No reliable incremental gain.** For 2016-26, 609 of 726 IPL games
matched a unique ESPN fixture by ID, date and teams and had both actual
and control reports. Seven schedules were missing or conflicting, one
date/fixture failed validation, 92 lacked usable observations and 17
lacked controls. Coverage is geographically selective (including no
Pune coverage). Each evaluation year 2023-26 refits on earlier matched
years. The primary test covers 28,347 attempts in 245 eligible chases.

| Chase delivery model | Five-class log loss |
| --- | ---: |
| Progression logistic | 1.285934 |
| Add bowling style and spin x chase | 1.284747 |
| Add start relative to approximate sunset | 1.284602 |
| Add air temperature and dew point spread | 1.284682 |
| Add wind and interactions | 1.284803 |
| Replace weather with same station seven days earlier | 1.284785 |
| Equal logistic/CatBoost blend, style and time | 1.282679 |
| Same blend plus weather | 1.283191 |
| Same blend with earlier weather | 1.283667 |

Weather minus time +0.000201 (paired year interval -0.000455 to
+0.000652). The blend beat its weather control but not omitting weather.
Neither passed both comparisons. Even for 9,877 spin chase attempts,
weather logistic 1.208125 did not beat the control 1.207691. Weather
also worsened logistic losses before and after ten overs separately.
The [2025 wet-ball rule](https://www.iplt20.com/news/article/updates-and-changes-following-ipl-captains-meeting)
allows a request after ten overs of evening chases; the split does not
identify actual changes or estimate a policy effect.

Routine [IEM airport METARs](https://mesonet.agron.iastate.edu/request/download.phtml)
are 30-120 minutes before the ESPN listed start (UTC), not guaranteed
publication times. Use the latest valid observation in that window.
Temperature minus dew point, wind speed, approximate sunset and their
interactions with innings and spin proxy conditions; none measures wet
grass, ball grip, strip selection or actual bowling variation. Bowling
style comes from static metadata. Do not interpret as a causal dew test.
No strip labels were imputed: an [Ahmedabad toss report](https://www.newsx.com/sports/gt-vs-pbks-toss-update-pitch-report-and-predictions-of-ipl-match-17/)
describes a mixed strip, whereas a [preview](https://www.livemint.com/sports/cricket-news/gt-vs-dc-ipl-2025-narendra-modi-stadium-ahmedabad-pitch-report-weather-report-and-more-11745030599477.html)
lists several possible surfaces without identifying the day's choice.

**Model follow-up.** With no weather, timing or added style features,
average 50/50 the annually refitted logistic and CatBoost probabilities
from the progression design. In 36,371 first-innings attempts the blend
scored 1.279571 vs 1.280650 and 1.281661. In 32,706 chase attempts it
scored 1.284284 vs 1.286095 and 1.286054. The blend beat both in each
innings in all four years. These are overlapping retrospective checks
on the same IPL archive, not independent replication or winner evidence.

## Does nonlinear prediction beat a refreshed baseline?

**CatBoost passed the fixed-training screen, but not the annual-refit
check.** Both models received the same sparse one-hot progression `full`
matrix, without native target encoding. Select each on 2021-22 after
training on 2016-20, refit through 2022, score 2023-26. All five chose
logistic C=.01 and 300 depth-six trees. Lower five-class log loss wins.

| Competition | Attempts | Logistic | CatBoost |
| --- | ---: | ---: | ---: |
| IPL | 69,077 | 1.289000 | 1.287578 |
| BBL | 38,189 | 1.237013 | 1.237777 |
| CPL | 30,929 | 1.282950 | 1.282733 |
| PSL | 33,446 | 1.280205 | 1.279951 |
| SMAT | 41,270 | 1.268490 | 1.265920 |

IPL trees minus logistic: -0.001422 (paired calendar-year interval
[-0.002490,-0.000363]), negative after dropping each year. Three of
four external point estimates improved, though CPL and PSL intervals
crossed zero. A wider validation grid selected 600 trees for IPL
(1.287419); other choices were unchanged. With a strong artificial
interaction between balls faced and chase pressure the losses were
1.337209 logistic vs 1.320105 trees. This is conditional sensitivity,
not simulation. IPL multiclass Brier scores were .673125 vs .672790.
Boundary binary log loss improved (.490909 to .490156), but striker
dismissal worsened (.193355 to .193598).

IPL boundary frequency was 20.02% vs 16.77% logistic and 17.54% trees.
Refitting both before each evaluation year using all previous years and
the original settings lifted predictions to 17.86% and 18.09%. Logistic
now scored 1.283228 vs 1.283741 for trees (difference +0.000513,
[-0.000110,+0.001122]). Both improved more from refreshing than the
original gap. This follow-up does not establish a superior architecture.
More training data, changing scoring rates and player turnover are not
separated. Venue is not a pitch measurement. No dew or pitch labels were
available in the IPL archive, and no causal weather claim is supported.

Exploratory direct IPL remaining-run RMSE (ridge vs trees): 3 overs
36.04 vs 35.94, 6 overs 29.77 vs 29.28, 10 overs 22.83 vs 23.15,
15 overs 14.29 vs 14.12. Same conditional sample as the environment
study, starting XIs, venue, sides, year, score, boundaries and wickets.
These are separate endpoint fits, not a simulation of the delivery model.
No winner model change.

## Do first-innings surprises predict the chase?

**No reliable improvement over the scoreboard.** At the innings break,
predict runs through the 36th legal delivery of the chase. The IPL model
had to beat both the score/wicket model and a similar earlier game's
surprises overall and after omitting each evaluation year's scores.
The primary comparison failed. RMSE (runs) on 2023-26 matches:

| Competition | Games | Scoreboard B | Updated E | Earlier game |
| --- | ---: | ---: | ---: | ---: |
| IPL | 281 | 15.136 | 15.119 | 15.250 |
| BBL | 154 | 12.202 | 12.260 | 12.324 |
| CPL | 125 | 14.305 | 14.505 | 14.556 |
| PSL | 138 | 12.632 | 12.729 | 12.538 |
| SMAT | 138 | 14.418 | 14.648 | 15.243 |

IPL E minus B: -0.017 runs, descriptive year-bootstrap interval
[-0.182,+0.144]. Omitting 2025 or 2026 gave +0.015 or +0.057.
E minus earlier-game control: -0.131 [-0.323,+0.076]. SMAT has only
eight qualifying games in 2024 and 130 in 2026. First-innings remaining
run RMSE also worsened in IPL: B vs E at 3 overs 30.508 vs 30.679,
6 overs 26.112 vs 26.243, 10 overs 20.863 vs 20.985 and 15 overs
13.741 vs 13.798. Only future runs are scored at these cutoffs.

Secondary IPL chase boundary-count RMSE improved from 3.158 to 3.121
but worsened elsewhere. Wicket RMSE rose from 1.224 to 1.241. In a
post-hoc check, replacing surprises with raw scoring, boundary and wicket
rates gave 3.123 for boundaries and 15.094 for runs. There is no clear
need for the more complex adjustment. A synthetic shared shock added
to first-innings rates, total and chase targets gave run RMSE 15.365
(B), 15.334 (E), 15.191 (control). Even this artificial run signal
was not reliably isolated beyond the scoreboard. The shock is a feature
perturbation, not a cricket simulator. Do not infer that conditions
never persist or promote this model into winner forecasts.

Fit each competition separately. Starting in 2019, train delivery ridge
regressions on 2016 through the prior year, using the progression
baseline plus striker progression. Compute observed minus expected team
runs, bat boundaries and team wickets per attempt. A uses year, venue,
teams and reconstructed starting XI identities. B adds score and wickets
and their squares (score determines the target). C adds run deviation;
D adds all three deviations. E shrinks each deviation by n/(n+60) and
after six overs also includes the first 36 attempts, not 36 legal balls.
This fixed shrinkage is not a fitted match-specific Bayesian model;
standardization largely cancels constant scaling. The placebo uses the
same design with rates sampled from one of ten closest earlier completed
matches by absolute run gap plus six times absolute wicket gap. Fit the
endpoint ridge models on earlier years only, refitting each calendar year.

Retrospective sample: unadjusted 20-over targets, complete first innings,
two disjoint starting XIs and a chase reaching 36 legal deliveries.
This last condition is known only afterwards and restricts every cutoff;
results are conditional, not all-match live performance. Six overs need
not equal the competition's fielding restriction period. A target already
contains information about conditions and changes chase tactics; this
tests incremental forecast value, not a causal pitch effect.
