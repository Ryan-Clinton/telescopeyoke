import numpy as np, json
from scipy.ndimage import map_coordinates, gaussian_filter1d
S='cache/gearwork/'
a=np.memmap(S+'g.raw',np.uint8,'r').reshape(-1,1200,900)
G={'upper':(364,370,286,300,(95,330)),'lower':(609,735,260,295,(-20,170))}  # image angles, 0 right, 90 down
P=8 # samples per degree
def ring(f,g,rad):
    cx,cy,rx,ry,(t0,t1)=G[g]; t=np.deg2rad(np.arange(t0,t1,1/P))
    return np.array([map_coordinates(f,[cy+r*ry*np.sin(t),cx+r*rx*np.cos(t)],order=1) for r in rad])
rad=np.linspace(0.93,1.02,10)
def prof(f,g):
    x=ring(f.astype(np.float32),g,rad); x=gaussian_filter1d(x,3,axis=1)-gaussian_filter1d(x,20,axis=1)
    return x
def shift(p,q,lim):
    k=np.arange(-int(lim*P),int(lim*P)+1); m=k[-1]; c=[]
    for d in k:
        u=p[:,m:-m]; v=q[:,m+d:q.shape[1]-m+d]; c.append((u*v).sum()/np.sqrt((u*u).sum()*(v*v).sum()))
    c=np.array(c); i=int(c.argmax())
    if 0<i<len(c)-1: o=.5*(c[i-1]-c[i+1])/(c[i-1]-2*c[i]+c[i+1])
    else: o=0
    return (k[i]+o)/P,c[i]
if __name__=='__main__':
    f=a[150:190].mean(0)
    for g in G:
        p=prof(f,g); ac=[(p[:,:-d]*p[:,d:]).sum()/(p*p).sum() for d in range(8,96)]
        print(g,'pitch deg',(8+np.argmax(ac[10:])+10)/P,round(max(ac[10:]),2), 'contrast',p.std())
    out={}
    for g in G:
        pr=[prof(a[i],g) for i in range(len(a))]
        s=[(0,1)]+[shift(pr[i-1],pr[i],1.8) for i in range(1,len(pr))]
        out[g]=np.array(s)
    np.savez(S+'track.npz',**out)
    for g in G:
        t=out[g][:,0]; print(g,'corr min/med',out[g][:,1].min(),np.median(out[g][:,1]))
        big=np.where(np.abs(t)>.25)[0]; print([(round(i/5,1),round(t[i],2)) for i in big[:40]])
