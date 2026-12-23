"""Collect prices and company figures from Yahoo Finance into work/raw.json.

  python scan/scan.py full     prices and company figures (slow, once a day)
  python scan/scan.py prices   prices only, keeps the last company figures

Add tr for the Turkish market (Borsa Istanbul), which has its own lists in scan/tr and its own work/tr:
  python scan/scan.py full tr
"""
import io, json, math, random, re, sys, time, unicodedata, urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo

import pandas as pd
import yfinance as yf
from yfinance.data import YfData
from PIL import Image, ImageOps

TR = sys.argv[2:3] == ["tr"]
HERE, WORK = Path(__file__).parent, Path("work")
if TR:
    HERE, WORK = HERE / "tr", WORK / "tr"
LOGOS = WORK / "logos-4"
ZONE = ZoneInfo("Europe/Istanbul" if TR else "America/New_York")


def listed(name):
    """The codes in one of the lists. The Turkish lists also hold the name to show and other search words: {code: [name, words]}."""
    lines = [line.split("|") for line in (HERE / name).read_text().splitlines() if line.strip() and not line.startswith("#")]
    return {x[0].strip() + ".IS": x[1:] for x in lines} if TR else {x[0].strip(): x[1:] for x in lines}


STOCKS, FUNDS = list(listed("stocks.txt")), list(listed("funds.txt"))
SHOWN = {**listed("stocks.txt"), **listed("funds.txt")}

# Shown as they are, never rated: S&P 500, Dow, Nasdaq, or BIST 100, BIST 30 and BIST banks
INDEXES = ["XU100.IS", "XU030.IS", "XBANK.IS"] if TR else ["^GSPC", "^DJI", "^IXIC"]
LEAD, BENCH = ("XU100.IS", "XU100.IS") if TR else ("SPY", "^GSPC")  # what everything is compared with, and its long history

# Our name for each figure (the scoring engine's input) and Yahoo's name for it.
FIELDS = {
    "Name": "longName", "Sector": "sector", "Industry": "industry", "MarketCapitalization": "marketCap",
    "ForwardPE": "forwardPE", "TrailingPE": "trailingPE", "DilutedEPSTTM": "trailingEps", "EVToEBITDA": "enterpriseToEbitda",
    "PriceToSalesRatioTTM": "priceToSalesTrailing12Months", "PEGRatio": "trailingPegRatio", "ReturnOnEquityTTM": "returnOnEquity",
    "ReturnOnAssetsTTM": "returnOnAssets", "OperatingMarginTTM": "operatingMargins", "ProfitMargin": "profitMargins",
    "BookValue": "bookValue", "QuarterlyRevenueGrowthYOY": "revenueGrowth", "QuarterlyEarningsGrowthYOY": "earningsQuarterlyGrowth",
    "50DayMovingAverage": "fiftyDayAverage", "200DayMovingAverage": "twoHundredDayAverage", "52WeekHigh": "fiftyTwoWeekHigh",
    "52WeekLow": "fiftyTwoWeekLow", "AnalystTargetPrice": "targetMeanPrice", "AnalystTargetLow": "targetLowPrice", "AnalystTargetHigh": "targetHighPrice", "Beta": "beta",
}


def clean(v):
    if isinstance(v, (int, float)) and not math.isfinite(v):
        return None
    return v


def earnings_record(stock):
    """[[quarter end, earnings per share, what analysts expected], ...] for the last four reports, newest first."""
    try:
        table = stock.earnings_history
        rows = [[q.strftime("%Y-%m-%d"), clean(x.get("epsActual")), clean(x.get("epsEstimate"))] for q, x in table.iterrows()]
        return sorted((x for x in rows if x[1] is not None and x[2] is not None), reverse=True)[:4]
    except Exception:
        return []


def bosses(officers):
    """The names of the chief executive, or of both when two share the job."""
    out = []
    for one in officers or []:
        title = one.get("title") or ""
        if re.search(r"\b(CEO|Chief Executive Officer)\b", title) and not re.search(r"(CEO|Chief Executive Officer)\s*(of|at|for|-|–)\s|Former|Deputy|Emeritus|Assistant|Office of|Advisor|to (the )?(CEO|Chief)", title, re.I):
            out.append([re.sub(r"\s+", " ", re.sub(r"^(Mr|Ms|Mrs|Dr|Sir|Prof)\.? |,.*$|(?<=[a-z]) ([A-Z]\.){2,}.*$| (Ph\.?D|MD|CPA|JD|CFA|Esq|MBA)\b.*$", "", one.get("name") or "")).strip(), "Co-" in title])
    return [n for n, _ in out[:2]] if len(out) > 1 and out[0][1] and out[1][1] else [n for n, _ in out[:1]]


def forecast(stock):
    """What analysts expect from the next report: [profit per share, sales], each None when unknown."""
    try:
        plan = stock.calendar or {}
        return [clean(plan.get("Earnings Average")), clean(plan.get("Revenue Average"))]
    except Exception:
        return [None, None]


def tidy_turkish(c, price):
    """Yahoo mixes up some Turkish figures, mostly after share splits. A figure that contradicts the others is left out, not guessed."""
    if (c["DilutedEPSTTM"] or 0) <= 0 < (c["ProfitMargin"] or 0) or (c["DilutedEPSTTM"] or 0) > 0 > (c["ProfitMargin"] or 0):
        c["DilutedEPSTTM"] = c["TrailingPE"] = None
    ahead, past = c["ForwardPE"], c["TrailingPE"]
    if ahead and (ahead < 1 or past and not 1 / 6 < ahead / past < 6):
        c["ForwardPE"] = None
    if price and c["AnalystTargetPrice"] and not .4 < c["AnalystTargetPrice"] / price < 3:
        c["AnalystTargetPrice"] = c["AnalystTargetLow"] = c["AnalystTargetHigh"] = None
    recent = (datetime.now() - timedelta(days=500)).strftime("%Y-%m-%d")
    c["Earnings"] = [x for x in c["Earnings"] if x[0] > recent]


