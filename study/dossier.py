"""Puts what is needed to study a company into one place: python study/dossier.py us 0 8   (market, shard, shards)
Yahoo: figures, forecasts, news. SEC: the latest results release and other notices. Google News: headlines. Writes study/out/<market>-<shard>.json"""
import html, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote
import yfinance as yf

market, shard, shards = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
TR = market == "tr"
lines = [l.split("|") for l in Path("scan/tr/stocks.txt" if TR else "scan/stocks.txt").read_text().splitlines() if l.strip() and l[0] != "#"]
names = {l[0].strip(): l[1] if TR else None for l in lines}
only = set(sys.argv[4].split(",")) if len(sys.argv) > 4 and sys.argv[4] else None
todo = [t for t in names if not only or t in only][shard::shards]
NOW = datetime.now(timezone.utc)


def get(url, agent="stock-bot-scan/1.0"):
    for wait in (.15, 4, 25):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=30) as a:
                return a.read()
        except Exception as e:
            last = e
            if "404" in str(e):
                break
    raise last


def n(v):
    try:
        v = float(v)
        return None if v != v else float(f"{v:.4g}")
    except Exception:
        return None


def table(df, wanted, count):
    out = {}
    if df is None or df.empty:
        return out
    for col in list(df.columns)[:count]:
        out[str(col)[:10]] = [next((n(df.at[k, col]) for k in keys if k in df.index and n(df.at[k, col]) is not None), None) for keys in wanted]
    return out


INCOME = [("Total Revenue", "Operating Revenue"), ("Gross Profit",), ("Operating Income", "Pretax Income"), ("Net Income Common Stockholders", "Net Income"), ("Diluted EPS", "Basic EPS")]
CASH = [("Free Cash Flow",), ("Operating Cash Flow",), ("Repurchase Of Capital Stock",)]
INFO = "longBusinessSummary sector industry currency financialCurrency currentPrice marketCap sharesOutstanding forwardPE trailingPE trailingEps forwardEps priceToBook bookValue revenuePerShare totalDebt totalCash ebitda returnOnEquity grossMargins operatingMargins profitMargins revenueGrowth earningsQuarterlyGrowth freeCashflow dividendYield payoutRatio targetMeanPrice targetLowPrice targetHighPrice numberOfAnalystOpinions fiftyTwoWeekHigh fiftyTwoWeekLow 52WeekChange mostRecentQuarter trailingPegRatio beta".split()
DULL = re.compile(r"shares (sold|acquired|bought|purchased)|stake (in|by)|position in|holdings in|\bsells \d|insider sell|options? (trad|activ)|zacks|marketbeat|price today|stock quote|live chart|etf\b|13f|technical analysis|dividend stocks|stocks to (buy|watch)|canlı grafik|hisse yorum|hisse senedi fiyat", re.I)


def google(query):
    place = "hl=tr&gl=TR&ceid=TR:tr" if TR else "hl=en-US&gl=US&ceid=US:en"
    out = []
    for x in ET.fromstring(get(f"https://news.google.com/rss/search?q={quote(query)}&{place}", "Mozilla/5.0")).iter("item"):
        source, title = x.findtext("source") or "", x.findtext("title") or ""
        out.append([parsedate_to_datetime(x.findtext("pubDate")).strftime("%Y-%m-%d"), title.removesuffix(f" - {source}").strip()[:170], source, x.findtext("link")])
    return out


def plain(name):
    return re.sub(r"(,|\s)+(Inc|Incorporated|Corp|Corporation|Company|Co|Ltd|Limited|plc|PLC|N\.?V|S\.?A|Holdings?|Group|The|L\.?P|Class [A-C]|& Co)\b\.?", "", (name or "").replace("The ", "", 1)).strip(" ,.")


ciks = {} if TR else {v["ticker"]: v["cik_str"] for v in json.loads(get("https://www.sec.gov/files/company_tickers.json")).values()}


