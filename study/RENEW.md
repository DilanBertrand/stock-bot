# Keeping the studies fresh
Clone this repo twice: branch `studies` (here) and `main`. Copy `scan/studies/*.json` from main if newer.
1. `python3 study/due.py us 40` and `tr 20`: what is due, most urgent first (not studied, new results, price moved over 25%, over 120 days old). Put a company that is new in the index at a fitting place in `order.txt` or `order-tr.txt`.
2. Collect: write the `ask:` line (`us NVDA,MSFT`) into `study/ask.txt`, commit, push. GitHub Actions collects figures, filings and news into `study/out` in a few minutes; pull. One market at a time. A new ask replaces the old material.
3. Read: `python3 study/show.py us A,B` or `bash study/tr.sh A,B` (Turkish, shorter). `python3 study/headlines.py 'TICKER:regex'` finds full headlines and their g numbers.
4. Read the old study first (`scan/studies/<market>.json`). Change grades only for a reason in the new material. Follow YARDSTICK.md.
5. Write the batch in the format at the top of add.py: Turkish studies in Turkish, with Turkish numbers (1,5 milyar TL, %12), plain words, no dashes. Claims about named people only as dated reports, or leave them out. ANT gets no study, on purpose.
6. `python3 study/add.py us batch.txt` checks every number and prints score and rating. Fix what it refuses.
7. `bash study/ship.sh "message"` files them on main (both clones needed, edit the paths), wait for "Scan and publish", check the live data.json.
