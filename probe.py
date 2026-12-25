import sys,re,io,base64,urllib.request
if sys.argv[1]!='us': sys.exit()
from PIL import Image
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=15);return r.read()
    except Exception as e: print(u,e); return None
urls=[]
for h in ("https://iren.com/","https://iren.gcs-web.com/","https://irisenergy.co/"):
    b=get(h)
    if b:
        t=b.decode('utf8','replace')
        for l in re.findall(r'<link[^>]+icon[^>]*>',t)+re.findall(r'<img[^>]+logo[^>]*>',t)[:4]+re.findall(r'<meta[^>]+og:image[^>]*>',t): print(h,l[:300])
        urls+= [urllib.request.urljoin(h,x) if hasattr(urllib.request,'urljoin') else __import__('urllib.parse').parse.urljoin(h,x) for x in re.findall(r'<link[^>]+icon[^>]*?href="([^"]+)"',t)]
import yfinance as yf
print('site',(yf.Ticker('IREN').info or {}).get('website'))
urls+=["https://t1.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL&size=128&url=https%3A%2F%2Firen.com","https://t1.gstatic.com/faviconV2?client=SOCIAL&type=FAVICON&fallback_opts=TYPE,SIZE,URL&size=128&url=https%3A%2F%2Fwww.iren.com","https://icons.duckduckgo.com/ip3/iren.com.ico"]
for u in dict.fromkeys(urls):
    b=get(u)
    if not b: continue
    try: im=Image.open(io.BytesIO(b));print('IMG',u,im.size,im.mode)
    except Exception as e: print('NOIMG',u,len(b),b[:300]);continue
    f=io.BytesIO();im.convert('RGBA').resize((128,128)).save(f,'PNG');print('B64k',base64.b64encode(f.getvalue()).decode())
