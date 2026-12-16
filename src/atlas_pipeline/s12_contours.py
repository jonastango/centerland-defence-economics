"""Stage 3 v3: contour detection v2 (case p.16: 'any region containing mountain contour lines' is mountainous).
Navy contour-line pixels on native p.15 raster. Components kept if line-like:
  - not a POI icon disc/ring (30-60 px square, area>250);
  - not a straight bridge/edge outline (span>62 px but thickness <=5 px in one axis);
  - long lines (span>62, not a straight bridge-deck outline) OR short thin segments (20-62 px, fill ratio <0.25) away from bridge ends
    (white gridlines cut contours into short pieces).
A cell is mountainous if >=1 kept line pixel lies inside the cell beyond a 3-px registration margin."""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd
W=WORK
rgb,al=load("p15"); R,G,B=rgb[...,0],rgb[...,1],rgb[...,2]
navy=((R<110)&(B>R+12)&(B<150)&(al>127)).astype(np.uint8)
lab,n=ndi.label(navy,structure=np.ones((3,3))); objs=ndi.find_objects(lab); area=ndi.sum(navy,lab,range(1,n+1))
import cv2
ORA=(np.abs(rgb-np.array([216,153,77])).max(2)<=25)   # bridge deck fill (orange)
ORA_D=cv2.dilate(ORA.astype(np.uint8),np.ones((5,5),np.uint8))>0
ORA_FAR=cv2.dilate(ORA.astype(np.uint8),np.ones((31,31),np.uint8))>0   # bridge-end tick zone
def curvature_ratio(mask):
    ys,xs=np.nonzero(mask); 
    if len(xs)<5: return 0
    ev=np.linalg.eigvalsh(np.cov(np.vstack([xs,ys]))); return float(np.sqrt(max(ev[0],0)/max(ev[1],1e-9)))
keep=np.zeros(navy.shape,bool); why={}
for i,sl in enumerate(objs):
    h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start; a=area[i]; span=max(h,w)
    icon=30<=h<=60 and 30<=w<=60 and abs(h-w)<=6 and a>250
    m=lab[sl]==i+1
    straight=span>62 and min(h,w)<=5
    bridge_edge=ORA_D[sl][m].mean()>0.3          # runs along a bridge deck -> deck outline, not contour
    longline=span>62 and not straight and not bridge_edge
    ring=20<=span<=62 and a/(h*w)<0.25 and not icon and not ORA_FAR[sl][m].any()   # contour segments cut short by white gridlines; excludes bridge-end ticks
    if not icon and (longline or ring): keep[sl]|=lab[sl]==i+1
np.save(W+"contour_keep.npy",keep)
rows=[]
for ci in range(32):
    for rj in range(1,17):
        x0,x1,y0,y1=cell_box("p15",ci,rj)
        rows.append(dict(region=cell_id(ci,rj),contour_px_v2=int(keep[int(y0)+3:int(y1)-3,int(x0)+3:int(x1)-3].sum())))
pd.DataFrame(rows).to_csv(W+"contour_v2.csv",index=False)
