"""Sheets of the 8 objects Dark Star left most and 8 it removed: input above, output below."""
import csv,sys,numpy as np
from astropy.io import fits
from pathlib import Path
from PIL import Image
H=Path.home()/"telescopeyoke-laptop/freetools"
for stem,rid in [a.split("=") for a in sys.argv[1:]]:
    u=np.squeeze(fits.getdata(H/f"stars/phase0-frozen/inputs/{stem}.fits")); o=np.squeeze(fits.getdata(H/f"stars/phase1-runs/{rid}/out.fits"))
    R=[r for r in csv.DictReader(open(H/f"code/phase1/catalogues/{stem}.csv")) if r["valid"]=="True"]
    R.sort(key=lambda r:-float(r["left_model_mono"])); left=R[:8]; gone=[r for r in R if float(r["left_model_mono"])<0.1][:8]
    rows=[]
    for grp in (left,gone):
        for src in (u,o):
            cells=[]
            for r in grp:
                y,x=int(r["y"])+40,int(r["x"])+40; ref=np.pad(u,40)[y-40:y+41,x-40:x+41]; w=np.pad(src,40)[y-40:y+41,x-40:x+41]
                lo,hi=np.percentile(ref,1),np.percentile(ref,99.7); cells.append(np.pad((np.clip((w-lo)/(hi-lo+1e-9),0,1)*255).astype(np.uint8),2,constant_values=255))
            rows.append(np.hstack(cells))
        rows.append(np.full((8,rows[-1].shape[1]),128,np.uint8))
    Image.fromarray(np.vstack(rows)).resize((rows[0].shape[1]*2,np.vstack(rows).shape[0]*2),Image.NEAREST).save(H/f"code/phase1/stamps-{stem}.png")
    print(stem,"left:",[f"{float(r['left_model_mono']):.2f}/w{float(r['fwhm']):.0f}" for r in left],"removed:",[f"w{float(r['fwhm']):.0f}" for r in gone])
