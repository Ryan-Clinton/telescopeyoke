import sys,numpy as np; from PIL import Image, ImageDraw; from scipy import ndimage as ndi; import teeth
x0,y0,a0,a1,ang=map(float,sys.argv[2:7]); g=teeth.load(sys.argv[1])
T=np.linspace(0,2*np.pi,3600,endpoint=False); rows=[]
c,s=np.cos(ang),np.sin(ang)
for sc in np.linspace(0.9,1.05,120):
    X=x0+sc*(a0*np.cos(T)*c-a1*np.sin(T)*s); Y=y0+sc*(a0*np.cos(T)*s+a1*np.sin(T)*c)
    rows.append(ndi.map_coordinates(g,[Y,X],order=1,cval=0))
im=Image.fromarray(np.clip(np.array(rows),0,255).astype('uint8')).resize((3600,240))
d=ImageDraw.Draw(im)
for t in range(0,3600,100): d.line([(t,0),(t,20)],fill=255 if t%300 else 0,width=3)
for i in range(3): im.crop((i*1200,0,(i+1)*1200,240)).save(f's{i}.png')
