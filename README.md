# Stock bot

A phone app with stock ratings, ranked picks, a comparison view and a private holdings tracker.

- `site/` is the app. `engine.js` holds the scoring rules.
- `scan/` collects prices and company figures from Yahoo Finance and writes `site/data.json`.
- `.github/workflows/scan.yml` runs the scan and publishes the site: everything once each weekday morning, prices about every 10 minutes while a market is open (`pace.yml` keeps the time).
- `scan/tr/` is the Turkish version: its companies, and `page.txt` and `engine.txt` with every Turkish text. The build makes `site/tr/` from the same page, so a changed English text needs its Turkish twin there, or the build stops.

To cover another stock, add its ticker to `scan/stocks.txt` (or `scan/tr/stocks.txt`), then run the workflow from the Actions tab in `full` mode.

Holdings are stored only in the browser on your own device. They are never sent anywhere.

A separate Crypto section covers 55 coins. The phone asks Binance for their prices directly, always for all of them at once, so the request never shows which ones you own. Opening a coin's chart asks for that coin only. The list is in `scan/coins.json`.

Ratings come from fixed rules that have not been tested against past results. They are not financial advice.
