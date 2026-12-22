# Does written commentary hold what the market knows?

Written before any piece was scored. IPL 2026 only, exploratory, 71 matches.

ESPN's text is cut into seven pieces per match: overs 1-6, 7-10, 11-15 and
16-20 of the first innings, 1-6, 7-10 and 11-15 of the chase. Pieces from all
matches are shuffled and unlabelled. Notes on a piece's last three balls are
dropped, except at the innings break. A small language model scores each piece
alone, from its words: how easy batting is, whether it is getting easier, help
for spin and slower balls, help for seam and swing, dew, runs that came by
luck, an injury to either side, and whether the writer thinks the total or
chase is above or below what is needed.

At a checkpoint only pieces already finished count, averaged with half weight
for each earlier piece.

**Primary.** Six checkpoints (after 6, 10, 15 overs, the break, 6 and 10 overs
of the chase). Ridge regression, matches held out in ten folds:

1. Added share of the market-minus-v3 gap explained, beyond stage and v3.
2. The text score's own prediction of the gap, tested on whether v3 moves that
   way by the next checkpoint.

**Pass:** the added share beats 95% of 1,000 runs with the text swapped between
matches, and the slope in 2 has a 95% lower endpoint above zero.

**Secondary:** winner loss with half the predicted gap added to v3.

If it passes, the scoring must be repeated on matches not used here before the
live page uses it. ESPN's text stays local and is not published.

## Result: fail

All 518 pieces were scored. Stage and v3 explain 13.1% of the gap on unseen
matches; adding the text lowers that to 9.4%. It beat 47.8% of 1,000 runs with
the text swapped between matches, where 95% was needed. The slope on v3's next
move was +0.68 [-0.28, +1.55]. Winner loss did not change (+.000 [-.002,
+.003]).

The test is small and the readers were small models scoring pieces out of
context, so a weak signal could be missed. It gives no reason to use the text.

## Follow-up, exploratory: when does the market pull ahead?

Splitting each gap into the market's average view so far in the match and what
is new, and asking how much shows up in v3 five overs later:

| | Long-held view | New |
| --- | --- | --- |
| All | +.25 [-.08, +.54] | +.35 [+.04, +.61] |
| Overs 7-15, first innings | +.03 [-.33, +.27] | -.02 [-.37, +.24] |
| Chase, overs 1-6 | +.44 [-.16, +.99] | +.19 [-.12, +.51] |
| Chase, overs 7-14 | +.14 [-1.06, +1.07] | +.50 [-.04, +1.06] |

The point estimates sit in the chase, not the first innings, but the stage
splits are too wide to be sure. Overreaction by v3 to the last two overs does
not explain it (-.07 [-.24, +.09]).

Mixing 30% of the market into v3's log-odds changed winner loss by -.0065
[-.0139, -.0001], the best supported of four weights tried on 71 matches.
