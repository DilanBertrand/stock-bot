import sys,re
if sys.argv[1]=='us': sys.exit()
sys.path.insert(0,'scan'); sys.argv=['x','full','tr']
import scan as s
page=s.fetched("https://www.kap.org.tr/tr/YatirimFonlari/BYF").decode("utf-8","replace").replace('\\"','"')
title=dict(re.findall(r'"fundCode":"([A-Z0-9]+)","fundName":"([^"]*)"',page))
for code in ("ZPX30","GLDTR"):
    slug=re.sub(r"[^a-z0-9]+","-",s.folded(f"{code} {title[code]}")).strip("-")
    for kind in ("genel","ozet"):
        try: x=s.fetched(f"https://www.kap.org.tr/tr/fon-bilgileri/{kind}/{slug}").decode("utf-8","replace").replace('\\"','"')
        except Exception as e: print(code,kind,e); continue
        print("==",code,kind,len(x),sorted(set(re.findall(r'"itemKey":"([^"]+)"',x))))
        for w in ("Yonetim","ucret","gider"): print(w,sorted(set(re.findall(r'"([A-Za-z0-9_]*%s[A-Za-z0-9_]*)":(?!\{)'%w,x)))[:30])
        print(sorted(set(re.findall(r'(?:/api/|https://)[^"\s\\]{5,100}',x)))[:40])
        i=x.find('"fundDetail":['); print(repr(x[i-900:i+100]))
