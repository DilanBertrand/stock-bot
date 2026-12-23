import io,json,re,urllib.request,time
from concurrent.futures import ThreadPoolExecutor as P
import yfinance as yf, pandas as pd
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
def get(u,h=UA):
    return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30).read()
t=get("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode('utf-8','replace').replace('\\"','"')
f=dict((m[0],(m[1],m[2])) for m in re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"(.*?)","fundType":"BYF".*?"fundOid":"?|$',t) if m and m[0]) if False else {}
for m in re.finditer(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)","fundType":"BYF","fundClass":"([^"]*)"',t): f[m[1]]=(m[2],m[3])
print(len(f)); codes=sorted(f)
d=yf.download([c+".IS" for c in codes],period="14mo",interval="1wk",auto_adjust=True,progress=False,group_by="ticker",threads=6)
v=yf.download([c+".IS" for c in codes],period="1mo",interval="1d",auto_adjust=True,progress=False,group_by="ticker",threads=6)
for c in codes:
    try: s=d[c+".IS"]["Close"].dropna(); q=v[c+".IS"].dropna(); print(c,f[c],len(s),round(float(s.iloc[0]),2) if len(s) else '',round(float(s.iloc[-1]),2) if len(s) else '',"tl/day",int((q.Close*q.Volume).mean()) if len(q) else 0,len(q))
    except Exception as e: print(c,f[c],repr(e)[:40])
try:
    x=pd.read_excel(io.BytesIO(get("https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx")),header=None); print(x.head(8).to_string()); print(len(x))
except Exception as e: print(repr(e))
for t2 in("sptm","dia","xlk","spym","splg","mdy"):
    try: print(t2,len(get(f"https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{t2}.xlsx")))
    except Exception as e: print(t2,repr(e)[:80])
j=json.loads(get("https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/QQQM/holdings/fund?idType=ticker&interval=monthly&productType=ETF")); print(j['effectiveDate'],json.dumps(j['holdings'][0]))
m={r[3]:r for r in json.loads(get("https://www.sec.gov/files/company_tickers_mf.json",{"User-Agent":"stock-bot-scan/1.0"}))['data']}
fs=[l.strip() for l in open('scan/funds.txt') if l.strip()]+"VNQ VGT RSP VIG SGOV XLU XLC".split()
print("not in sec",[t for t in fs if t not in m])
b=get("https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv").decode('utf-8','replace'); import collections
c=collections.defaultdict(set); [c[(l.split(';')[2],l.split(';')[3])].add(l.split(';')[0]) for l in b.splitlines()[2:] if l.count(';')>4]
print({k:len(v) for k,v in c.items()})
