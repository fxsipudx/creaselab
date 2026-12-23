# The judge

Scripts behind [docs/research/judge.md](../docs/research/judge.md). Each asks whether things
went better when captains did what the brain preferred. Run them from the repository root
with `PYTHONPATH=.` and `OPENBLAS_NUM_THREADS=1`. They read the Cricsheet archives and write
to `leap-results/fun/`, which is not in git.

| Part | Run, in order |
| --- | --- |
| 1, who bowls | `opt1.py`, `judge1.js 2010 ... 2026`, `judge2.py`, `judge3.py` |
| 2, who bats next, old version | `batj1.py`, `batj2.py`, `batj3.py`, `batj3b.py` |
| 3 and 4, all 20 overs, saving a bowler | `opt1.py`, `bowl1.py`, `bowl2.js 2010 ... 2026`, `bowl3.py`, `bowl4.py` |
| 5, four batting ideas | `bat5a.py`, `bat5b.py`, `bat5c.py`, `bat5d.py` (`exam` for 2024-26) |
| 6, the batting brain | `bat5a.py`, `bat6.py` (`exam` for 2024-26) |
| 7, the bowling planner | `opt1.py`, `bowl1.py`, `plan1.py`, `plan2.js 2010 ... 2026`, `plan3.py`, `plan4.py`, `plan5.py` |
| 8, overs 1-6 and the Big Bash | `opt1.py`, `early1.py`, `bowl1.py bbl`, `early2.js 2010 ... 2026`, `early3.py`, `early4.py` |
| 9, the Impact Player | `impact1.py`, `impact2.js FOLDER` (ESPN summaries saved as `suMATCH.json`) |
| 10, the Impact Player picker | `bat5a.py`, `opt1.py`, `swap1.py`, `swap2.py`; `impact1.py`, `impact3.js FOLDER`, `impact4.py`, `impact5.py`; real swaps `swap3.py` |
| [How long does what we know stay useful?](../docs/research/horizon.md) | `futures.py build`, `horizon1.py` to `horizon4.py` |
| [Wicket warning](../docs/research/warnings.md) | `warn1.py build` |
| [The next six balls](../docs/research/next-six.md) | `six_table.py`, `next1.py`, `next2.py`, `six_exam.py check`; the exam is `six_exam.py OPEN`, once |
| [How to bowl to this batter](../docs/research/how-to-bowl.md) | `bowlto1.py develop`, `bowlto1.py exam 0.03` |
| [The batter's weak ball](../docs/research/weak-ball.md) | `weak1.py develop [corrected]`, `weak2.py [style]` |

`plan3.py` has a mistake in its plan-price lines, kept because the write-up mentions it. Use
`plan4.py` for those. `planner.js` is the overs planner, which failed and is not on the site;
`node judge/planner-test.js` checks it. `captain-part1.js` is the old site file part 1 used.

Rerun from this folder on 22 December 2026, from saved inputs: parts 2 (scoring only), 3 and
6 (2015-23) matched. Part 5's `bat5c.py` matched and `bat5d.py` moved by at most 0.05,
because its trees are not seeded. Part 7 is as corrected in the write-up. Parts 1 and 4,
`bat5b.py`, the 2024-26 runs and the input builders were not rerun here.
