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
