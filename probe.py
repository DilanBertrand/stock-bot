import json,re,urllib.request,urllib.parse,time
import xml.etree.ElementTree as ET
UA={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}; S={"User-Agent":"stock-bot-scan/1.0"}
def get(n,u,h=UA,data=None,show=300):
    t=time.time()
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=h,data=data),timeout=25); b=r.read(); print("OK",n,r.status,len(b),"%.1fs"%(time.time()-t),r.headers.get('content-type'),b[:show]); return b
    except Exception as e: print("NO",n,repr(e)[:140])
b=get("list","https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=S000002839&type=NPORT-P&dateb=&owner=include&count=10&output=atom",S,show=900)
if b:
    x=re.findall(rb"<filing-href>(.*?)</filing-href>",b); print(x[:2])
    u=x[0].decode().rsplit('/',1)[0]+'/primary_doc.xml'; d=get("nport",u,S,show=200)
    if d:
        r=ET.fromstring(d); ns={'n':r.tag.split('}')[0][1:]}; g=r.find('.//n:genInfo',ns); print({c.tag.split('}')[1]:c.text for c in g if c.text and c.text.strip()})
        inv=r.findall('.//n:invstOrSec',ns); print(len(inv))
        for i in inv[:3]: print(ET.tostring(i)[:900])
        h=[(i.findtext('n:name','',ns),i.findtext('n:cusip','',ns),(i.find('.//n:ticker',ns).get('value') if i.find('.//n:ticker',ns) is not None else None),float(i.findtext('n:pctVal','0',ns))) for i in inv]; h.sort(key=lambda q:-q[3]); print(h[:12], sum(1 for q in h if q[2]))
b=get("bist csv","https://www.borsaistanbul.com/datum/hisse_endeks_ds.csv")
if b:
    t=b.decode('utf-8','replace'); print(sorted({l.split(';')[3] if len(l.split(';'))>3 else '' for l in t.splitlines()})[:80])
get("bist csv2","https://borsaistanbul.com/datum/hisse_endeks_ds.csv")
b=get("tefas","https://www.tefas.gov.tr/FonAnaliz.aspx?FonKod=GLDTR")
get("tefas2","https://www.tefas.gov.tr/api/DB/BindHistoryAllocation",{**UA,"X-Requested-With":"XMLHttpRequest","Referer":"https://www.tefas.gov.tr/TarihselVeriler.aspx","Content-Type":"application/x-www-form-urlencoded; charset=UTF-8"},urllib.parse.urlencode({"fontip":"BYF","bastarih":"21.12.2026","bittarih":"22.12.2026","fonkod":""}).encode(),1500)
get("tefas3","https://www.tefas.gov.tr/api/DB/BindComparisonManagementFees",{**UA,"X-Requested-With":"XMLHttpRequest","Referer":"https://www.tefas.gov.tr/FonKarsilastirma.aspx","Content-Type":"application/x-www-form-urlencoded; charset=UTF-8"},urllib.parse.urlencode({"fontip":"BYF","sfontur":"","kurucukod":"","fongrup":"","bastarih":"21.12.2026","bittarih":"22.12.2026","fonturkod":"","fonunvantip":"","strperiod":"1,1,1,1,1,1,1","islemdurum":""}).encode(),1500)
b=get("kap","https://www.kap.org.tr/tr/YatirimFonlari/BYF")
if b:
    t=b.decode('utf-8','replace'); i=t.find('ZPX30'); print(t[max(0,i-600):i+600]); print(sorted(set(re.findall(r'\\?"(?:fundCode|stockCode|code)\\?":\\?"([A-Z0-9]{4,6})',t)))[:80])
