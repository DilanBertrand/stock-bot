"""Counts good and bad headlines per company and day from FNSPID, a public research set of dated stock news (1999 to 2023, CC BY-NC 4.0).
Only the counts are kept. The word lists were fixed before any result was seen."""
import csv, gzip, io, json, re, sys, time, urllib.request
from collections import Counter

GOOD = """beat beats beating tops topped exceeds exceeded upgrade upgrades upgraded raises raised hikes boosts boosted surge surges surged soar soars soared jump jumps jumped rally rallies rallied gain gains gained climb climbs climbed record strong stronger strength growth grows outperform outperforms bullish wins win won awarded approval approved approves breakthrough expands expansion profit profitable rebound rebounds upbeat positive buyback top best higher rises rose accelerates momentum""".split()
BAD = """miss misses missed cut cuts lowers lowered downgrade downgrades downgraded plunge plunges plunged tumble tumbles tumbled drop drops dropped fall falls fell slump slumps slumped sink sinks sank slide slides slid decline declines declined weak weaker weakness loss losses lawsuit sued sues probe investigation investigated fraud recall recalls recalled layoffs layoff warns warning warned bearish underperform underperforms disappoint disappoints disappointing disappointed halts halted delay delays delayed bankruptcy default fine fined penalty negative worst lower crash crashes slows slowdown concern concerns fears struggles struggling""".split()
GOOD, BAD = set(GOOD), set(BAD)
universe = {u["last"].replace(".", "-") for u in json.load(open("backtest/universe.json"))}
older = {"GOOGL": "GOOG", "FB": "META"}
URL = "https://huggingface.co/datasets/Zihan1004/FNSPID/resolve/main/Stock_news/" + (sys.argv[1] if len(sys.argv) > 1 else "All_external.csv")


class Stream(io.RawIOBase):  # goes on from the same place when the download breaks off
    def __init__(self):
        self.at, self.body, self.size = 0, None, None
    def readable(self):
        return True
    def readinto(self, b):
        for n in range(12):
            try:
                if self.body is None:
                    self.body = urllib.request.urlopen(urllib.request.Request(URL, headers={"User-Agent": "stock-bot-scan/1.0", "Range": f"bytes={self.at}-"}), timeout=60)
                    self.size = self.size or self.at + int(self.body.headers["Content-Length"])
                got = self.body.read(len(b))
                if not got and self.at < self.size:
                    raise IOError("cut off")
                b[:len(got)] = got
                self.at += len(got)
                return len(got)
            except Exception as e:
                print("again", self.at, type(e).__name__, str(e)[:80], flush=True)
                self.body = None
                time.sleep(5 * (n + 1))
        raise SystemExit("the download keeps failing")


csv.field_size_limit(10 ** 9)
source = Stream()
rows = csv.DictReader(io.TextIOWrapper(io.BufferedReader(source, 1 << 20), encoding="utf-8", errors="replace", newline=""))
out, years, seen, t0 = {}, Counter(), set(), time.time()
for n, r in enumerate(rows):
    if n == 0:
        print({k: str(v)[:60] for k, v in r.items()}, flush=True)
    if n % 1_000_000 == 0:
        print(n, round(source.at / 1e9, 2), "GB", round(time.time() - t0), "s", flush=True)
    t, day, title = (r.get("Stock_symbol") or "").upper().replace(".", "-"), (r.get("Date") or "")[:10], r.get("Article_title") or ""
    t = older.get(t, t)
    if t not in universe or not re.fullmatch(r"\d{4}-\d\d-\d\d", day) or not title:
        continue
    key = hash((t, day, title))
    if key in seen:
        continue
    seen.add(key)
    words = set(re.findall(r"[a-z]+", title.lower()))
    good, bad = len(words & GOOD), len(words & BAD)
    x = out.setdefault(t, {}).setdefault(day, [0, 0, 0])
    x[0] += 1; x[1] += good > bad; x[2] += bad > good
    years[day[:4]] += 1
print(n, "rows,", len(out), "companies", sorted(years.items()), flush=True)
with gzip.open("backtest/headlines2.json.gz" if len(sys.argv) > 1 else "backtest/headlines.json.gz", "wt", compresslevel=9) as f:
    json.dump({t: [[d, *v] for d, v in sorted(x.items())] for t, x in out.items()}, f, separators=(",", ":"))
