"""Past prices and past company reports for testing the scoring rules. Every reported number keeps the day it was filed."""
import glob, gzip, json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
import yfinance as yf

AGENT = "stock-bot-scan/1.0"
TAGS = {
    "rev": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax", "RevenuesNetOfInterestExpense", "SalesRevenueGoodsNet", "RealEstateRevenueNet", "RegulatedAndUnregulatedOperatingRevenue", "ElectricUtilityRevenue", "InterestAndDividendIncomeOperating", "NoninterestIncome", "PremiumsEarnedNet"],
    "ni": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    "op": ["OperatingIncomeLoss", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments", "IncomeLossFromContinuingOperationsBeforeIncomeTaxesDomestic"],
    "eps": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
    "assets": ["Assets"], "equity": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet", "DepreciationAndAmortization", "Depreciation"],
    "debt": ["LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtAndCapitalLeaseObligations"], "debtnow": ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"],
    "shares": ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted", "WeightedAverageNumberOfSharesOutstandingBasic"],
}


def get(url):
    for wait in (0, 2, 10, 30):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Encoding": "gzip"}), timeout=60) as a:
                raw = a.read()
                return json.loads(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            last = e
        except Exception as e:
            last = e
    print("failed", url, last)
    return None


def company(item):
    ticker, cik = item
    d, s = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"), get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    time.sleep(.3)
    if not d:
        return ticker, None
    gaap, out = d["facts"].get("us-gaap", {}), {}
    for key, tags in TAGS.items():
        out[key] = {}
        for tag in tags:
            for unit, rows in gaap.get(tag, {}).get("units", {}).items():
                if unit in ("USD", "shares", "USD/shares"):
                    seen = {}  # the first time each number was filed, and every time it was changed later
                    for r in sorted(rows, key=lambda r: r["filed"]):
                        k = (r.get("start"), r["end"])
                        if not seen.get(k) or seen[k][-1][1] != r["val"]:
                            seen.setdefault(k, []).append([r["filed"], r["val"]])
                    out[key][tag] = [[a, b, v] for (a, b), v in seen.items()]
    s = s or {}
    return ticker, {"cik": cik, "name": s.get("name") or d.get("entityName"), "former": [n["name"] for n in s.get("formerNames", [])], "sic": s.get("sic"), "kind": s.get("sicDescription"), "facts": out}


universe = json.load(open("backtest/universe.json"))
tickers = sorted({u["last"].replace(".", "-") for u in universe})
listed = {x["ticker"]: x["cik_str"] for x in get("https://www.sec.gov/files/company_tickers.json").values()}
print(len(tickers), "tickers,", sum(t in listed for t in tickers), "known to the SEC today")

# A second pass for the reports the SEC turned away the first time: one at a time, with a pause
if glob.glob("backtest/facts.part.*"):
    old = json.loads(gzip.decompress(b"".join(open(f, "rb").read() for f in sorted(glob.glob("backtest/facts.part.*")))))
    have = json.loads(gzip.decompress(b"".join(open(f, "rb").read() for f in sorted(glob.glob("backtest/prices.part.*")))))
    for t in [t for t in have if t in listed and (t not in old or not old[t]["sic"])]:
        time.sleep(2)
        f = company((t, listed[t]))[1]
        print(t, bool(f), flush=True)
        if f:
            old[t] = f
    print(len(old), "with reports")
    with gzip.open("backtest/facts.json.gz", "wt", compresslevel=9) as f:
        json.dump(old, f, separators=(",", ":"))
    sys.exit()

prices = {}
for i in range(0, len(tickers), 60):
    part = tickers[i:i + 60]
    p = yf.download(part + ["SPY", "RSP"], start="2008-06-01", interval="1d", auto_adjust=False, actions=True, progress=False, threads=True, group_by="ticker")
    for t in part + ["SPY", "RSP"]:
        if t not in p.columns.get_level_values(0):
            continue
        q = p[t].dropna(subset=["Close"])
        if len(q) < 30:
            continue
        splits = [[d.strftime("%Y-%m-%d"), float(v)] for d, v in q["Stock Splits"].items() if v]
        prices[t] = {"from": q.index[0].strftime("%Y-%m-%d"), "splits": splits, "rows": [[d.strftime("%Y%m%d"), float(f"{c:.6g}"), float(f"{a:.6g}")] for d, c, a in zip(q.index, q["Close"], q["Adj Close"])]}
    print(i, len(prices), flush=True)
    time.sleep(2)

facts = {}
with ThreadPoolExecutor(3) as pool:
    for t, f in pool.map(company, [(t, listed[t]) for t in tickers if t in listed]):
        if f:
            facts[t] = f
print(len(prices), "with prices,", len(facts), "with reports")
for name, data in (("prices", prices), ("facts", facts)):
    with gzip.open(f"backtest/{name}.json.gz", "wt", compresslevel=9) as f:
        json.dump(data, f, separators=(",", ":"))
