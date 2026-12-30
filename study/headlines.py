# run from the repo root
import json,re,glob,sys
D={}
for f in glob.glob('study/out/tr-*.json'):
    d=json.load(open(f)); D.update(d.get('stocks',d))
for a in sys.argv[1:]:
    t,r=a.split(':',1); n=0
    for i,g in enumerate(D[t].get('gn',[])):
        if re.search(r,g[1],re.I): print(t,f'g{i}',g[0],g[1][:230]); n+=1
        if n>7: break
