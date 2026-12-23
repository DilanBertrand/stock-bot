import json,re,urllib.request,time,collections
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}; S={"User-Agent":"stock-bot-scan/1.0"}
def get(u,h=UA): return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=30).read()
for k in("ticker","productTicker"):
  for t in("QQQ","QQQM","RSP"):
    try: j=json.loads(get(f"https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/{t}/holdings/fund?idType={k}&productType=ETF")); print(k,t,j['effectiveDate'],json.dumps(j['holdings'][0]))
    except Exception as e: print(k,t,repr(e)[:80])
m={r[3]:r for r in json.loads(get("https://www.sec.gov/files/company_tickers_mf.json",S))['data']}
fs=[l.strip() for l in open('scan/funds.txt') if l.strip()]
fs=list(dict.fromkeys(fs+"VOO IVV VTI QQQM DIA SCHD VYM VUG VTV VXUS VEA VWO VT XLK XLF XLE XLV XLY XLP XLI SOXX ARKK JEPQ SPYM SCHG AGG TLT GLD SLV IBIT VNQ VGT RSP VIG SGOV XLU XLC".split()))
print("not in sec",[t for t in fs if t not in m])
for t in fs:
    if t not in m: continue
    a=time.time()
    try:
        b=get(f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={m[t][1]}&type=NPORT-P&dateb=&owner=include&count=10&output=atom",S)
        x=re.findall(rb"<filing-href>(.*?)</filing-href>",b); d=get(x[0].decode().rsplit('/',1)[0]+'/primary_doc.xml',S)
        print(t,len(x),len(d)//1024,"KB",re.search(rb"<repPdDate>(.*?)<",d)[1].decode(),d.count(b"<invstOrSec>"),"%.1fs"%(time.time()-a),collections.Counter(re.findall(rb'<issuerCat>(\w+)|issuerConditional desc="[^"]*" issuerCat="(\w+)"',d)).most_common(3))
    except Exception as e: print(t,repr(e)[:80])
b=get("https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv").decode('utf-8','replace')
c=collections.defaultdict(set); [c[(l.split(';')[2],l.split(';')[3])].add(l.split(';')[0]) for l in b.splitlines()[2:] if l.count(';')>4]
print({k:len(v) for k,v in c.items() if re.search('30|100|50|TEMET|SURD|LIKIT|GAYR|TEKN',k[1])})
t=get("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode('utf-8','replace').replace('\\"','"'); i=t.find('"ZPX30"'); print(t[i-250:i+400])
for u in("https://www.kap.org.tr/tr/fon-bilgileri/genel/zpx30-ziraat-portfoy-bist-30-endeksi-hisse-senedi-yogun-borsa-yatirim-fonu","https://www.kap.org.tr/tr/fon-bilgileri/ozet/zpx30-ziraat-portfoy-bist-30-endeksi-hisse-senedi-yogun-borsa-yatirim-fonu"):
    try:
        p=get(u).decode('utf-8','replace'); print(len(p)); [print("  ",p[max(0,z.start()-200):z.start()+400].replace('\n',' ')) for z in list(re.finditer('(?i)yönetim ücreti|gider oran',p))[:4]]
    except Exception as e: print(repr(e)[:80])