def company(ticker):
    """Company figures for one ticker, or None when Yahoo will not give them."""
    for attempt in range(4):
        try:
            stock = yf.Ticker(ticker)
            info = stock.info or {}
            if info.get("longName") or info.get("shortName"):
                out = {ours: clean(info.get(theirs)) for ours, theirs in FIELDS.items()}
                out["Name"] = out["Name"] or info.get("shortName")
                dividend = clean(info.get("dividendYield"))  # Yahoo sends percent here
                out["DividendYield"] = round(dividend / 100, 5) if dividend is not None else None
                out["Foreign"] = info.get("financialCurrency") not in (None, info.get("currency"))
                if out["Foreign"]:
                    # Foreign accounts against a dollar share price: these ratios would mix currencies
                    out["EVToEBITDA"] = out["PriceToSalesRatioTTM"] = out["BookValue"] = None
                out["Website"] = info.get("website")
                out["Debt"], out["Cash"], out["Ebitda"] = (clean(info.get(k)) for k in ("totalDebt", "totalCash", "ebitda"))
                out["Short"] = [clean(info.get(k)) for k in ("shortPercentOfFloat", "sharesShort", "sharesShortPriorMonth", "dateShortInterest")]
                out["Forecast"] = forecast(stock) if ticker not in FUNDS else [None, None]
                out["Bosses"] = bosses(info.get("companyOfficers"))
                quarter = info.get("mostRecentQuarter")
                out["LatestQuarter"] = datetime.fromtimestamp(quarter, timezone.utc).strftime("%Y-%m-%d") if quarter else None
                # Next earnings report. Yahoo gives a range, or marks the date, while it is only an estimate.
                start, end = info.get("earningsTimestampStart"), info.get("earningsTimestampEnd")
                ahead = [s for s in (start, end, info.get("earningsTimestamp")) if s and s > time.time() - 86400]
                out["NextEarnings"] = min(ahead) if ahead else None
                out["EarningsEstimated"] = bool(info.get("isEarningsDateEstimate")) or start != end
                # Yahoo rates 1 (strong buy) to 5 (sell). The engine wants 5 as best.
                rec, count = clean(info.get("recommendationMean")), info.get("numberOfAnalystOpinions") or 0
                out["Analysts"] = count
                out["Earnings"] = earnings_record(stock) if ticker not in FUNDS else []
                out["AnalystMix"] = round(6 - rec, 2) if rec and count >= 3 else None
                if TR:
                    tidy_turkish(out, clean(info.get("currentPrice")))
                    out["Name"] = SHOWN[ticker][0]
                return out
        except Exception as error:
            if attempt == 3:
                print(f"{ticker}: {type(error).__name__} {str(error)[:100]}")
        time.sleep(2 ** attempt * 2 + random.random() * 2)
    return None


def closes(tickers, candles=None, **span):
    """{ticker: [[date, close], ...]} newest first, adjusted for splits and dividends. candles also gets {ticker: {date: [open, high, low, shares traded]}}."""
    out = {}
    for start in range(0, len(tickers), 100):
        part = tickers[start:start + 100]
        table = yf.download(part, auto_adjust=True, progress=False, threads=6, group_by="ticker", **span)
        for t in part:
            try:
                series = table[t]["Close"].dropna()
            except KeyError:
                continue
            if len(series):
                out[t] = [[d.strftime("%Y-%m-%d"), round(float(v), 4)] for d, v in series.items()][::-1]
                if candles is not None:
                    full = table[t][["Open", "High", "Low", "Volume"]].dropna()
                    candles[t] = {d.strftime("%Y-%m-%d"): [float(f"{o:.6g}"), float(f"{h:.6g}"), float(f"{l:.6g}"), int(v)] for d, o, h, l, v in full.itertuples()}
        time.sleep(1)
    return out


def last_trades(tickers):
    """{ticker: [date, price]} of the last trade. Yahoo's daily table can miss a finished day for hours (Istanbul in the
    evening, New York from about 9 PM), its quotes do not."""
    out = {}
    if not TR:
        for start in range(0, len(tickers), 150):
            try:
                found = YfData().get_raw_json("https://query1.finance.yahoo.com/v7/finance/quote", params={"symbols": ",".join(tickers[start:start + 150])})
                out.update({q["symbol"]: [q.get("regularMarketTime"), q.get("regularMarketPrice")] for q in found["quoteResponse"]["result"]})
            except Exception as error:
                print(f"quotes: {type(error).__name__} {str(error)[:80]}")
        return dated(out, tickers)
    try:
        for start in range(0, 1000, 250):
            page = yf.screen(yf.EquityQuery("eq", ["region", "tr"]), size=250, offset=start, sortField="intradaymarketcap", sortAsc=False)["quotes"]
            out.update({q["symbol"]: [q.get("regularMarketTime"), q.get("regularMarketPrice")] for q in page})
            if len(page) < 250:
                break
    except Exception as error:
        print(f"quotes: {type(error).__name__} {str(error)[:80]}")
    for t in FUNDS:
        try:
            info = yf.Ticker(t).info
            out[t] = [info.get("regularMarketTime"), info.get("regularMarketPrice")]
        except Exception as error:
            print(f"quote {t}: {type(error).__name__} {str(error)[:80]}")
    return dated(out, tickers)


def dated(quotes, tickers):
    return {t: [datetime.fromtimestamp(at, ZONE).strftime("%Y-%m-%d"), round(float(px), 4)] for t, (at, px) in quotes.items() if t in tickers and at and px}


def restored(bars, before):
    """Puts back the days we already had when Yahoo's table has dropped them again, in line with later splits and dividends."""
    for t, had in before.items():
        if t not in bars or not had:
            continue
        now, was = dict(bars[t]), dict(had)
        lost = [day for day in was if day not in now and day > min(now)]
        for day in lost:
            both = [d for d in now if d in was and d < day]
            now[day] = round(was[day] * (now[max(both)] / was[max(both)] if both else 1), 4)
        bars[t] = [[day, now[day]] for day in sorted(now, reverse=True)]
    return bars


def with_yesterday(bars, live):
    """Puts in the trading day before the newest one when Yahoo's table lacks it, sometimes until long after the next open.
    Without it the move of two days would pass for today's."""
    added, day_of = 0, lambda q: datetime.fromtimestamp(q[0] * 60, ZONE).strftime("%Y-%m-%d")
    for t, b in bars.items():
        q = live.get(t, {})
        if not q.get("prev") or not q.get("d") or not q.get("w") or day_of(q["d"][-1]) != b[0][0]:
            continue
        before = max((day for day in map(day_of, q["w"]) if day < b[0][0]), default="")
        if before and (len(b) < 2 or b[1][0] < before):
            bars[t] = [b[0], [before, round(float(q["prev"]), 4)], *b[1:]]
            added += 1
    print(f"the day before was missing for {added} of {len(bars)}")
    return bars


def with_last(bars, last):
    """The daily prices with the last trade put in."""
    for t, (day, price) in last.items():
        if t in bars and day >= bars[t][0][0]:
            bars[t] = [[day, price], *(b for b in bars[t] if b[0] != day)]
    return bars


