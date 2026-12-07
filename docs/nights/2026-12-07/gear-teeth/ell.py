import sys, numpy as np
from scipy import ndimage as ndi
import teeth
rng=np.random.default_rng(0)
def fit_ellipse(x,y):
    D=np.c_[x*x,x*y,y*y,x,y,np.ones_like(x)]
    S=D.T@D; C=np.zeros((6,6)); C[0,2]=C[2,0]=2; C[1,1]=-1
    w,v=np.linalg.eig(np.linalg.solve(S,C)); w=np.real(w); v=np.real(v)
    a=v[:,np.argmax(w)] if np.any(w>0) else None
    return a
def params(a):
    A,B,C,D,E,F=a; den=B*B-4*A*C
    x0=(2*C*D-B*E)/den; y0=(2*A*E-B*D)/den
    M=np.array([[A,B/2],[B/2,C]]); val=A*x0*x0+B*x0*y0+C*y0*y0+D*x0+E*y0+F
    w,v=np.linalg.eigh(M/(-val)); ax=1/np.sqrt(w)
    return x0,y0,ax,v
def resid(a,x,y):
    x0,y0,ax,v=params(a); P=np.c_[x-x0,y-y0]@v
    return np.hypot(P[:,0]/ax[0],P[:,1]/ax[1])-1
g=teeth.load(sys.argv[1]); cx,cy,r0,r1=map(float,sys.argv[2:6])
pts=[]
th,rs,v=teeth.unwrap(g,cx,cy,int(r0),int(r1),nth=7200)
hp=v-ndi.uniform_filter1d(np.nan_to_num(v),61,axis=1); e=ndi.uniform_filter1d(np.nan_to_num(hp)**2,41,axis=1)
for j in range(0,7200,10):
    col=e[:,j]
    if np.isnan(v[:,j]).any(): continue
    i=np.argmax(col); 
    if col[i]>80: pts.append((cx+rs[i]*np.cos(th[j]),cy+rs[i]*np.sin(th[j])))
p=np.array(pts); best=None
for _ in range(3000):
    s=rng.choice(len(p),6,replace=False); a=fit_ellipse(p[s,0],p[s,1])
    if a is None: continue
    try: r=np.abs(resid(a,p[:,0],p[:,1]))
    except Exception: continue
    if not np.all(np.isfinite(r)): continue
    n=(r<0.012).sum()
    if best is None or n>best[0]: best=(n,a)
inl=np.abs(resid(best[1],p[:,0],p[:,1]))<0.012
a=fit_ellipse(p[inl,0],p[inl,1]); x0,y0,ax,V=params(a)
print(sys.argv[1],'ellipse centre',round(x0),round(y0),'axes',np.round(ax,1),'inliers',inl.sum(),'of',len(p),'rms',round(float(np.std(resid(a,p[inl,0],p[inl,1]))*ax.mean()),1),'px')
T=np.linspace(0,2*np.pi,20000,endpoint=False); res=[]
for sc in np.arange(0.95,1.02,0.01):
    X=x0+sc*(ax[0]*np.cos(T)*V[0,0]+ax[1]*np.sin(T)*V[0,1]); Y=y0+sc*(ax[0]*np.cos(T)*V[1,0]+ax[1]*np.sin(T)*V[1,1])
    ok=(X>=0)&(X<g.shape[1]-1)&(Y>=0)&(Y<g.shape[0]-1)
    sv=ndi.map_coordinates(g,[np.clip(Y,0,g.shape[0]-1),np.clip(X,0,g.shape[1]-1)],order=1)
    hp=sv-ndi.uniform_filter1d(sv,401,mode='wrap'); loc=ndi.uniform_filter1d(hp**2,301,mode='wrap')
    m=ok&(loc>np.percentile(loc[ok],40))
    F=np.abs(np.fft.rfft(hp*m)); k=np.arange(len(F)); mm=(k>30)&(k<250); i=k[mm][np.argmax(F[mm])]
    fr=0.5*(F[i-1]-F[i+1])/(F[i-1]-2*F[i]+F[i+1]); res.append(round(i+fr,2))
    # second-best peak ratio
print('  teeth by scale 0.95..1.01:',res)
