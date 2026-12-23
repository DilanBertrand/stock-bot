import sys,json,time
sys.path.insert(0,'scan')
market=sys.argv[1]
sys.argv=['x','full']+(['tr'] if market=='tr' else [])
import scan as s
s.WORK.mkdir(parents=True,exist_ok=True)
import urllib.request
rows=json.loads(urllib.request.urlopen("https://dilanbertrand.github.io/stock-bot/data.json").read())["rows"]
t=time.time(); s.collect_funds("full",{r["t"]:{"Name":r["n"]} for r in rows}); print("%.0fs"%(time.time()-t))
d=json.loads((s.WORK/"funds.json").read_text())
for t in (("VOO","QQQ","VXUS","BND","SCHD","JEPI","SMH","TLT") if market=="us" else list(d)[:20]): v=d[t]; print(t,{k:(v[k] if k!="in" else (list(v[k].items())[:6] if isinstance(v[k],dict) else v[k][:5])) for k in v})
print("size",len(json.dumps(d))//1024)
