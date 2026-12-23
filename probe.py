import sys,re
sys.path.insert(0,'scan'); sys.argv=['x','full','tr']
import scan as s
page=s.fetched("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode("utf-8","replace").replace('\\"','"')
title=dict(re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)"',page))
for code in ("ZPX30","OPX30","GLDTR","APMDL"):
    slug=re.sub(r"[^a-z0-9]+","-",s.folded(f"{code} {title[code]}")).strip("-")
    x=s.fetched(f"https://www.kap.org.tr/tr/fon-bilgileri/genel/{slug}").decode("utf-8","replace")
    print("==",code,title[code],slug,len(x))
    for m in list(re.finditer(r"(?i)onetim.{0,6}cret",x))[:14]: print("   ",repr(x[max(0,m.start()-60):m.end()+170]))
