import sys,json,time,zlib,base64,urllib.request
sys.path.insert(0,'scan'); market=sys.argv[1]
sys.argv=['x','full']+(['tr'] if market=='tr' else [])
import scan as s
s.WORK.mkdir(parents=True,exist_ok=True)
rows=json.loads(urllib.request.urlopen("https://dilanbertrand.github.io/stock-bot/data.json").read())["rows"]
s.collect_funds("full",{r["t"]:{"Name":r["n"]} for r in rows})
b=base64.b64encode(zlib.compress((s.WORK/"funds.json").read_bytes(),9)).decode()
for i in range(0,len(b),4000): print("B64"+market+" "+b[i:i+4000])
