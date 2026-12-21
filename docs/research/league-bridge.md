# Does bowling performance transfer differently by competition?

Freeze before scoring. The earlier [pooled test](death-order.md) found
outside experience for 365 of 604 starts but no reliable improvement over
IPL-only ratings. Test one change: a common run-concession slope versus
partially pooled source-specific slopes.

**Direct test.** First recorded non-super IPL bowling date, either innings.
Freeze BBL/CPL/PSL/SMAT history once, before that date, by registry ID.
Use the existing delayed release clock and each competition's own pre-day
phase norms. No future external updates. Predict average charged runs
minus IPL phase norm per attempt over the first up to 60 attempts in
that debut calendar year. Include short careers; never condition on
returning or completing 60. One observation per bowler, equal weight.
Only covered players fit the bridge. Earlier debut years only, 2018-26
evaluation. Missing outside evidence is not a zero performance rating.

- X: experience (per-source log1p attempts divided by 5 and aggregate
  phase shares with 30 prior attempts).
- P: X plus summed external charged-run residuals divided by combined
  attempts + 100. One shared slope.
- H: P plus each source's contribution to that same pooled rate. Thus
  an unseen source inherits the common slope. Scale rates in tenths of
  a run per attempt. Ridge alpha 10, unpenalized intercept, shared
  slope plus deviations penalized four times as strongly (half columns).
  No tuning or raw inter-league strength ranking.

Require H minus both P and X MSE upper paired 95% endpoints below zero
and negative points without 2026. Resample players within debut year
10,000 times, seed 42. Report annual support, slopes, coverage and
predictions without using those diagnostics to select a model.

**Downstream check.** Reproduce frozen IPL role C and performance D
on the 604 limited-history starts. Add one pre-debut prediction (X/P/H)
to D in separate standardized ridge fits, alpha 100. Zero correction if
uncovered or no prior bridge fit; issue historical training features
out of season too. Fit on earlier IPL seasons, apply the extra feature
only at <60 prior IPL attempts. Evaluate next-over team runs by match
and by player, including debut-date starts separately. No advance unless
direct test passes and H beats C/D/P with negative match MSE upper bounds
and negative changes without 2026. Selected IPL entrants only, not all
domestic players; no deployment or causal claims.

## Decision: retain the existing controls

Plan `9d1b2ad`. Separate source slopes worsened predictions vs the shared
slope on both targets. No new player prior. The two analyses share players
and seasons; they are not independent replications.

### Direct newcomer results

Of 220 first recorded IPL bowlers in 2018-26, 136 had earlier outside
bowling: SMAT 81, BBL 30, CPL 24, PSL 18 (overlap allowed). Of those
136, 72 had fewer than 60 attempts in their debut calendar year. These
short records count equally, so the target is noisy. Uncovered bowlers
do not enter the direct comparison. The 2008 archive boundary is not
an issue for these test entrants.

| Forecast | RMSE, phase-relative charged runs per attempt |
| --- | ---: |
| X experience | .56781 |
| P one pooled slope | .57005 |
| H partially pooled slopes | .57274 |

H-P MSE +.003074 [+.000994,+.005500]; H-X +.005621
[-.007001,+.020229]. Without 2026 these were +.003639 and +.007939.
Dropping any one year's scores (without refitting) left H-P positive,
range +.00239 to +.00362. Descriptive P-X +.002547
[-.009420,+.015675] does not establish a gain from the shared slope
over experience alone.

| Test year | Earlier covered entrants | Tested | BBL / CPL / PSL / SMAT in training |
| --- | ---: | ---: | --- |
| 2018 | 39 | 12 | 28 / 3 / 2 / 7 |
| 2019 | 51 | 18 | 32 / 4 / 3 / 14 |
| 2020 | 69 | 11 | 34 / 8 / 5 / 25 |
| 2021 | 80 | 15 | 38 / 10 / 6 / 31 |
| 2022 | 95 | 22 | 42 / 12 / 6 / 40 |
| 2023 | 117 | 19 | 42 / 16 / 7 / 58 |
| 2024 | 136 | 16 | 49 / 21 / 11 / 67 |
| 2025 | 152 | 9 | 53 / 22 / 14 / 76 |
| 2026 | 161 | 14 | 55 / 23 / 14 / 82 |

The 2026 P slope was .454; H effective slopes were .609 / .444 / .339 /
.396 in table order, on contributions to the combined shrunk rate.
These are fitted coefficients, not percentages of talent retained or
league rankings. Very few entrants link some sources to the IPL.

### Next-over team runs

Use the same 604 first-innings starts as the limited-history study,
not just debut-year entrants. 348 starts (102 players) received a
pre-debut estimate, fewer than the previous rolling external-history
study's 365. C and D reproduce the original RMSE within 1e-9.

| Weight / subset | C role | D IPL | D+X | D+P | D+H |
| --- | ---: | ---: | ---: | ---: | ---: |
| 220 matches | 4.9911 | 5.0190 | 5.0101 | 5.0057 | 5.0088 |
| 172 players | 4.9969 | 5.0335 | 5.0300 | 5.0272 | 5.0298 |
| Debut date, 165 overs in 65 matches | 5.2737 | 5.2933 | 5.2737 | 5.2704 | 5.2758 |
| Estimate issued, 348 overs in 144 matches | 5.3679 | 5.4051 | 5.3894 | 5.3807 | 5.3862 |

Equal-match D+H minus D+P MSE +.0310 [+.0071,+.0574], +.0317 without
2026. Against C +.1765 [-.1296,+.4815]; against D -.1028
[-.2842,+.0550]. Equal-player D+H minus D+P +.0260 [+.0058,+.0475].
Player resampling keeps all seasons of one bowler together; match
resampling keeps both teams' observations within a fixture together.
Intervals condition on fitted histories. Selection, opposition and
changing opportunities prevent generalization to unselected players.

Run `python league_bridge.py` after `python announced_bowler.py`. Local
`league-bridge.json` stores annual slopes and support, direct predictions
by player ID [X,P,H,observed], and next-over results in table order.
Changes always subtract each preceding arm from the last.
