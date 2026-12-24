import sys,subprocess,json,base64,zlib,os
if sys.argv[1]!='us': sys.exit()
subprocess.run([sys.executable,'scan/coins.py'])
b=base64.b64encode(zlib.compress(open('work/coins.json','rb').read(),9)).decode()
for i in range(0,len(b),4000): print("B64j "+b[i:i+4000])
import io,tarfile
f=io.BytesIO(); t=tarfile.open(fileobj=f,mode='w:gz'); t.add('work/coin-logos',arcname='coin-logos'); t.close(); b=base64.b64encode(f.getvalue()).decode()
for i in range(0,len(b),4000): print("B64l "+b[i:i+4000])
