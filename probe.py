import sys, json, re, urllib.request, collections
sys.path.insert(0,'scan')
import yfinance as yf, pandas as pd, scan as S
from urllib.parse import quote
import xml.etree.ElementTree as ET
def g(q):
    u='https://news.google.com/rss/search?q='+quote(q)+'&hl=tr&gl=TR&ceid=TR:tr'
    r=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
    x=ET.fromstring(urllib.request.urlopen(r,timeout=20).read()); return [(i.findtext('title'),i.findtext('pubDate'),i.findtext('source'),i.findtext('link')) for i in x.iter('item')]
for q in ['THYAO when:7d','"Türk Hava Yolları" (hisse OR borsa OR bilanço) when:7d','BIMAS hisse when:7d','"BİM" (hisse OR borsa OR bilanço) when:7d','MAVI hisse when:7d','ENJSA when:7d','Trendyol halka arz when:60d']:
    try:
        r=g(q); print('NEWS',q,len(r)); [print('   ',a[:3]) for a in r[:7]]; print(r[0][3][:300] if r else '')
    except Exception as e: print('NEWS',q,repr(e)[:200])
for t in ['XU100.IS','XU030.IS','XBANK.IS']:
    i=yf.Ticker(t).info; print(t,i.get('longName'),i.get('shortName'),i.get('regularMarketPrice'),i.get('regularMarketTime'),i.get('regularMarketPreviousClose'))
d=yf.download(['THYAO.IS','GARAN.IS','XU100.IS'],period='7d',interval='1d',auto_adjust=True,progress=False); print(d['Close'])
w=yf.download(['THYAO.IS','XU100.IS','BJKAS.IS'],period='14mo',interval='1wk',auto_adjust=True,progress=False); print(w['Close'].tail(4)); print(len(w)); print(w['Close']['BJKAS.IS'].round(2).tolist())
h=yf.download('BJKAS.IS',period='3y',auto_adjust=False,actions=True,progress=False); c=h['Close']['BJKAS.IS']; p=c.pct_change(); print(p[(p.abs()>.15)]); print(h[h['Stock Splits']['BJKAS.IS']!=0]['Stock Splits'])
rows=[]
q=yf.EquityQuery('eq',['region','tr']); syms=[x['symbol'] for off in (0,250) for x in yf.screen(q,size=250,offset=off,sortField='intradaymarketcap',sortAsc=False)['quotes']]
y=yf.download(syms,period='max',auto_adjust=False,progress=False,threads=6)['Close']
y=y[y.index>='2005-01-03']; m=y.pct_change(fill_method=None); 
big=[(t,str(i.date()),round(float(v),2)) for t in m for i,v in m[t].dropna().items() if v<-.22 or v>.3]
print('breaks',len(big),collections.Counter(b[1][:4] for b in big)); print([b for b in big if b[1]>'2025-10'])
for q in ['''SELECT ?ex ?l (COUNT(?c) AS ?n) WHERE { ?c <http://www.wikidata.org/prop/P414> ?s. ?s <http://www.wikidata.org/prop/statement/P414> ?ex. ?ex <http://www.w3.org/2000/01/rdf-schema#label> ?l. FILTER(LANG(?l)="en") FILTER(CONTAINS(?l,"stanbul")) } GROUP BY ?ex ?l''']:
    print(S.wikidata(q))
s=yf.download(syms[:100],period='7d',progress=False)['Close']; print(s.notna().sum(axis=1))