def sec(t):
    cik = ciks.get(t)
    if not cik:
        return {}
    f = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))["filings"]["recent"]
    rows = [dict(zip(f, x)) for x in zip(*f.values())]
    since = (NOW - timedelta(days=130)).strftime("%Y-%m-%d")
    out = {"notices": [[r["filingDate"], r["form"], r["items"]] for r in rows if r["filingDate"] > since and (r["form"].startswith(("NT ", "10-Q/A", "10-K/A")) or r["form"] == "8-K" and re.search(r"1\.0[1235]|2\.0[1456]|3\.01|4\.0|5\.0[12]", r["items"]))][:9]}
    r = next((r for r in rows if r["form"] == "8-K" and "2.02" in r["items"] or r["form"] == "6-K" and False), None)
    if not r:
        return out
    base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['accessionNumber'].replace('-', '')}/"
    files = [x for x in json.loads(get(base + "index.json"))["directory"]["item"] if re.search(r"\.html?$", x["name"]) and "index" not in x["name"] and x["name"] != r["primaryDocument"]]
    best = [x for x in files if re.search(r"99|press|release|pr\b|earn|ex", x["name"], re.I)] or files
    for x in best[:3]:
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", get(base + x["name"]).decode("utf-8", "replace")))).strip()
        if len(text) < 1500:
            continue
        said = [s for s in re.split(r"(?<=[a-z\d%)]\.)\s+(?=[A-Z\"“])", text[:40000]) if 40 < len(s) < 420]
        ahead = [s for s in said if re.search(r"\d", s) and re.search(r"\b(expects?|expected|outlook|guidance|anticipates?|forecasts?|reaffirm\w*|rais\w+ (its|full)|lower\w+ (its|full)|full[- ]year 202[67]|fiscal 202[78])\b", s) and not re.search(r"forward-looking|risks and uncertainties|webcast|conference call", s, re.I)]
        out.update(url=base + x["name"], day=r["filingDate"], lead=" ".join(said[:5])[:700], ahead=" ".join(ahead[:6])[:900])
        break
    return out


def one(t):
    s = yf.Ticker(t + ".IS" if TR else t)
    info = s.info
    d = {"t": t, "n": names[t] or info.get("longName"), "at": NOW.strftime("%Y-%m-%d"), "i": {k: info.get(k) if isinstance(info.get(k), str) else n(info.get(k)) for k in INFO}}
    d["i"]["longBusinessSummary"] = (d["i"]["longBusinessSummary"] or "")[:380]
    def part(key, f):
        try:
            d[key] = f()
        except Exception as e:
            d.setdefault("lost", []).append(f"{key}: {type(e).__name__} {str(e)[:60]}")
    part("q", lambda: table(s.quarterly_income_stmt, INCOME, 5))
    part("y", lambda: table(s.income_stmt, INCOME, 4))
    part("cq", lambda: table(s.quarterly_cashflow, CASH, 5))
    part("cy", lambda: table(s.cashflow, CASH, 3))
    def ahead():
        e, r, trend = s.earnings_estimate, s.revenue_estimate, s.eps_trend
        return {k: [n(e.at[k, "avg"]), n(e.at[k, "low"]), n(e.at[k, "high"]), n(e.at[k, "numberOfAnalysts"]), n(r.at[k, "avg"]), n(r.at[k, "growth"]), n(trend.at[k, "90daysAgo"])] for k in ("0q", "0y", "+1y") if k in e.index}
    part("est", ahead)
    def yahoo():
        out, name = [], plain(d["n"]).split(" ")[0].lower()
        for x in s.get_news(count=40) or []:
            c = x.get("content") or {}
            url = ((c.get("canonicalUrl") or c.get("clickThroughUrl")) or {}).get("url") or ""
            text = (c.get("title") or "") + " " + (c.get("summary") or "")
            if url.startswith("https") and name in text.lower() and not DULL.search(c["title"]):
                out.append([c.get("pubDate", "")[:10], c["title"][:170], (c.get("provider") or {}).get("displayName") or "", url, re.sub(r"\s+", " ", re.sub("<[^>]+>", "", c.get("summary") or ""))[:230]])
        return out[:9]
    if not TR:
        part("yn", yahoo)
        part("sec", lambda: sec(t))
        part("gn", lambda: [x for x in google(f'"{plain(d["n"])}" (stock OR shares OR results OR lawsuit OR deal OR CEO) when:75d') if not DULL.search(x[1])][:26])
    else:
        part("gn", lambda: [x for x in google(f'({t} OR "{d["n"]}") (bilanço OR kâr OR KAP OR ihale OR yatırım OR hisse) when:120d') if not DULL.search(x[1])][:30])
    return d


out, t0 = {}, time.time()
for t in todo:
    for go in range(3):
        try:
            out[t] = one(t)
            break
        except Exception as e:
            print(t, type(e).__name__, str(e)[:120], flush=True)
            time.sleep(15 * (go + 1))
Path("study/out").mkdir(parents=True, exist_ok=True)
Path(f"study/out/{market}-{shard}.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False))
print(len(out), "of", len(todo), round(time.time() - t0), "s; parts lost:", [(t, d["lost"]) for t, d in out.items() if d.get("lost")][:12])
