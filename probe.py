import sys,json,urllib.request as u
if sys.argv[1]!='us': sys.exit()
def g(url):
    try:
        r=u.urlopen(u.Request(url,headers={"User-Agent":"stock-bot-scan/1.0","Accept":"application/json"}),timeout=25); return json.loads(r.read())
    except Exception as e: print("ERR",url[:80],e, getattr(e,'read',lambda:b'')()[:200]); return None
x=g("https://data-api.binance.vision/api/v3/klines?symbol=BTCUSDT&interval=1w&limit=3"); print("binance",x)
d=g("https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=110&page=1")
if d:
    print(json.dumps(d[0])); print([(c['symbol'].upper(),c['id'],c['name'],round((c['market_cap']or 0)/1e9,2)) for c in d])
    try: b=u.urlopen(u.Request(d[0]['image'],headers={"User-Agent":"stock-bot-scan/1.0"}),timeout=20).read(); print("img",d[0]['image'],len(b),b[:8])
    except Exception as e: print("img",e)
