import sys,re
if sys.argv[1]=='us': sys.exit()
sys.path.insert(0,'scan'); sys.argv=['x','full','tr']
import scan as s
page=s.fetched("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode("utf-8","replace").replace('\\"','"')
title=dict(re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)"',page))
for code in ("ZPX30","APMDL"):
    slug=re.sub(r"[^a-z0-9]+","-",s.folded(f"{code} {title[code]}")).strip("-")
    x=s.fetched(f"https://www.kap.org.tr/tr/fon-bilgileri/genel/{slug}").decode("utf-8","replace").replace('\\"','"')
    x=re.sub(r'\{"className":"[^"]*","columnName":','{',x)
    i=x.index("uygulananYonetimUcretiOranYillikYuzde")
    print("==",code,len(x)); print("A",repr(x[max(0,i-1500):i+2500]))
    for w in ("itemKey","yonetim-ucret","İzahname","toplam gider","Toplam Gider","\"0,5","0.5"):
        print(w,[repr(x[m.start()-80:m.end()+120]) for m in list(re.finditer(re.escape(w),x))[:3]])