def candle_line(ticker, span, step):
    """[[minute, close, open, high, low, shares traded], ...] of one ticker, and the close before the first day."""
    q = YfData().get_raw_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{quote(ticker)}", params={"range": span, "interval": step, "includePrePost": "false"})["chart"]["result"][0]
    z, short = q["indicators"]["quote"][0], lambda v: float(f"{v:.6g}")
    line = [[at // 60, short(c), short(o or c), short(h or c), short(l or c), int(v or 0)]
            for at, c, o, h, l, v in zip(q.get("timestamp") or [], *(z.get(k) or [] for k in ("close", "open", "high", "low", "volume"))) if c]
    return line, q["meta"].get("previousClose") or q["meta"].get("chartPreviousClose")


def collect_live(tickers):
    """The last trading day minute by minute and the last five in steps of 15 minutes, for the short charts.
    {ticker: {"d": candle_line, "prev": close before that day, "w": candle_line}}, minutes since 1970."""
    path = WORK / "live.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    got, wrong = {"d": 0, "w": 0}, {}
    def one(job):
        t, key, span, step = job
        try:
            return t, key, *candle_line(t, span, step)
        except Exception as error:
            wrong[t] = f"{type(error).__name__} {str(error)[:60]}"
            return t, key, [], None
    with ThreadPoolExecutor(12) as pool:
        for t, key, line, before in pool.map(one, [(t, *what) for what in (("d", "1d", "1m"), ("w", "5d", "15m")) for t in tickers]):
            if len(line) < 2:
                continue  # before the market opens there is nothing yet, so the last day stays
            got[key] += 1
            out.setdefault(t, {})[key] = line
            if key == "d":
                out[t]["prev"] = before
    print(f"live: {got['d']} days and {got['w']} weeks of {len(tickers)}", dict(list(wrong.items())[:3]))
    out = {t: v for t, v in out.items() if t in tickers}
    path.write_text(json.dumps(out, separators=(",", ":")))
    return out


def all_closes(tickers, **span):
    """closes(), then a second try for the few that a busy download drops."""
    out = closes(tickers, **span)
    missed = [t for t in tickers if t not in out]
    if missed and len(missed) < 100:
        out.update(closes(missed, **span))
    return out


def google_news(query):
    """Turkish headlines from Google News: [{t, u, p, d}, ...], newest first."""
    url = f"https://news.google.com/rss/search?q={quote(query)}&hl=tr&gl=TR&ceid=TR:tr"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as answer:
        root = ET.fromstring(answer.read())
    out = []
    for x in root.iter("item"):
        source, title = x.findtext("source") or "", x.findtext("title") or ""
        day = parsedate_to_datetime(x.findtext("pubDate")).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if (x.findtext("link") or "").startswith("https://"):
            out.append({"t": title.removesuffix(f" - {source}").strip()[:200], "u": x.findtext("link"), "p": source, "d": day})
    return sorted(out, key=lambda x: x["d"], reverse=True)


def folded(text):
    """Lower case without Turkish accents, so that ŞİŞECAM, Şişecam and Sisecam are the same."""
    return unicodedata.normalize("NFD", text.replace("İ", "i").replace("I", "i").lower().replace("ı", "i")).encode("ascii", "ignore").decode()


def turkish_headlines(ticker):
    """As headlines(), for one Istanbul stock. The title has to name the company, and pages with only a chart or a long list of codes are not news."""
    code, name = ticker.removesuffix(".IS"), SHOWN[ticker][0]
    try:
        found = google_news(f'({code} OR "{name}") (hisse OR borsa OR bilanço OR KAP) when:14d')
    except Exception as error:
        print(f"news {code}: {type(error).__name__} {str(error)[:80]}")
        return None
    named = re.compile(rf"\b{re.escape(folded(name))}")
    news = [x for x in found if (re.search(rf"\b{code}\b", x["t"]) or named.search(folded(x["t"]))) and len(re.findall(r"\b[A-Z][A-Z0-9]{4}\b", x["t"])) < 4
            and not re.search(r"canli grafik|hisse yorum|cfd|hisse senedi fiyati", folded(x["t"]))]
    news = list({folded(x["t"]): x for x in reversed(news)}.values())[::-1]
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    n = sum(x["d"] > day_ago for x in news)
    return {"items": news[:5], "n": n, "pace": n}


def headlines(ticker):
    """Up to five recent headlines, newest first, and how many appeared in the last day. None when Yahoo will not answer."""
    try:
        out = []
        for item in yf.Ticker(ticker).get_news(count=50) or []:
            c = item.get("content") or {}
            url = ((c.get("canonicalUrl") or c.get("clickThroughUrl")) or {}).get("url") or ""
            if c.get("title") and url.startswith("https://") and c.get("pubDate"):
                out.append({"t": c["title"][:200], "u": url, "p": (c.get("provider") or {}).get("displayName") or "", "d": c["pubDate"]})
        day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        out.sort(key=lambda x: x["d"], reverse=True)
        n = len({x["t"] for x in out if x["d"] > day_ago})
        # Yahoo sends at most 50. When all of them are from the last day, how quickly they piled up tells the busiest apart.
        full = len(out) >= 45 and out[-1]["d"] > day_ago
        hours = (time.time() - datetime.fromisoformat(out[-1]["d"]).timestamp()) / 3600 if full else 24
        return {"items": out[:5], "n": n, "pace": round(n * 24 / max(hours, .5))}
    except Exception as error:
        print(f"news {ticker}: {type(error).__name__} {str(error)[:80]}")
        return None


def collect_news(mode):
    """All tickers once a day, then on every price run the 25 most written about and the 60 with the oldest news."""
    path = WORK / "news.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    names = sorted(STOCKS if TR else STOCKS + FUNDS, key=lambda t: old.get(t, {}).get("at", 0))
    if mode != "full" and any("n" in x for x in old.values()):
        busy = sorted(STOCKS, key=lambda t: -old.get(t, {}).get("n", 0))[:25]
        names = busy + [t for t in names if t not in busy][:30 if TR else 60]
    with ThreadPoolExecutor(4) as pool:
        got = {t: {"at": int(time.time() * 1000), **n} for t, n in zip(names, pool.map(turkish_headlines if TR else headlines, names)) if n is not None}
    print(f"news: {len(got)} of {len(names)}, {sum(bool(v['items']) for v in got.values())} with headlines")
    path.write_text(json.dumps({**old, **got}))
    print("most written about:", sorted(((v["pace"], v["n"], t) for t, v in got.items()), reverse=True)[:25])


def collect_ipos():
    """The well-known companies in ipos.json, with a listing date if Yahoo's calendar has one and the latest headline about each."""
    expected, out = json.loads((HERE / "ipos.json").read_text()), []
    try:
        now = datetime.now(timezone.utc)
        calendar = []
        if TR:
            raise LookupError("Yahoo's calendar has no Turkish listings")
        for offset in range(0, 500, 100):  # most of it is funds, so well-known names can sit on any page
            table = yf.Calendars().get_ipo_info_calendar(start=now - timedelta(days=30), end=now + timedelta(days=60), limit=100, offset=offset)
            calendar += [(str(x.get("Company") or ""), t, x) for t, x in table.iterrows()]
            if len(table) < 100:
                break
        print(f"ipo calendar: {len(calendar)}", [c[:2] for c in calendar[:8]])
    except Exception as error:
        calendar = []
        print(f"ipo calendar: {type(error).__name__} {str(error)[:100]}")
    for one in expected:
        word = re.compile(rf"\b{re.escape(one['name'])}\b", re.I)
        for company_name, ticker, x in calendar:
            if word.match(company_name):
                day = x.get("Date")
                one.update({"t": str(ticker), "date": day.strftime("%Y-%m-%d") if hasattr(day, "strftime") and day == day else None})
        try:
            if TR:
                news = [{"title": n["t"], "link": n["u"], "publisher": n["p"], "providerPublishTime": int(datetime.fromisoformat(n["d"]).timestamp())} for n in google_news(f'"{one["name"]}" "halka arz" when:180d')
                        if folded(one["name"]) in folded(n["t"]) and "halka ar" in folded(n["t"])]
            else:
                news = [n for n in yf.Search(f"{one['name']} IPO", max_results=1, news_count=20).news if word.search(n.get("title") or "") and re.search(r"\bIPO\b|public|list(ing|s)?\b|debut", n["title"], re.I) and str(n.get("link")).startswith("https://")]
            if news:
                n = max(news, key=lambda n: n.get("providerPublishTime") or 0)
                one["news"] = {"t": n["title"][:200], "u": n["link"], "p": n.get("publisher") or "", "d": n.get("providerPublishTime")}
        except Exception as error:
            print(f"ipo {one['name']}: {type(error).__name__} {str(error)[:80]}")
        LOGOS.mkdir(exist_ok=True)
        if (LOGOS / f"ipo-{one['name']}.png").exists() or logo(f"ipo-{one['name']}", one["site"]):
            one["lg"] = 1
        out.append(one)
    print("ipos:", [(o["name"], o.get("lg"), o.get("date"), (o.get("news") or {}).get("t")) for o in out])
    (WORK / "ipos.json").write_text(json.dumps(out))


def insider_buys(ticker):
    """Shares that directors and officers bought with their own money in the last 90 days, newest first. None when Yahoo will not answer."""
    try:
        table = yf.Ticker(ticker).insider_transactions
        if table is None or table.empty:
            return []
        out = []
        for x in table.to_dict("records"):
            # Stock awards, options and gifts are not purchases. Under $10,000 is mostly automatic plans. Large outside owners are not the company's own people.
            role, value, day = str(x.get("Position") or ""), clean(x.get("Value")) or 0, x["Start Date"]
            if str(x.get("Text") or "").startswith("Purchase") and value >= 10_000 and "Beneficial Owner" not in role and time.time() - day.timestamp() < 90 * 86400:
                out.append([day.strftime("%Y-%m-%d"), str(x.get("Insider") or "").title(), role, int(value)])
        return sorted(out, reverse=True)
    except Exception as error:
        print(f"insiders {ticker}: {type(error).__name__} {str(error)[:80]}")
        return None


def collect_insiders(mode):
    """All stocks once a day, and on price runs only those never answered yet, so a failed morning fills in by itself."""
    if TR:
        return  # Yahoo has none for Istanbul
    path = WORK / "insiders.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    names = STOCKS if mode == "full" or not old else [t for t in STOCKS if t not in old][:60]
    with ThreadPoolExecutor(4) as pool:
        got = {t: {"at": int(time.time() * 1000), "buys": b} for t, b in zip(names, pool.map(insider_buys, names)) if b is not None}
    path.write_text(json.dumps({**old, **got}))
    some = {t: g["buys"] for t, g in got.items() if g["buys"]}
    print(f"insiders: {len(got)} of {len(names)}, {len(some)} with buys", list(some.items())[:12])


# Days on which the whole market fell. Each stock is measured by its own biggest fall inside the dates.
CRASHES = [["Dot-com crash", "2000-03-01", "2002-10-31"], ["Financial crisis", "2007-10-01", "2009-03-31"], ["Covid crash", "2020-02-12", "2020-04-03"],
           ["2022 bear market", "2021-11-15", "2022-12-30"], ["Tariff selloff", "2025-02-14", "2025-04-30"]]
if TR:
    CRASHES = [["2008 küresel kriz", "2007-10-01", "2009-03-31"], ["2018 kur krizi", "2018-01-22", "2018-10-31"], ["Covid çöküşü", "2020-01-20", "2020-04-03"],
               ["Aralık 2021 kur şoku", "2021-12-13", "2021-12-31"], ["Mart 2025 satışı", "2025-03-14", "2025-04-30"]]


def biggest_fall(days, start="", end="9999"):
    """[fall, day of the high, day of the low, first day back at that high or None] for the biggest fall between two dates."""
    worst, top = None, None
    for day, price in days:
        if start <= day <= end:
            if top is None or price >= top[1]:
                top = (day, price)
            fall = 1 - price / top[1]
            if fall > 0 and (worst is None or fall > worst[0]):
                worst = (fall, *top, day)
    if not worst:
        return None
    fall, high_day, high, low_day = worst
    back = next((day for day, price in days if day > low_day and price >= high), None)
    return [round(fall, 4), high_day, low_day, back]


def past_falls(series):
    """What the app shows about earlier crashes, from every daily price Yahoo has (after splits, without dividends)."""
    raw = [(d.strftime("%Y-%m-%d"), float(v)) for d, v in series.dropna().items() if v > 0]
    # A single day far away from both of its neighbours is a typing error in old data, not a crash
    days = [x for i, x in enumerate(raw) if not (0 < i < len(raw) - 1 and (max(raw[i - 1][1], raw[i + 1][1]) < x[1] * .6 or min(raw[i - 1][1], raw[i + 1][1]) > x[1] * 1.6))]
    cut = None
    if TR:  # Prices from before the new lira are unreliable. A daily move past the exchange's own limits is an unrecorded share split, so older prices no longer compare.
        days = [x for x in days if x[0] >= "2005-01-03"]
        jumps = [i for i in range(1, len(days)) if not .75 < days[i][1] / days[i - 1][1] < 1.32]
        if jumps:
            cut, days = days[jumps[-1]][0], days[jumps[-1]:]
    if len(days) < 250:
        return {"from": days[0][0] if days else None, "cut": cut}
    named = [[name, *found] for name, start, end in CRASHES if days[0][0] <= start and (found := biggest_fall(days, start, end))]
    top = max(days, key=lambda x: x[1])
    return {"from": days[0][0], "worst": biggest_fall(days), "named": named, "top": [top[0], round(top[1], 4)], "cut": cut}


def wikidata(query):
    """Wikidata itself turns away busy shared addresses, such as GitHub's, so a public copy of it is asked next."""
    for site in ("https://query.wikidata.org/sparql?format=json&query=", "https://qlever.dev/api/wikidata?query=", "https://qlever.cs.uni-freiburg.de/api/wikidata?query="):
        try:
            request = urllib.request.Request(site + quote(query), headers={"User-Agent": "stock-bot-scan/1.0 (personal page)", "Accept": "application/sparql-results+json"})
            with urllib.request.urlopen(request, timeout=90) as answer:
                return json.load(answer)["results"]["bindings"]
        except Exception as error:
            print(f"wikidata: {urlparse(site).hostname} {type(error).__name__} {str(error)[:100]}")
    return None


def collect_starts(companies):
    """When each chief executive took over, from Wikidata. Used only where it names the same person as Yahoo and knows at least the month."""
    path = WORK / "starts-2.json"
    rows = wikidata("""PREFIX wd: <http://www.wikidata.org/entity/> PREFIX p: <http://www.wikidata.org/prop/> PREFIX ps: <http://www.wikidata.org/prop/statement/>
      PREFIX pq: <http://www.wikidata.org/prop/qualifier/> PREFIX pqv: <http://www.wikidata.org/prop/qualifier/value/> PREFIX wikibase: <http://wikiba.se/ontology#> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
      SELECT ?ticker ?ceoLabel ?start ?precision WHERE {
      VALUES ?exchange { EXCHANGES } ?company p:P414 ?listing. ?listing ps:P414 ?exchange. ?listing pq:P249 ?ticker.
      ?company p:P169 ?job. ?job ps:P169 ?ceo. ?job pqv:P580 ?when. ?when wikibase:timeValue ?start. ?when wikibase:timePrecision ?precision.
      ?ceo rdfs:label ?ceoLabel. FILTER(LANG(?ceoLabel) = "en" || LANG(?ceoLabel) = "mul") FILTER NOT EXISTS { ?job pq:P582 ?end } }""".replace("EXCHANGES", "wd:Q1407995" if TR else "wd:Q13677 wd:Q82059"))
    if rows is None and path.exists():
        return
    family = lambda name: re.sub(r"[^a-z ]", "", folded(re.sub(r",? (Jr|Sr|II|III|IV)\.?$", "", name))).split()[-1:]
    out = {}
    for x in rows or []:
        t, name, start = x["ticker"]["value"].removesuffix(".IS") + ".IS" if TR else x["ticker"]["value"].replace(".", "-"), x["ceoLabel"]["value"], x["start"]["value"][:10]
        for boss in (companies.get(t) or {}).get("Bosses") or []:
            if family(boss) and family(boss) == family(name) and int(x["precision"]["value"]) >= 10:
                out.setdefault(t, {})[boss] = min(start, out.get(t, {}).get(boss, "9999"))
    # Well-known ones that Wikidata misses or has wrong, typed by hand. A new name at Yahoo switches the line off.
    for t, (name, start, *_) in json.loads((HERE / "bosses.json").read_text()).items():
        for boss in (companies.get(t) or {}).get("Bosses") or []:
            if name in boss:
                out[t] = {boss: start}
    print("starts this year:", {t: x for t, x in out.items() if max(x.values()) > "2026"})
    if out:
        path.write_text(json.dumps(out))
    named = sum(bool((companies.get(t) or {}).get("Bosses")) for t in STOCKS)
    print(f"starts: {len(rows or [])} rows, {len(out)} matched, {named} of {len(STOCKS)} with a chief executive", {t: out[t] for t in FAMOUS if t in out}, "no match:", {t: (companies.get(t) or {}).get("Bosses") for t in FAMOUS if t not in out})


FAMOUS = "AAPL MSFT NVDA GOOGL AMZN META TSLA NFLX WMT COST DIS NKE SBUX MCD KO PEP JPM BAC V MA INTC AMD ORCL IBM CRM BA GM F UBER ABNB T VZ LLY PFE JNJ XOM CVX HD TGT PLTR SPCX ANT".split()


def daily_moves(series, reports):
    """Two sizes, from the past year of daily moves: two out of three days stay under the first, 19 out of 20 under the second.
    And the move on the first trading day after each earnings report, newest first. A day that is not over is left out."""
    days = [(d.strftime("%Y-%m-%d"), float(v)) for d, v in series.items()][-560:]
    moves = {b[0]: b[1] / a[1] - 1 for a, b in zip(days, days[1:]) if not TR or .75 < b[1] / a[1] < 1.32}
    sizes = sorted(abs(m) for m in list(moves.values())[-252:])
    today = datetime.now(ZONE)
    over = today.strftime("%Y-%m-%d") if today.hour >= (19 if TR else 17) else (today - timedelta(days=1)).strftime("%Y-%m-%d")
    reacts = []
    for day, _, _, when in reports or []:
        first = next((d for d in moves if (d > day if when == "after" else d >= day)), None) if when and day >= days[0][0] else None
        if first and first <= over:
            reacts.append([day, first, round(moves[first], 4)])
    return {"usual": [round(sizes[int(len(sizes) * k)], 4) for k in (.667, .95)] if len(sizes) >= 60 else None, "reacts": reacts}


TWINS = [{"GOOG", "GOOGL"}, {"FOX", "FOXA"}, {"NWS", "NWSA"}]  # two share classes of one company


def collect_moves(year):
    """The four stocks whose daily moves were most like each stock's over the past year, and on how many days both went the same way."""
    table = pd.DataFrame(year).pct_change(fill_method=None).iloc[1:]
    alike, out = table.corr(min_periods=120), {}
    for t in table:
        near = [x for x in alike[t].drop(t).dropna().sort_values(ascending=False).index if x != "GOOG" and not any({t, x} == pair for pair in TWINS)][:4]
        out[t] = []
        for x in near:
            both = table[[t, x]].dropna()
            both = both[(both[t] != 0) & (both[x] != 0)]
            out[t].append([x, round(float(((both[t] > 0) == (both[x] > 0)).mean()), 3), round(float(alike[t][x]), 3)])
    (WORK / "moves.json").write_text(json.dumps(out))
    print("moves:", {t: out[t] for t in ("AAPL", "KO", "NVDA", "F", "XOM") if t in out})


def collect_falls(mode):
    """Every stock once a day, because a split changes old prices, and on price runs only those we do not have yet."""
    path = WORK / "falls.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    starts = json.loads((WORK / "starts-2.json").read_text()) if (WORK / "starts-2.json").exists() else {}
    names = [t for t in STOCKS if mode == "full" or not (WORK / "moves.json").exists() or t not in old or "reacts" not in old[t] or (t in starts and (old[t].get("boss") or [""])[0] != min(starts[t].values()))]
    names = [BENCH, *names] if names or BENCH not in old else []
    got, year = {}, {}
    told = json.loads((WORK / "reports-3.json").read_text())
    for start in range(0, len(names), 50):
        part = names[start:start + 50]
        try:
            table = yf.download(part, period="max", interval="1d", auto_adjust=False, actions=True, progress=False, threads=6, group_by="ticker")
        except Exception as error:
            print(f"falls: {type(error).__name__} {str(error)[:80]}")
            continue
        for t in part:
            try:
                series = table[t]["Close"].dropna()
            except KeyError:
                continue
            if len(series):
                got[t] = {**past_falls(series), **daily_moves(series, (told.get(t) or {}).get("past"))}
                if t != BENCH:
                    year[t] = series.iloc[-253:]
                first = sorted(set((starts.get(t) or {}).values()))[:1]
                if first and first[0] < (got[t].get("cut") or ""):
                    first = []
                if t == BENCH:  # the market on every day that a chief executive started
                    wanted = {d for x in starts.values() for d in x.values()}
                    keep = [(d.strftime("%Y-%m-%d"), round(float(v), 2)) for d, v in series.items()]
                    got[t]["at"] = {w: next((v for d, v in keep if d >= w), None) for w in wanted}
                elif first:
                    price = next(((d.strftime("%Y-%m-%d"), round(float(v), 4)) for d, v in series.items() if d.strftime("%Y-%m-%d") >= first[0]), None)
                    got[t]["boss"] = [first[0], *price] if price else None
                splits = table[t]["Stock Splits"].dropna() if "Stock Splits" in table[t] else []
                year_ago = datetime.now() - timedelta(days=400)
                got[t]["splits"] = [[d.strftime("%Y-%m-%d"), round(float(v), 4)] for d, v in (splits.items() if len(splits) else []) if v and d.to_pydatetime().replace(tzinfo=None) > year_ago]
        time.sleep(1)
    path.write_text(json.dumps({**old, **got}))
    if len(year) > len(STOCKS) * .8:
        collect_moves(year)
    print(f"falls: {len(got)} of {len(names)}", {t: got[t] for t in (BENCH, "AAPL", "NVDA", "KO", "GE", "ANT") if t in got})


def owners(ticker):
    """Shares held by the company's own people and by funds, and the biggest funds. None when Yahoo will not answer."""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info or {}
        if not info.get("longName") and not info.get("shortName"):
            return None
        table = stock.institutional_holders
        top = [] if table is None or table.empty else [[str(x["Holder"]), round(float(x["pctHeld"]), 4)] for x in table.to_dict("records") if clean(x.get("pctHeld"))]
        return {"in": clean(info.get("heldPercentInsiders")), "fund": clean(info.get("heldPercentInstitutions")), "home": info.get("country"), "top": sorted(top, key=lambda x: -x[1])[:5]}
    except Exception as error:
        print(f"owners {ticker}: {type(error).__name__} {str(error)[:80]}")
        return None


def bare_name(name):
    """A company's name without its legal ending, to recognise it in a fund's own list."""
    words = re.sub(r"[^a-z0-9 ]", " ", folded(re.sub(r"[.'’]", "", name)).replace("&", " and ")).split()
    ending = {"the", "inc", "incorporated", "corp", "corporation", "co", "company", "companies", "plc", "ltd", "limited", "nv", "sa", "se", "ag", "ab", "lp", "llc", "class", "cl", "a", "b", "c", "adr", "ads", "sponsored", "ordinary", "common", "shares", "share", "stock", "and"}
    return " ".join(w for w in words if w not in ending)


def fetched(url, agent="Mozilla/5.0"):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent}), timeout=40) as answer:
        return answer.read()


