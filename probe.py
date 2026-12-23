import sys,re
sys.path.insert(0,'scan'); sys.argv=['x','full','tr']
import scan as s
from concurrent.futures import ThreadPoolExecutor
page=s.fetched("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode("utf-8","replace").replace('\\"','"')
title=dict(re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)"',page))
for code in ("ZPX30","OPX30","GLDTR","APMDL","ZTLRF","USDTR"):
    slug=re.sub(r"[^a-z0-9]+","-",s.folded(f"{code} {title[code]}")).strip("-")
    x=s.fetched(f"https://www.kap.org.tr/tr/fon-bilgileri/genel/{slug}").decode("utf-8","replace").replace('\\"','"')
    print("==",code,len(x),{k:x.count(k) for k in ("uygulananYonetimUcretiOranYillikYuzde",)})
    for m in list(re.finditer(r'[A-Za-z]*Y[iı]ll[iı]k[A-Za-z]*"?:',x))[:8]: print("   K",repr(x[max(0,m.start()-250):m.end()+120]))
    for m in list(re.finditer(r'(?i)itemName":"[^"]*cret[^"]*"',x))[:8]: print("   I",repr(x[max(0,m.start()-60):m.end()+500]))
