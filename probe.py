import time, json, collections
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor as P
from yfinance.data import YfData
Y=YfData()
stocks=[l.split()[0].split('|')[0].strip(',') for l in open('scan/stocks.txt') if l.strip() and l[0]!='#']+['SPY','QQQ','DIA']
try: tr=[l.split('|')[0].strip()+'.IS' for l in open('scan/tr/stocks.txt') if l.strip() and l[0]!='#']
except Exception: tr=['THYAO.IS','ORGE.IS','XU100.IS','GARAN.IS']
def one(a):
    s,r,i=a
    try:
        return s,Y.get_raw_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}",params={"range":r,"interval":i,"includePrePost":"false"})["chart"]["result"][0]
    except Exception as e: return s,type(e).__name__+str(e)[:70]
f=lambda x: datetime.fromtimestamp(x,timezone.utc).strftime("%d %H:%M:%S")
def show(s,q):
    ts=q.get('timestamp') or []; z=q['indicators']['quote'][0]
    print(s,len(ts),{k:sum(x is None for x in v) for k,v in z.items()},f(ts[0]),f(ts[-1]))
    for i in (0,1,len(ts)//2,-2,-1): print("   ",f(ts[i]),{k:v[i] for k,v in z.items()})
for s,r,i in [('AAPL','1d','1m'),('AAPL','5d','15m'),('AAPL','1y','1wk'),('SPY','1d','1m'),('THYAO.IS','1d','1m'),('ORGE.IS','1d','1m'),('XU100.IS','1d','1m'),('XU100.IS','5d','15m')]:
    s2,q=one((s,r,i)); print(r,i); show(s,q) if isinstance(q,dict) else print(s,q)
for n,lst,r,i in ((16,stocks,'1d','1m'),(16,stocks,'5d','15m'),(16,tr,'1d','1m'),(16,tr,'5d','15m'),(16,stocks,'1d','1m')):
    t=time.time(); x=list(P(n).map(one,[(s,r,i) for s in lst])); print(n,r,i,len(lst),"ok",sum(isinstance(q,dict) for _,q in x),"%.1fs"%(time.time()-t),collections.Counter(q for _,q in x if isinstance(q,str)).most_common(3))
