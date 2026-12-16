"""Step 8a: elevation-shade unmixing. The lavender elevation overlay is modelled as pixel = base + a*(M - base), M = Mountain swatch.
For each candidate base land colour, a is solved per pixel (clipped 0..1) and the residual measured; the best base is the one with lowest median residual.
If the median a >= 0.9 the base is not determinable and the cell reads as Mountain. Writes unmix.csv (all in-country cells)."""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
W=WORK
rgb,al=load("p15"); big=np.load(W+"mask_p15.npy"); st=np.load(W+"stroke_p15.npy")
near=cv2.dilate(st.astype(np.uint8),np.ones((3,3),np.uint8))>0
M=np.array(LAND_RASTER["Mountain"],float)
BASES=[k for k in LAND_RASTER if k not in("Mountain",)]
out=[]
for ci in range(32):
  for rj in range(1,17):
    rid=cell_id(ci,rj); x0,x1,y0,y1=cell_box("p15",ci,rj)
    s=np.zeros(big.shape,bool); s[int(round(y0))+2:int(round(y1))-2,int(round(x0))+2:int(round(x1))-2]=True; s&=big&~near
    px=rgb[s].astype(float)
    if len(px):
        R_,G_,B_=px[:,0],px[:,1],px[:,2]
        keep=~((R_>195)&(G_>195)&(B_>195))&~((R_<110)&(B_>R_+12)&(B_<150))&~((R_<60)&(G_<60)&(B_<60))
        px=px[keep]
    if len(px)<8: out.append(dict(region=rid,n_px=len(px))); continue
    res={}
    for b in BASES:
        bv=np.array(LAND_RASTER[b],float); d=M-bv; a=np.clip(((px-bv)@d)/max(d@d,1e-9),0,1)
        r=np.linalg.norm(px-(bv+a[:,None]*d),axis=1); res[b]=(np.median(r),np.median(a))
    best=min(res,key=lambda k:res[k][0]); r0,a0=res[best]
    second=sorted(res.values())[1][0]
    base="Mountain" if a0>=0.9 else best
    out.append(dict(region=rid,n_px=len(px),unmix_base=base,unmix_best_fit=best,median_alpha=round(a0,3),median_resid=round(r0,2),second_resid=round(second,2),
                    median_rgb="/".join(str(int(v)) for v in np.median(px,0))))
pd.DataFrame(out).to_csv(W+"unmix.csv",index=False)
