# CreaseLab website

Static pages with no build step or dependencies. Open `index.html`, or serve
the folder: `python3.11 -m http.server --directory website 8000`.

- `python website/build_data.py` regenerates `data/` and the test vectors from
  the engine. It needs `ipl_json.zip` and the local result folders.
- `python -m companion.export` rebuilds the live page's model. Run it after
  31 December and after refreshing an archive. `node website/test/curve-parity.js`
  checks it.
- `python -m companion.knowledge` rebuilds what the friend knows. It needs the
  local `leap-results/` folder. `node website/test/friend.js [match.json]` checks
  its remarks, and replays a saved ESPN ball list if you give it one.
- `python -m companion.captain` rebuilds brave calls and the bowling room, and
  `node website/test/captain.js` checks them against the Python.
- `python -m companion.batting` rebuilds the batting brain, and
  `node website/test/batting.js` checks it.
- `python -m companion.bench` rebuilds who captains bring on as Impact Player. Run it
  before the season and every week or two in it, after refreshing the IPL archive.
- `node website/test/impact.js` checks the Impact Player reader. If the IPL drops the
  rule, nothing needs changing: with no notes, the page says nothing about it.
- `python -m companion.warn` rebuilds the wicket warning (after `companion.batting`), and
  `node website/test/warn.js` checks it.
- `node website/test/sense.js` checks things every cricket fan knows. Add a check
  there whenever the site says something silly.
- `PYTHONPATH=.:judge python -m companion.six_model` refits the next-six-balls brain on
  `leap-results/next6.pkl` (from `judge/six_table.py`), then `python -m companion.six` its
  players and usual rates (`... companion.six usual` for the rates alone). `python judge/six_end.py board` made the
  frozen scoreboard-only model the live count compares with; it is kept on one computer, not on GitHub. `node website/test/six.js` and `node website/test/next.js` check them.
- `python -m companion.sixes` shows how the brain's saved forecasts are doing.
- `python -m companion.record bbl MATCH_ID` logs one live match, with its wicket warnings
  (needs Node). `python -m companion.warned` shows how the warnings are doing.
- `node website/test/parity.js` checks the browser engine against the Python.
- Match counts in the HTML text and tables are written by hand. Update them
  when the data changes.
- Point the host's 404 page at `404.html`. Social previews need the full
  site address in each page's `og:image` tag once a domain is chosen.

The font is Anek Latin by Ek Type, under the licence in `fonts/OFL.txt`.

Player photos in `photos/` are press photos, for personal use only. That folder is
ignored by git so they stay out of the public repository. Do not publish them
without a licence.
