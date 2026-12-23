import sys, json
sys.path.insert(0,'scan')
import yfinance as yf, pandas as pd
import scan as S
rows=[]
try:
    q=yf.EquityQuery('eq',['region','tr'])
    for off in range(0,500,250):
        r=yf.screen(q,size=250,offset=off,sortField='intradaymarketcap',sortAsc=False)
        rows+=r['quotes']; print('total',r.get('total'))
    print('LIST',' | '.join(f"{x['symbol']},{x.get('longName') or x.get('shortName')},{round((x.get('marketCap') or 0)/1e9)}" for x in rows))
except Exception as e: print('screen',repr(e))
for n in (0,60,150):
    if len(rows)>n: print(json.dumps(rows[n])[:1500])
idx=['XU100.IS','XU030.IS','XBANK.IS','XUTUM.IS','XUSIN.IS','XUTEK.IS','TRY=X','EURTRY=X']
for t in idx:
    for per in ('7d','max'):
        try:
            h=yf.Ticker(t).history(period=per); print(t,per,len(h),h.index[0].date(),h.index[-1],round(h.Close.iloc[-1],2))
        except Exception as e: print(t,per,repr(e)[:80])
funds='GLDTR.IS ZGOLD.IS ZPX30.IS ZPT10.IS ZPBDL.IS ZPLIB.IS ZRE20.IS USDTR.IS GMSTR.IS QNBTR.IS OPX30.IS APX30.IS ZTM15.IS ZELOT.IS ZTM25.IS QNBGL.IS QNBSL.IS APBDL.IS APLIB.IS APMDL.IS ISGLK.IS OPT25.IS TUR'.split()
for t in funds:
    try:
        h=yf.Ticker(t).history(period='1y'); i=yf.Ticker(t).info; print('fund',t,len(h),h.index[-1].date() if len(h) else None,i.get('longName') or i.get('shortName'),i.get('quoteType'))
    except Exception as e: print('fund',t,repr(e)[:80])
for t in 'THYAO.IS AKBNK.IS BIMAS.IS ASELS.IS KCHOL.IS FROTO.IS ENJSA.IS PGSUS.IS BJKAS.IS TUPRS.IS'.split():
    i=yf.Ticker(t).info
    c=S.company(t); print('CO',t,json.dumps(c)[:2600])
    print('  cur',i.get('currency'),i.get('financialCurrency'),'div',i.get('dividendYield'))
    n=S.headlines(t); print('  news',n and n['n'],json.dumps(n and n['items'][:3],ensure_ascii=False)[:500])
    print('  ins',S.insider_buys(t),'own',S.owners(t)); print('  rep',S.reports(t))
    f=yf.download(t,period='max',progress=False,auto_adjust=False,actions=True); s=f['Close'][t].dropna(); print('  hist',len(s),s.index[0].date(),S.past_falls(s))
    print('  search',[ (x.get('title'),x.get('publisher')) for x in yf.Search(t,max_results=1,news_count=5).news][:3])
