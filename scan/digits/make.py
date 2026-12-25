import numpy as np,sys
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
def spline(P,n=26):
    # centripetal Catmull-Rom through (x,y,w)
    P=np.array(P,float);P=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]]);out=[]
    for i in range(1,len(P)-2):
        a,b,c,d=P[i-1:i+3];k=lambda u,v:max(np.hypot(*(v-u)[:2])**.5,1e-3)
        t0=0;t1=t0+k(a,b);t2=t1+k(b,c);t3=t2+k(c,d)
        for t in np.linspace(t1,t2,n,endpoint=False):
            A=(t1-t)/(t1-t0)*a+(t-t0)/(t1-t0)*b;B=(t2-t)/(t2-t1)*b+(t-t1)/(t2-t1)*c;C=(t3-t)/(t3-t2)*c+(t-t2)/(t3-t2)*d
            D=(t2-t)/(t2-t0)*A+(t-t0)/(t2-t0)*B;E=(t3-t)/(t3-t1)*B+(t-t1)/(t3-t1)*C;out.append((t2-t)/(t2-t1)*D+(t-t1)/(t2-t1)*E)
    out.append(P[-2]);return np.array(out)
def smooth(a,k):
    for _ in range(k):a[1:-1]=(a[:-2]+2*a[1:-1]+a[2:])/4
    return a
def stroke(P):
    c=smooth(spline(P),40);d=np.gradient(c[:,:2],axis=0);d/=np.hypot(d[:,0],d[:,1])[:,None];n=np.stack([-d[:,1],d[:,0]],1);w=c[:,2:3]/2
    return np.vstack([c[:,:2]+n*w,(c[:,:2]-n*w)[::-1]])
def area(p):x,y=p[:,0],p[:,1];return (x*np.roll(y,-1)-y*np.roll(x,-1)).sum()/2
rot=lambda P,w,h:[(w-x,h-y,t) for x,y,t in P]
G=eval(open('shapes.py').read())
G['9']=(560,[rot(G['6'][1][0],556,704)])
f=TTFont('/path/to/@fontsource/trirong/files/trirong-latin-400-normal.woff2');cm=f.getBestCmap();gl=f.getGlyphSet()
for ch,(adv,parts) in G.items():
    pen=TTGlyphPen(None)
    for p in parts:
        p=stroke(p) if len(p[0])==3 else np.array(p,float)
        if ch=='7':p[:,1]=np.maximum(p[:,1],0)
        if area(p)>0:p=p[::-1]
        q=[tuple(int(round(v)) for v in r) for r in p];q=[a for i,a in enumerate(q) if a!=q[i-1]]
        pen.moveTo(q[0]);[pen.lineTo(a) for a in q[1:]];pen.closePath()
    n=cm[ord(ch)];f['glyf'][n]=pen.glyph();f['hmtx'][n]=(adv,f['glyf'][n].xMin if hasattr(f['glyf'][n],'xMin') else 0)
    g=f['glyf'][n];g.recalcBounds(f['glyf']);f['hmtx'][n]=(adv,g.xMin)
f['maxp'].recalc(f);f.flavor='woff2';f.save('mine.woff2')
from fontTools import subset
e=TTFont('/path/to/@fontsource/trirong/files/trirong-latin-ext-400-normal.woff2')
if 0x20BA in e.getBestCmap():
    pen=TTGlyphPen(None);n=e.getBestCmap()[0x20BA];rp=DecomposingRecordingPen(e.getGlyphSet());e.getGlyphSet()[n].draw(rp);rp.replay(pen);o=cm[ord('0')]
    spare=cm[ord('@')];f['glyf'][spare]=pen.glyph();g=f['glyf'][spare];g.recalcBounds(f['glyf']);f['hmtx'][spare]=(e['hmtx'][n][0],g.xMin)
    for t in f['cmap'].tables:
        if t.isUnicode(): t.cmap[0x20BA]=spare; t.cmap.pop(ord('@'),None)
    print('lira ok')
for r in f['name'].names:
    if r.nameID in(1,3,4,6,16):r.string='StockDigits'
o=subset.Options();o.layout_features=[];o.hinting=False;o.flavor='woff2';o.name_IDs=[0,1,2,3,4,5,6,13,14]
s=subset.Subsetter(o);s.populate(text='$₺€0123456789.,-+ ');s.subset(f);f.flavor='woff2';f.save('digits.woff2')
