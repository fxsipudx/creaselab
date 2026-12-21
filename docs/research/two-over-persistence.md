# Does a scoring environment persist across the bowling change?

Before scoring: repeat the [two-over](two-over.md) IPL panel and model E.
Test whether dependence across overs adds predictive value beyond extra
variation inside each over. No changes to batting, selection, support,
stopping or illegal caps. No claims about actual pitch or intent.

Use the existing seven-class scoring contrast (0,1,2,4,6,0,1)/6. At
every pre-attempt state let q be class probabilities after conditioning
on legal free-hit outcomes. Multiply class weights by
`1 + sign * a * (value - q @ value)`; preserve event splits. Fit a in
[0,1] on earlier years only with the existing equal-sign over mixture
likelihood, using dynamic pre-attempt probabilities and the same free-hit
conditioning. No retuning by season results. This preserves the equal-sign
mean at a fixed state, not necessarily the mean after evolving the state.

- E: no tilt, reproduce both innings and pooled previous scores to 1e-9.
- I: independent fair signs across overs.
- H: copy the first sign with probability 1/2, else use I's second sign.
- S: same sign throughout. Primary, not interchangeable with H.

Keep the 8,192 paired draws, two halves, year-stratified 10,000 paired
fixture bootstrap, weights and metrics of the previous study. Generate
signs independently of the original draws. Require negative paired upper
95% endpoints for S-I and S-E on CRPS, 25+ Brier and 2+ wicket log loss,
with negative changes in each half. Report I-E, H-I, first innings and
chases, 25+, 0-8 and multiple-wicket frequencies, and dropped mass.
Test synthetic dot/six variance and normalization before archive scoring.
Development only. No winner, tactical default or ledger changes.

## Decision: do not add the shared environment

Plan `9a53f5c`. All six original E scores reproduced to 1e-9 pooled
and in each innings. Across 11,000 windows in 592 IPL fixtures, S
improved 25+ Brier over I, but not conclusively over E. Overall CRPS
was worse than E. Only one of six upper endpoints was negative.

| Model | CRPS | 25+ Brier | 2+ wickets log loss |
| --- | ---: | ---: | ---: |
| E connected | 3.619440 | .127037 | .366034 |
| I independent | 3.619708 | .127043 | .365969 |
| H half | 3.619858 | .127022 | .365973 |
| S shared | 3.619965 | .127010 | .365959 |

| Change | CRPS [95%] | 25+ Brier [95%] | 2+ wickets log loss [95%] |
| --- | ---: | ---: | ---: |
| S-I | +.0002574 [-.0000353,+.0005556] | -.0000339 [-.0000596,-.0000085] | -.0000102 [-.0000660,+.0000436] |
| S-E | +.0005246 [+.0000226,+.0010185] | -.0000276 [-.0000718,+.0000164] | -.0000753 [-.0001682,+.0000132] |
| I-E | +.0002672 [-.0001139,+.0006364] | +.0000063 [-.0000319,+.0000442] | -.0000650 [-.0001457,+.0000136] |
| H-I | +.0001506 [-.0000363,+.0003325] | -.0000216 [-.0000381,-.0000046] | +.0000032 [-.0000332,+.0000389] |

Both halves had worse S-E CRPS and better S-I 25+ Brier. S-I wicket
loss changed sign across halves. In chases S-E CRPS rose .0008951
[.0001570,.0016155]; in first innings it rose .0001384
[-.0005353,.0008184]. These are development comparisons, not independent
confirmation, and the intervals condition on the fitted laws and draws.

### Equal-window rates (%)

| Innings and event | E | I | H | S | Actual |
| --- | ---: | ---: | ---: | ---: | ---: |
| All 25+ | 16.66 | 16.71 | 16.74 | 16.77 | 18.11 |
| All 0-8 | 8.69 | 8.74 | 8.78 | 8.81 | 7.85 |
| All 2+ wickets | 14.11 | 14.11 | 14.11 | 14.11 | 12.35 |
| First 25+ | 18.19 | 18.25 | 18.28 | 18.30 | 20.35 |
| First 0-8 | 8.21 | 8.26 | 8.30 | 8.33 | 7.17 |
| First 2+ wickets | 14.24 | 14.24 | 14.24 | 14.24 | 13.00 |
| Chase 25+ | 14.95 | 15.00 | 15.03 | 15.06 | 15.61 |
| Chase 0-8 | 9.22 | 9.28 | 9.31 | 9.34 | 8.61 |
| Chase 2+ wickets | 13.96 | 13.96 | 13.96 | 13.97 | 11.61 |

The first-innings 25+ gap shrank by only 0.11 percentage points
(about 5%). More spread also inflated already overestimated quiet
sequences. This rejects this correction, not persistence in general.

### Checks

Run `python -m unittest test_two_over_persistence` and
`python two_over_persistence.py` after the original replay. Annual fitted
strengths ranged from .127 to .167. Mean dropped mass was below .0012%
in every arm, maximum .452%. The synthetic dot/six check uses six
probabilities .35 or .65 per block: for sign correlation rho, total
run variance is 156.6 + 58.32 rho. This is not a model of real pitches.

Local `two-over-persistence.json` stores E/I/H/S scores in the same
metric order as the original report. Changes are full / half 1 / half 2
in table contrast order. Calibration rows append observations and columns
are 25+, 0-8, 2+ wickets. Simulated zeros retain the original log-score
clipping; omitted paths are counted before normalizing.

## Arithmetic audit before wicket diagnostics

Checked the active one/two-over pipeline, not every retired experiment.
For a PMF indexed 0 through K-1 the stored CDF includes threshold K-1;
the missing CRPS contribution is max(0,y-K). The previous one-over
scorers added one too many outside support and the two-over scorer
omitted this extension. Shared `run_crps` now matches the independent
energy identity E|X-y| - E|X-X'|/2 to 1e-12 in and out of support.
IPL maxima (37 per archived over, 54 in the two-over panel) are within
the arrays; no change to the reported IPL results. Guard the compiled
two-half sampler against odd or malformed inputs before indexing.

Independent event-CDF reconstruction from the pre-2018 IPL event splits
checked 3,900 positive intervals, including free-hit and tilted laws.
The 11,000 labels contained 1,992 high, 864 quiet and 1,358 multi-wicket
windows, matching the recorded rates. Recomputed persistence contrasts
from arm scores and checked gate decisions and bootstrap stratum sizes.
This verifies arithmetic, not model calibration or historical metadata.
