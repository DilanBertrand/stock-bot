import io,json,re,urllib.request,traceback,time
from concurrent.futures import ThreadPoolExecutor as P
import yfinance as yf
def fund(t):
    try:
        x=yf.Ticker(t); i=x.info; f=x.funds_data
        o={k:i.get(k) for k in('longName','category','fundFamily','netExpenseRatio','annualReportExpenseRatio','totalAssets','yield','dividendYield','ytdReturn','threeYearAverageReturn','fiveYearAverageReturn','fundInceptionDate','legalType','quoteType','beta3Year','trailingAnnualDividendYield','trailingPE')}
        try:
            h=f.top_holdings; o['top']=[(s,round(float(r['Holding Percent']),4)) for s,r in h.iterrows()]
        except Exception as e: o['top']=repr(e)[:80]
        for k in('sector_weightings','asset_classes'):
            try:o[k]=getattr(f,k)
            except Exception as e:o[k]=repr(e)[:80]
        return t,o
    except Exception as e: return t,repr(e)[:120]
US="SPY VOO QQQ VTI SCHD ARKK VXUS BND GLD SMH XLK JEPI IWM IBIT VYM".split()
TR="GLDTR.IS ZPX30.IS USDTR.IS OPX30.IS APMDL.IS ZGOLD.IS APX30.IS ZRE20.IS QNBGL.IS ZSR25.IS APBDL.IS ZPBDL.IS ZPLIB.IS GMSTR.IS QNBSL.IS ISGLK.IS APLIB.IS ZELOT.IS ZPT10.IS ZTM15.IS OPT25.IS".split()
with P(6) as p:
    for t,o in p.map(fund,US+TR): print(t,json.dumps(o,default=str)[:1400] if t in("SPY","SCHD","BND","GLD","GLDTR.IS","ZPX30.IS") else json.dumps(o,default=str)[:330])
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
def get(n,u,h=UA):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=25); b=r.read(); print("OK",n,r.status,len(b),"%.1fs"%(time.time()-t),r.headers.get('content-type'),b[:160]); return b
    except Exception as e: print("NO",n,repr(e)[:140])
get("ssga","https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx")
get("ishares","https://www.ishares.com/us/products/239726/ishares-core-sp-500-etf/1467271812596.ajax?fileType=csv&fileName=IVV_holdings&dataType=fund")
get("vanguard","https://investor.vanguard.com/investment-products/etfs/profile/api/VOO/portfolio-holding/stock?start=1&count=500")
get("invesco","https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/QQQ/holdings/fund?idType=ticker&interval=monthly&productType=ETF")
get("schwab","https://www.schwabassetmanagement.com/sites/g/files/eyrktu361/files/product_files/SCHD/SCHD_FundHoldings.CSV")
S={"User-Agent":"stock-bot-scan/1.0"}
b=get("sec map","https://www.sec.gov/files/company_tickers_mf.json",S); 
get("sec map2","https://www.sec.gov/files/company_tickers_mf.json",UA)
if b:
    d=json.loads(b); m={r[3]:r for r in d['data']}; print(d['fields'],[m.get(t) for t in US])
    get("sec list",f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={m['VOO'][1]}&type=NPORT-P&output=atom&count=3",S)
get("tefas","https://www.tefas.gov.tr/api/DB/BindHistoryInfo")
get("kap","https://www.kap.org.tr/tr/YatirimFonlari/BYF")
