import time, json
from datetime import datetime, timezone
from yfinance.data import YfData
Y=YfData()
def go(syms, rng, iv, v="v8"):
    t=time.time()
    try:
        d=Y.get_raw_json(f"https://query1.finance.yahoo.com/{v}/finance/spark", params={"symbols":",".join(syms),"range":rng,"interval":iv})
    except Exception as e:
        print(len(syms),rng,iv,v,type(e).__name__,str(e)[:160]); return
    if v=="v7": print(json.dumps(d)[:500]); return
    print(len(syms),rng,iv,"got",len(d),"%.1fs"%(time.time()-t),len(json.dumps(d))//1024,"KB")
    for s,q in list(d.items())[:3]:
        ts=q.get("timestamp") or []; c=q.get("close") or []
        f=lambda x: datetime.fromtimestamp(x,timezone.utc).strftime("%d %H:%M")
        print("  ",s,len(ts),sum(x is None for x in c),f(ts[0]) if ts else "",f(ts[-1]) if ts else "",c[-3:],{k:v for k,v in q.items() if k not in("timestamp","close")})
print(datetime.now(timezone.utc))
us="AAPL MSFT NVDA AMZN GOOGL META TSLA SPY ANT SPCX BRK-B MU AMD NFLX KO PEP JPM V MA DIS".split()
tr="THYAO.IS GARAN.IS SISE.IS XU100.IS ORGE.IS ASELS.IS CVKMD.IS".split()
go(us,"1d","1m"); go(us+["F","GM","T","VZ","XOM","CVX","WMT","COST","HD","LOW"],"1d","1m"); go(us,"5d","15m"); go(tr,"1d","1m"); go(tr,"5d","15m"); go(["^GSPC","^DJI","SPY"],"1d","1m")
stocks=[l.split()[0].split('|')[0].strip(',') for l in open('scan/stocks.txt') if l.strip() and l[0]!='#']
print(stocks[:5],len(stocks))
t=time.time(); n=0
for i in range(0,len(stocks),20):
    try: n+=len(Y.get_raw_json("https://query1.finance.yahoo.com/v8/finance/spark",params={"symbols":",".join(stocks[i:i+20]),"range":"1d","interval":"1m"}))
    except Exception as e: print(i,type(e).__name__,str(e)[:80])
print("all",n,"%.1fs"%(time.time()-t))
