# If this bowler starts the next over

Development plan before scoring. Predict the next observed over, including
extras and early finishes, not six hypothetical legal balls. Condition on
the starting bowler and the two known survivors of the preceding over.
Do not infer an incoming batter or the next striker from future deliveries.
Score overs 7-20 in both regulation innings, excluding revised/short
matches, irregular prefixes and unknown pairs. Retain split overs under
their starter. No winner or selection model changes.

Compare three nested designs: state including current pair experience;
add league-specific prior batter and bowler scoring and dismissal histories;
add direct pair history. Use per-attempt rates shrunk toward league means
with 100 prior attempts per role and 60 per pairing. Standardized Ridge
(alpha 100) for runs, logistic (C=.01) for dismissal. Also estimate each
survivor's runs off the bat and dismissal probability over that over,
including non-facing outcomes. No batting order or style metadata.

Fit each league annually on previous years only, score 2018-26 with
strict pre-day histories. Require at least 60 prior league attempts for
each of the two batters and the bowler to show a scenario. Compare on
identical supported actual selections. Primary: match-mean team run MSE
and any dismissal log loss, equal matches; secondary: batter equivalents.
Report 95% paired whole-match bootstrap intervals within league/year.
Require both primary upper endpoints below zero versus the preceding
design before considering advancement. Unplayed alternatives remain
unvalidated, not rankings. For replay, show uncertainty from refitting on
resampled training matches with fixed player histories. No threshold tuning.
