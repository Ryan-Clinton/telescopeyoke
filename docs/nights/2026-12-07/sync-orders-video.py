import json, csv, numpy as np
s=json.load(open('cache/movesound/20261204-014807-jog.json'))
c=np.array(s['counts']); tc, dec=c[:,0], c[:,2]
rows=list(csv.DictReader(open('docs/nights/2026-12-03/chatgpt-gears/dec-gear-independent-measurements.csv')))
tp=np.array([float(r['time_s']) for r in rows]); up=np.array([float(r['upper_cumulative_apparent_deg']) for r in rows]); lo=np.array([float(r['lower_cumulative_scaled_deg']) for r in rows])
print('pixel span',tp[0],tp[-1],'counts span',tc[0],tc[-1], 'readings',len(tc))
print('count gaps s: median',np.median(np.diff(tc)),'max',np.diff(tc).max())
# best offset and ratio: up(tp) ~ a*(dec(tp-off)-dec0)
best=None
for off in np.arange(5.0,9.0,0.005):
    t=tp-off; m=(t>=tc[0])&(t<=tc[-1])
    d=np.interp(t[m],tc,dec)
    A=np.c_[d,np.ones(m.sum())]; sol,res,_,_=np.linalg.lstsq(A,up[m],rcond=None)
    r=np.sqrt(np.mean((A@sol-up[m])**2))
    if best is None or r<best[0]: best=(r,off,sol)
r,off,sol=best
print('offset pixel-minus-movesound %.3f s, upper deg per Dec-axis deg %.1f, rms %.2f deg'%(off,sol[0],r))
# sensitivity: rms vs offset
for o in (off-0.2,off-0.1,off-0.05,off,off+0.05,off+0.1,off+0.2):
    t=tp-o; m=(t>=tc[0])&(t<=tc[-1]); d=np.interp(t[m],tc,dec); A=np.c_[d,np.ones(m.sum())]
    sl=np.linalg.lstsq(A,up[m],rcond=None)[0]; print('  off %.3f rms %.2f'%(o,np.sqrt(np.mean((A@sl-up[m])**2))))
np.save('/dev/null',np.array([off,*sol]))
# residual through time: gear minus count-predicted, in arcsec at axis
t=tp-off; m=(t>=tc[0])&(t<=tc[-1]); d=np.interp(t[m],tc,dec)
pred=sol[0]*d+sol[1]; resid_deg=up[m]-pred
for tt,dd,u,rr,l in list(zip(t[m],d,up[m],resid_deg,lo[m]))[::15]:
    print('t %5.2f  dec %8.4f  upper %7.1f  upper-pred %6.1f deg = %6.0f arcsec  lower %7.1f'%(tt,dd,u,rr,rr/sol[0]*3600,l))
