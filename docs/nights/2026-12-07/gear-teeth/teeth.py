import sys, numpy as np
from PIL import Image
from scipy import ndimage as ndi
def load(p): return np.asarray(Image.open(p).convert('L'),float)
def unwrap(g, cx, cy, r0, r1, nth=7200):
    th=np.linspace(0,2*np.pi,nth,endpoint=False); rs=np.arange(r0,r1)
    X=cx+np.outer(rs,np.cos(th)); Y=cy+np.outer(rs,np.sin(th))
    inside=(X>=0)&(X<g.shape[1]-1)&(Y>=0)&(Y<g.shape[0]-1)
    v=ndi.map_coordinates(g,[Y,X],order=1,mode='constant',cval=np.nan)
    v[~inside]=np.nan; return th,rs,v
def band(g,cx,cy,r0,r1):
    th,rs,v=unwrap(g,cx,cy,r0,r1)
    hp=v-ndi.uniform_filter1d(np.nan_to_num(v),61,axis=1)   # angular high-pass
    e=ndi.uniform_filter1d(hp**2,41,axis=1)
    pts=[]
    for j in range(0,len(th),40):
        col=e[:,j]
        if np.isnan(v[:,j]).any() or np.nanmax(col)<50: continue
        i=np.nanargmax(col); pts.append((cx+rs[i]*np.cos(th[j]),cy+rs[i]*np.sin(th[j]),col[i]))
    return np.array(pts)
def fitcircle(p):
    A=np.c_[2*p[:,0],2*p[:,1],np.ones(len(p))]; b=p[:,0]**2+p[:,1]**2
    s,_,_,_=np.linalg.lstsq(A,b,rcond=None); r=np.sqrt(s[2]+s[0]**2+s[1]**2); return s[0],s[1],r
def count(g,cx,cy,r):
    out=[]
    for rr in np.arange(r-14,r+6,4):
        th,rs,v=unwrap(g,cx,cy,rr,rr+1,nth=14400); s=v[0]
        ok=~np.isnan(s)
        # longest contiguous visible arc
        idx=np.flatnonzero(ok); 
        if len(idx)<500: continue
        s=s-np.nanmean(s); s[~ok]=0
        F=np.abs(np.fft.rfft(s*ok)); k=np.arange(len(F)); m=(k>40)&(k<200)
        best=k[m][np.argmax(F[m])]
        # refine with parabola
        i=best; a,b_,c=F[i-1],F[i],F[i+1]; frac=0.5*(a-c)/(a-2*b_+c)
        out.append((rr,best,round(i+frac,2),round(ok.mean()*360)))
    return out
if __name__=='__main__':
    p,cx,cy,r0,r1=sys.argv[1],*map(float,sys.argv[2:6])
    g=load(p)
    for it in range(3):
        pts=band(g,cx,cy,int(r0),int(r1)); 
        if len(pts)<10: print('few pts',len(pts)); break
        cx,cy,r=fitcircle(pts[:,:2]); res=np.hypot(pts[:,0]-cx,pts[:,1]-cy)-r
        keep=np.abs(res)<3*np.std(res)+1; cx,cy,r=fitcircle(pts[keep,:2]); r0,r1=r-60,r+60
    print(p,'centre',round(cx),round(cy),'r',round(r,1),'pts',len(pts),'rms',round(float(np.std(res)),1))
    for row in count(g,cx,cy,r): print('  r',row[0],'peak k',row[1],'refined',row[2],'visible deg',row[3])
