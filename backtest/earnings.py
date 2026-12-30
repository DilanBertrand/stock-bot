"""The moment each company told the SEC about its results (form 8-K, item 2.02), from the SEC's list of filings. One request at a time."""
import glob, gzip, json, time, urllib.request

facts = json.loads(gzip.decompress(b"".join(open(f, "rb").read() for f in sorted(glob.glob("backtest/facts.part.*")))))

def get(url):
    for wait in (.35, 30, 120):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "stock-bot-scan/1.0", "Accept-Encoding": "gzip"}), timeout=60) as a:
                raw = a.read()
            return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        except Exception as e:
            last = e
    print("failed", url, last, flush=True)

out = {}
for n, (t, f) in enumerate(facts.items()):
    d = get(f"https://data.sec.gov/submissions/CIK{f['cik']:010d}.json")
    if not d:
        continue
    lists = [d["filings"]["recent"]] + [x for x in (get("https://data.sec.gov/submissions/" + o["name"]) for o in d["filings"]["files"] if o["filingTo"] >= "2009-06-01") if x]
    out[t] = sorted({when for l in lists for form, items, when in zip(l["form"], l["items"], l["acceptanceDateTime"]) if form == "8-K" and "2.02" in items and when >= "2009-06"})
    if n % 100 == 0:
        print(n, t, len(out[t]), out[t][:1], out[t][-1:], flush=True)
print(len(out), "companies,", sum(map(len, out.values())), "reports")
with gzip.open("backtest/earnings.json.gz", "wt", compresslevel=9) as f:
    json.dump(out, f, separators=(",", ":"))