def state_street(ticker):
    """(date, [[name, ticker, cusip, percent], ...]) from the list State Street publishes every day for its own funds."""
    rows = pd.read_excel(io.BytesIO(fetched(f"https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{ticker.lower()}.xlsx")), header=None, dtype=str).values.tolist()
    head = next(i for i, x in enumerate(rows) if x[0] == "Name")
    at = {name: i for i, name in enumerate(rows[head])}
    day = datetime.strptime(next(x[1] for x in rows[:head] if str(x[0]).startswith("Holdings")).removeprefix("As of ").strip(), "%d-%b-%Y").strftime("%Y-%m-%d")
    pick = lambda x, key: "" if pd.isna(x[at[key]]) else str(x[at[key]]).strip()
    return day, [[pick(x, "Name"), pick(x, "Ticker").replace(".", "-"), pick(x, "Identifier"), float(x[at["Weight"]])] for x in rows[head + 1:] if len(x) > at["Weight"] and re.fullmatch(r"-?[\d.]+(e-?\d+)?", str(x[at["Weight"]]), re.I) and pick(x, "Name")]


def official(series):
    """(date, holdings, kinds) from the fund's latest report to the SEC. Funds send one every three months, and it is public about 60 days later."""
    agent = "stock-bot-scan/1.0"
    found = fetched(f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={series}&type=NPORT-P&dateb=&owner=include&count=10&output=atom", agent).decode("latin-1")
    root = ET.fromstring(fetched(re.search(r"<filing-href>(.*?)</filing-href>", found)[1].rsplit("/", 1)[0] + "/primary_doc.xml", agent))
    n, out, kinds = {"n": "http://www.sec.gov/edgar/nport"}, [], {}
    for x in root.iterfind(".//n:invstOrSec", n):
        issuer, part = x.findtext("n:issuerCat", "", n), float(x.findtext("n:pctVal", "0", n))
        if issuer == "RF":
            continue  # its own cash, parked in another fund
        kind = {"UST": "gov", "USGA": "home", "USGSE": "home", "CORP": "firms"}.get(issuer, "other")
        kinds[kind] = kinds.get(kind, 0) + part
        out.append([x.findtext("n:name", "", n), "", x.findtext("n:cusip", "", n), part])
    return root.findtext(".//n:repPdDate", "", n), out, kinds


def fund_figures(ticker):
    try:
        stock = yf.Ticker(ticker)
        info, share = stock.info or {}, lambda key: clean(info.get(key))
        if share("netExpenseRatio") is None:
            return None
        try:
            sectors = {k: round(float(v), 4) for k, v in stock.funds_data.sector_weightings.items() if v}
        except Exception:
            sectors = {}
        return {"fee": round(share("netExpenseRatio") / 100, 6), "size": share("totalAssets"), "yield": share("yield"), "y3": share("threeYearAverageReturn"), "y5": share("fiveYearAverageReturn"), "by": info.get("fundFamily"), "name": info.get("longName"),
                "since": info.get("fundInceptionDate") and datetime.fromtimestamp(info["fundInceptionDate"], timezone.utc).strftime("%Y-%m-%d"), "sectors": sectors}
    except Exception as error:
        print(f"fund {ticker}: {type(error).__name__} {str(error)[:80]}")
        return None


def collect_funds(mode, companies):
    """Fees and figures daily; what is inside once a week, because most funds only report it every three months."""
    path = WORK / "funds.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    names = FUNDS if mode == "full" else [t for t in FUNDS if t not in old]
    if not names:
        return
    if TR:
        return collect_turkish_funds(path, old, names)
    with ThreadPoolExecutor(4) as pool:
        for t, got in zip(names, pool.map(fund_figures, names)):
            if got:
                old[t] = {**old.get(t, {}), **got}
    week = time.time() - 6 * 86400
    due = [t for t in names if t in old and old[t].get("read", 0) < week and t not in ("GLD", "SLV", "IBIT")]
    try:
        # Reports name a company by its CUSIP number. State Street's lists give the ticker for about 1,500 of them
        known = {}
        for own in ("SPTM", "SPY"):
            known.update({x[2]: x[1] for x in state_street(own)[1] if x[1] and x[1] != "-"})
        by_name = {bare_name(companies.get(t, {}).get("Name") or t): t for t in reversed(STOCKS)}
        series = {x[3]: x[1] for x in json.loads(fetched("https://www.sec.gov/files/company_tickers_mf.json", "stock-bot-scan/1.0"))["data"]}
    except Exception as error:
        print(f"fund lists: {type(error).__name__} {str(error)[:80]}")
        due = []
    ours = set(STOCKS)
    for t in due:
        try:
            if t in ("SPY", "DIA", "SPYM") or t.startswith("XL"):
                (day, held), kinds = state_street(t), {}
                held = [x for x in held if x[1] and x[1] != "-" or x[3] > .05]
            else:
                day, held, kinds = official(series[t])
            inside, top = {}, []
            for name, ticker, cusip, part in sorted(held, key=lambda x: -x[3]):
                code = ticker or known.get(cusip) or by_name.get(bare_name(name))
                if code in ours:
                    inside[code] = round(inside.get(code, 0) + part / 100, 6)
                if len(top) < 10:
                    top.append([code if code in ours else None, name, round(part / 100, 5)])
            old[t].update({"read": int(time.time()), "day": day, "n": len(held), "top": top, "in": inside, "kinds": {k: round(v / 100, 4) for k, v in kinds.items()}})
            time.sleep(.3)
        except Exception as error:
            print(f"inside {t}: {type(error).__name__} {str(error)[:100]}")
    path.write_text(json.dumps({t: v for t, v in old.items() if t in FUNDS}, separators=(",", ":")))
    print(f"funds: {len(old)} of {len(FUNDS)}, read {len(due)},", {t: (v.get("fee"), v.get("day"), v.get("n"), len(v.get("in", {})), round(sum(v.get("in", {}).values()), 2)) for t, v in old.items()})


def collect_turkish_funds(path, old, names):
    """Members of the index a fund follows from Borsa Istanbul (without weights), and the yearly fee from the official disclosure site, KAP."""
    facts, members = json.loads((HERE / "funds.json").read_text()), {}
    try:
        for line in fetched("https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv").decode("utf-8", "replace").splitlines()[2:]:
            x = line.split(";")
            if len(x) > 5:
                members.setdefault(x[2], []).append(x[0].removesuffix(".E") + ".IS")
    except Exception as error:
        print(f"index members: {type(error).__name__} {str(error)[:80]}")
    try:
        page = fetched("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode("utf-8", "replace").replace('\\"', '"')
        title = dict(re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)"', page))
    except Exception as error:
        title = {}
        print(f"fund names: {type(error).__name__} {str(error)[:80]}")
    for t in names:
        code = t.removesuffix(".IS")
        now = old.setdefault(t, {})
        index = facts.get(code, [None, None, None])[2]
        if index and members.get(index):
            now.update({"in": members[index], "n": len(members[index])})
        if code in title:
            try:
                now["by"] = title[code].split(" PORTFÖY")[0]
                slug = re.sub(r"[^a-z0-9]+", "-", folded(f"{code} {title[code]}")).strip("-")
                text = fetched(f"https://www.kap.org.tr/tr/fon-bilgileri/genel/{slug}").decode("utf-8", "replace").replace('\\"', '"')
                fees = [float(v.replace(",", ".")) for v in re.findall(r'"uygulananYonetimUcretiOranYillikYuzde":"?([\d.,]+)', text)]
                if fees and 0 < fees[-1] < 6:
                    now["fee"] = round(fees[-1] / 100, 6)
                else:
                    print(f"fee {code}: {fees}")
            except Exception as error:
                print(f"fee {code}: {type(error).__name__} {str(error)[:80]}")
            time.sleep(.5)
    path.write_text(json.dumps({t: v for t, v in old.items() if t in FUNDS}, separators=(",", ":")))
    print(f"funds: {len(old)}", {t: (v.get("fee"), v.get("n"), v.get("by")) for t, v in old.items()})


def collect_owners(mode):
    """Funds only report every three months, so the daily full scan renews the fifth with the oldest answer."""
    path = WORK / "owners.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    fresh = [t for t in STOCKS if t not in old]
    names = fresh if mode != "full" else fresh + sorted((t for t in STOCKS if t in old), key=lambda t: old[t]["at"])[:len(STOCKS) // 5]
    names = names if not old or mode == "full" else names[:60]
    with ThreadPoolExecutor(4) as pool:
        got = {t: {"at": int(time.time() * 1000), **o} for t, o in zip(names, pool.map(owners, names)) if o}
    path.write_text(json.dumps({**old, **got}))
    print(f"owners: {len(got)} of {len(names)}", {t: got[t] for t in ("AAPL", "WMT", "TSM", "TSLA", "SPCX") if t in got})


def reports(ticker):
    """The days of the past earnings reports of about two years, with profit per share and what was expected, and the next expected day."""
    try:
        table = yf.Ticker(ticker).get_earnings_dates(limit=16)
        if table is None or table.empty:
            return {"past": [], "next": None}
        if TR:
            table.index = table.index.tz_convert(ZONE)
        rows = [(d, clean(x.get("Reported EPS")), clean(x.get("EPS Estimate"))) for d, x in table.iterrows()]
        now = datetime.now(timezone.utc)
        opens, closes = (600, 1080) if TR else (570, 960)  # minutes after midnight, on the exchange's own clock
        when = lambda d: "after" if d.hour * 60 + d.minute >= closes else "before" if d.hour * 60 + d.minute <= opens and d.hour else None
        past = {d.strftime("%Y-%m-%d"): [d.strftime("%Y-%m-%d"), real, want, when(d)] for d, real, want in rows if d <= now and real is not None and (now - d).days < 760}
        ahead = [d.timestamp() for d, _, _ in rows if d > now]
        return {"past": sorted(past.values(), reverse=True), "next": min(ahead) if ahead else None}
    except Exception as error:
        print(f"reports {ticker}: {type(error).__name__} {str(error)[:80]}")
        return None


def collect_reports(mode):
    """Asked again once a report was due, or after a month."""
    path = WORK / "reports-3.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    now = time.time()
    due = [t for t in STOCKS if t in old and (now - old[t]["at"] / 1000 > 30 * 86400 or (old[t]["next"] and old[t]["next"] + 43200 < now))]
    fresh = [t for t in STOCKS if t not in old]
    names = fresh + due if mode == "full" or not old else fresh[:60]
    with ThreadPoolExecutor(4) as pool:
        got = {t: {"at": int(now * 1000), **x} for t, x in zip(names, pool.map(reports, names)) if x}
    path.write_text(json.dumps({**old, **got}))
    print(f"reports: {len(got)} of {len(names)}, {sum(bool(x['past']) for x in got.values())} with dates", {t: got[t] for t in ("AAPL", "TSM") if t in got})


SITES = {"GOOGL": "https://google.com", "GOOG": "https://google.com"}  # where the listed site is not the one people know


def blown_up(grey):
    """True for a tiny icon that was only enlarged: many shades, yet the picture changes at just a few lines."""
    def steps(image):
        rows = [image.crop((0, y, image.width, y + 1)).tobytes() for y in range(image.height)]
        return sum(a != b for a, b in zip(rows, rows[1:]))
    return len(grey.getcolors(256)) > 8 and max(steps(grey), steps(grey.transpose(Image.Transpose.ROTATE_90))) <= 32


def icon_at(url, least=40):
    """A sharp enough icon from this address, on white, or None."""
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=10) as r:
            icon = Image.open(io.BytesIO(r.read(2_000_000))).convert("RGBA")
    except Exception:
        return None
    if min(icon.size) < least:
        return None
    flat = Image.new("RGBA", icon.size, "white")
    flat.alpha_composite(icon)
    grey = flat.convert("L")
    low, high = grey.getextrema()
    if high - low < 30 or blown_up(grey):
        return None
    return ImageOps.autocontrast(grey)


def logo(ticker, site):
    """Save the company's icon as a small grey picture that fits a circle. False when there is no usable one."""
    host = urlparse(SITES.get(ticker) or site or "").hostname
    if not host or ticker in ("MO", "PG", "LHX"):  # their sites only offer a blurred icon
        return False
    bare = host.removeprefix("www.")
    found = f"https://t1.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL&size=128&url={quote('https://' + host, safe='')}"
    grey = icon_at(found)
    for url in (f"https://www.{bare}/apple-touch-icon.png", f"https://{bare}/apple-touch-icon.png", f"https://icons.duckduckgo.com/ip3/{bare}.ico"):
        grey = grey or icon_at(url)
    grey = grey or icon_at(found, 32)  # a little soft, but better than a letter
    if not grey:
        return False
    w, h = grey.size
    corners = [grey.getpixel(at) for at in ((1, 1), (w - 2, 1), (1, h - 2), (w - 2, h - 2))]
    filled = max(corners) < 215 and max(corners) - min(corners) < 40  # a solid square: let its colour fill the circle
    round_one = Image.new("L", (96, 96), sum(corners) // 4 if filled else 255)
    art = ImageOps.contain(grey, (72, 72) if filled else (62, 62))
    round_one.paste(art, ((96 - art.width) // 2, (96 - art.height) // 2))
    round_one.quantize(16).save(LOGOS / f"{ticker}.png")
    return True


def collect_logos(companies):
    """Fetch the logos we do not have yet. A company without one is tried again after a month."""
    LOGOS.mkdir(exist_ok=True)
    path = LOGOS / "none.json"
    none = json.loads(path.read_text()) if path.exists() else {}
    todo = [t for t in STOCKS if (companies.get(t) or {}).get("Website") and not (LOGOS / f"{t}.png").exists() and time.time() - none.get(t, 0) > 30 * 86400]
    with ThreadPoolExecutor(16) as pool:
        for t, ok in zip(todo, pool.map(lambda t: logo(t, companies[t]["Website"]), todo)):
            if not ok:
                none[t] = int(time.time())
    path.write_text(json.dumps(none))
    print(f"logos: tried {len(todo)}, have {len(list(LOGOS.glob('*.png')))}")


def main(mode):
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / "raw.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    names = STOCKS + FUNDS
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    daily = all_closes(names, period="7d", interval="1d")
    indexes = {**old.get("indexes", {}), **all_closes(INDEXES, period="3mo", interval="1d")}
    last = last_trades(names if TR else names + INDEXES)
    print(f"last trades: {len(last)}, {sum(t in daily and d > daily[t][0][0] for t, (d, _) in last.items())} newer than the daily table")
    live = collect_live([*dict.fromkeys(names + INDEXES)])
    daily, indexes = (restored(with_yesterday(with_last(bars, last), live), old.get(name, {})) for name, bars in (("daily", daily), ("indexes", indexes)))
    print("indexes:", {t: b[0] for t, b in indexes.items()})
    # The year of weekly prices only needs fetching once a day; its newest point follows today's price.
    # On a Monday, bars saved before the market opened still end with last week, so they are fetched again.
    monday = datetime.fromisoformat(daily[LEAD][0][0]) if LEAD in daily else datetime.now()
    monday = (monday - timedelta(days=monday.weekday())).strftime("%Y-%m-%d")
    current = old.get("weekly", {}).get(LEAD, [[""]])[0][0] >= monday
    kept = WORK / "candles.json"
    reuse = mode == "prices" and kept.exists() and old.get("weekly_day") == today and current and all(t in old.get("weekly", {}) for t in daily)
    candles = {}
    weekly = old["weekly"] if reuse else all_closes(names, candles=candles, period="14mo", interval="1wk")
    if len(candles) > len(names) * .8:
        kept.write_text(json.dumps(candles, separators=(",", ":")))
    for t in weekly:
        if t in daily:
            weekly[t][0][1] = daily[t][0][1]
    print(f"prices: {len(weekly)} weekly, {len(daily)} daily, of {len(names)}")
    if LEAD not in weekly or LEAD not in daily or min(len(weekly), len(daily)) < len(names) * .8:
        sys.exit("Too few prices came back, so nothing was changed.")

    companies, figures_at = old.get("companies", {}), old.get("figures_at")
    if mode == "full" or not companies:
        with ThreadPoolExecutor(4) as pool:
            fresh = {t: c for t, c in zip(names, pool.map(company, names)) if c}
        got = sum(t in fresh for t in STOCKS)
        print(f"company figures: {got} of {len(STOCKS)}")
        print(f"earnings dates: {sum(bool(c.get('NextEarnings')) for c in fresh.values())}")
        companies = {**companies, **fresh}
        if got >= len(STOCKS) * .8:
            figures_at = int(time.time() * 1000)
        elif sum(t in companies for t in STOCKS) < len(STOCKS) * .8:
            sys.exit("Too few company figures came back, so nothing was changed.")

    path.write_text(json.dumps({
        "at": int(time.time() * 1000), "shown": SHOWN if TR else {}, "figures_at": figures_at, "weekly_day": today, "funds": FUNDS, "indexes": indexes, "companies": companies,
        "weekly": {**{t: b for t, b in old.get("weekly", {}).items() if t in names}, **weekly},
        "daily": {**{t: b for t, b in old.get("daily", {}).items() if t in names}, **daily},
    }))
    collect_news(mode)
    collect_insiders(mode)
    if mode == "full" or not (WORK / "starts-2.json").exists():
        collect_starts(companies)
    collect_reports(mode)
    collect_falls(mode)
    collect_owners(mode)
    collect_funds(mode, companies)
    collect_ipos()
    collect_logos(companies)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "full")
