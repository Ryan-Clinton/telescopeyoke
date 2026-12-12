import numpy as np, json, sys
sys.path.insert(0,'cache/gearwork'); from track import *
d=json.load(open('cache/dec-lash/20261212-195104.json')); st=d['steps']
tr=np.load(S+'track.npz'); up=np.abs(tr['upper'][:,0])
# offset between test clock and video
best=max(np.arange(8,18,.2),key=lambda o:sum(up[int(round((s['sent_s']+o)*5))-2:int(round((s['sent_s']+o)*5))+3].sum() for s in st)); print('offset',best)
t=[s['sent_s']+best for s in st]
G['lower']=(609,735,260,295,(30,150)); G['low-left']=(609,735,260,295,(100,165)); G['low-right']=(609,735,260,295,(20,90))
def stills(i):  # mean of 1.6 s, 3 s before move i
    e=t[i] if i<len(t) else t[-1]+12.4
    k=int((e-3.5)*5); return a[k:k+8].mean(0)
F=[stills(i) for i in range(len(t)+1)]
res={}
for g in ('upper','lower','low-left','low-right'):
    R=np.array([prof(f,g) for f in F]); R=R-np.median(R,0); R=R/np.sqrt((R**2).mean(1,keepdims=True)+4)
    r=[]
    for i in range(len(t)):
        # motion expected under half a tooth: search +-2.6
        r.append(shift(R[i],R[i+1],2.6))
    res[g]=r
# fixed-camera check: plate corner patch
from numpy.fft import fft2,ifft2
for i,s in enumerate(st):
    print(s['round'],'%+d'%s['way'],'%2d'%s['move'],'motor %+.0f LED %+6.1f |'%(s['counts_arcsec'],s['moved_arcsec']),'  '.join('%s %+.2f (%.2f)'%(g,*res[g][i]) for g in res))
np.savez(S+'moves.npz',**{k:np.array(v) for k,v in res.items()})
