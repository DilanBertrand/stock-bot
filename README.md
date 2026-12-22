# Stock bot

A phone app with stock ratings, ranked picks, a comparison view and a private holdings tracker.

- `site/` is the app. `engine.js` holds the scoring rules.
- `scan/` collects prices and company figures from Yahoo Finance and writes `site/data.json`.
- `.github/workflows/scan.yml` runs the scan and publishes the site: everything once each weekday morning, prices about every 10 minutes while the US market is open.

To cover another stock, add its ticker to `scan/stocks.txt`, then run the workflow from the Actions tab in `full` mode.

Holdings are stored only in the browser on your own device. They are never sent anywhere.

Ratings come from fixed rules that have not been tested against past results. They are not financial advice.
