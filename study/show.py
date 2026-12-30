"""Prints the material short enough to read: python study/show.py us AAPL,MSFT"""
import glob, json, sys, statistics as st
market, want = sys.argv[1], sys.argv[2].split(",")
d = {}
for f in glob.glob(f"study/out/{market}-*.json"): d.update(json.load(open(f)))
def m(v):
    if v is None: return "-"
    a = abs(v)
    return f"{v/1e12:.2f}T" if a >= 1e12 else f"{v/1e9:.1f}B" if a >= 1e9 else f"{v/1e6:.0f}M" if a >= 1e6 else f"{v:.3g}" if a < 1000 else f"{v:.0f}"
p = lambda v: "-" if v is None else f"{v*100:.0f}%"
def rank(vals, v): return None if v is None else sum(x < v for x in vals) / max(1, len(vals)) * 10
def feat(x):
    i, q = x["i"], list(x.get("q", {}).values()); g = i["revenueGrowth"]; e = i["earningsQuarterlyGrowth"]; est = x.get("est", {}).get("+1y") or [None]*7; e0 = x.get("est", {}).get("0y") or [None]*7
    rev = est[0]/est[6]-1 if est[0] and est[6] and est[6] > 0 else None
    pos = [a[3] for a in x.get("y", {}).values() if a[3] is not None]
    return dict(om=i["operatingMargins"], nm=i["profitMargins"], roe=i["returnOnEquity"], cap=i["marketCap"], ok=sum(v > 0 for v in pos)/len(pos)*1.0 if pos else None, g=g, e=e, rev=rev, eg=(est[0]/e0[0]-1) if est[0] and e0[0] and e0[0] > 0 else None)
F = {t: feat(x) for t, x in d.items()}
V = {k: [f[k] for f in F.values() if f[k] is not None] for k in ("om","nm","roe","cap","ok","g","e","rev")}
def hint(t, ks):
    v = [rank(V[k], F[t][k]) for k in ks]; v = [a for a in v if a is not None]
    return round(sum(v)/len(v), 1) if v else None
if __name__ == "__main__":
    for t in want:
        x = d.get(t)
        if not x: print("==", t, "NO MATERIAL"); continue
        i, f, e = x["i"], F[t], x.get("est", {}); b, r = hint(t, ("om","nm","roe","cap","ok")), hint(t, ("g","e","rev"))
        eg = f["eg"]; fair = 7 + .8*min(25, max(0, (eg or .05)*100)) + .7*(b or 5)
        cur = "" if i["currency"] == i["financialCurrency"] else f" ACCOUNTS IN {i['financialCurrency']}"
        print(f"== {t} {x['n']} | {i['industry']} | px {i['currentPrice']} cap {m(i['marketCap'])}{cur} | PE fwd {i['forwardPE']} tr {i['trailingPE']} PB {i['priceToBook']} | eps ttm {i['trailingEps']} | fair~{fair:.0f} hint b{b} r{r} | margins g{p(i['grossMargins'])} o{p(i['operatingMargins'])} n{p(i['profitMargins'])} roe{p(i['returnOnEquity'])} | cash {m(i['totalCash'])} debt {m(i['totalDebt'])} ebitda {m(i['ebitda'])} | div {i['dividendYield']}% | tgt {i['targetLowPrice']}/{i['targetMeanPrice']}/{i['targetHighPrice']} n{i['numberOfAnalystOpinions']} | yr {p(i['52WeekChange'])} range {i['fiftyTwoWeekLow']}-{i['fiftyTwoWeekHigh']}")
        if market == "tr" or (i["marketCap"] or 0) < 3e10: print("  what:", (i["longBusinessSummary"] or "")[:260])
        print("  est", " ".join(f"{k}:{v[0]}({v[1]}-{v[2]}) 90d {v[6]} salesg {p(v[5])};" for k, v in e.items()))
        cq = x.get("cq", {})
        print("  q s/op/ni/fcf", " ".join(f"{k[2:7]}:{m(v[0])}/{m(v[2])}/{m(v[3])}/{m((cq.get(k) or [None])[0])}" for k, v in x.get("q", {}).items()), "| y", " ".join(f"{k[2:4]}:{m(v[0])}/{m(v[3])}/{m((x.get('cy', {}).get(k) or [None])[0])}" for k, v in x.get("y", {}).items()))
        s = x.get("sec") or {}
        if s.get("notices"): print("  8-K", "; ".join(f"{a[5:]} {b} {c}" for a, b, c in s["notices"]))
        if s.get("ahead"): print(f"  ahead({s['day']}):", s["ahead"][:380])
        elif s.get("lead"): print(f"  lead({s['day']}):", s["lead"][:160])
        seen = []
        NOISE = __import__("re").compile(r"^(Prediction|Is |Should|Could|Can |Will |Where |What to|Here|How |\\$|If You|\\d+ )|vs\\.|better buy|price target|undervalued|overvalued|fair value|bullish or bearish|should you|buy now|a buy|forecast|by the end of|worth this|attracting investor|trending stock|what you should know|bigger fall|outpaced|stock market today|hedge fund|years ago|valuation|stock price and data|investor letter|outperforms? competitors|underperforms?|for 2027\\?|retire|\\$1,000|\\$10,000", __import__("re").I)
        def new(a):
            if NOISE.search(a): return False
            w = set(a.lower().split())
            if any(len(w & o) > .6*len(w) for o in seen): return False
            seen.append(w); return True
        k = 0
        for n, a in enumerate(x.get("yn", [])):
            if new(a[1]) and k < 3: k += 1; print(f"  y{n} {a[0][5:]} {a[2][:12]}: {a[1][:120]} // {a[4][:120]}")
        k = 0
        for n, a in enumerate(x.get("gn", [])):
            if new(a[1]) and k < (14 if market == "tr" else 6): k += 1; print(f"  g{n} {a[0][5:]} {a[2][:12]}: {a[1][:115]}")
