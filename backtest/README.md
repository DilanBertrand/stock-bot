# Test of the scoring rules on past years
`collect.py` runs on GitHub (push to this branch) and saves prices from Yahoo and reports from the SEC, each number with the day it was filed. `node backtest/test.js && node backtest/sum.js` rebuilds the ten picks of each month since 2011.
Index members per date come from github.com/fja05680/sp500 (MIT licence).
Left out: analyst targets and profit forecasts (no free history), companies Yahoo no longer has (about 30% of index members in 2011, 2% in 2026), and fees.
