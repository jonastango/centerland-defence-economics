"""Step 2: per-cell national-boundary geometry on native rasters (both pages independently).
alpha mask (country silhouette incl. stroke outer edge) and red stroke mask; centreline-inside fraction
f_c = (alpha_area - 0.5*stroke_area)/cell_area. Label artefacts (e.g. 'Capital Airport' text outside polygon) removed by keeping largest alpha component."""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd
rows=[]
for page in ["p15","p18"]:
    rgb,al=load(page); H,W=al.shape
    a=al>127
    lab,n=ndi.label(a); sizes=ndi.sum(a,lab,range(1,n+1)); big=lab==(1+int(np.argmax(sizes)))
    r,g,b=[rgb[...,i] for i in range(3)]
    stroke=(r>g+35)&(r>b+35)&(r<128)&(g<45)&(b<45)&a   # border stroke is (88,16,16); excludes Very High threat fill (168-175,40-48,32-41)
    np.save(f"{WORK}mask_{page}.npy",big); np.save(f"{WORK}stroke_{page}.npy",stroke)
    ii=ndi.binary_fill_holes(stroke&big)  # filled stroke ring
    for ci in range(32):
        for rj in range(1,17):
            x0,x1,y0,y1=cell_box(page,ci,rj); xs=slice(int(round(x0)),int(round(x1))); ys=slice(int(round(y0)),int(round(y1)))
            area=(xs.stop-xs.start)*(ys.stop-ys.start)
            A=big[ys,xs].sum(); S=(stroke&big)[ys,xs].sum()
            rows.append(dict(region=cell_id(ci,rj),page=page,alpha_frac=A/area,stroke_frac=S/area,fc=(A-0.5*S)/area if A>0 else 0.0,
                             inner_frac=(A-S)/area))
df=pd.DataFrame(rows); df.to_csv(WORK+"boundary_native.csv",index=False)
print(df.groupby("page").alpha_frac.describe())
