"""Step 3: per-cell colour/contour/icon features on native rasters. Writes features_native.csv (512 rows)."""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
P15=load("p15"); P18=load("p18")
big15=np.load(WORK+"mask_p15.npy"); st15=np.load(WORK+"stroke_p15.npy")
big18=np.load(WORK+"mask_p18.npy"); st18=np.load(WORK+"stroke_p18.npy")
def pal(d): return np.array(list(d.values()),float),list(d.keys())
LP,LN=pal(LAND_RASTER); TP,TN=pal(THREAT)
def classify(px,P,N,tol):
    d=np.sqrt(((px[:,None,:]-P[None])**2).sum(2)); k=d.argmin(1); m=d.min(1)<=tol
    return k,m
def interior(big,stroke,box,m=2):
    x0,x1,y0,y1=box; X0,X1,Y0,Y1=int(round(x0))+m,int(round(x1))-m,int(round(y0))+m,int(round(y1))-m
    sel=np.zeros(big.shape,bool); sel[Y0:Y1,X0:X1]=True
    near=cv2.dilate(stroke.astype(np.uint8),np.ones((3,3),np.uint8))>0
    return sel&big&~near

def blob_px(cls_mask,min_comp,open_it=True):
    """pixels of a class that sit in a solid blob: 3x3 opening then connected components >= min_comp px (rejects anti-alias/gradient/text-halo speckle)."""
    m=cv2.morphologyEx(cls_mask.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8)) if open_it else cls_mask.astype(np.uint8)
    lab,n=ndi.label(m)
    if n==0: return 0
    sz=ndi.sum(m,lab,range(1,n+1)); return int(sz[sz>=min_comp].sum())
def sub(box,m=2):
    x0,x1,y0,y1=box; return int(round(y0))+m,int(round(y1))-m,int(round(x0))+m,int(round(x1))-m
rows=[]
for ci in range(32):
  for rj in range(1,17):
    box=cell_box("p15",ci,rj); rid=cell_id(ci,rj); r={"region":rid}
    area=(box[1]-box[0]-4)*(box[3]-box[2]-4)
    for page,(rgb,al),big,st in [("p15",P15,big15,st15),("p18",P18,big18,st18)]:
        sel=interior(big,st,box); n=int(sel.sum()); r[f"{page}_n_inner"]=n; r[f"{page}_inner_share"]=n/area
        px=rgb[sel].astype(float)
        if n<12:
            r[f"{page}_dominant"]=""; continue
        R,G,B=px[:,0],px[:,1],px[:,2]
        white=(R>232)&(G>232)&(B>232)           # labels/white discs/gridline highlights
        navy=(R<110)&(B>R+12)&(B<150)           # icon discs + contour lines
        gridlike=(R>195)&(G>195)&(B>195)&~white
        fillpx=~(white|navy|gridlike) if page=='p15' else ~(white|navy)   # p18: Very Low threat (221,228,215) is light, so light-grey gridline exclusion is not applied
        r[f"{page}_white_share"]=white.mean(); r[f"{page}_navy_share"]=navy.mean(); r[f"{page}_fill_n"]=int(fillpx.sum())
        if page=="p15":
            Y0,Y1,X0,X1=sub(box); win=rgb[Y0:Y1,X0:X1].astype(float); selw=sel[Y0:Y1,X0:X1]
            fillw=selw&~((win[...,0]>232)&(win[...,1]>232)&(win[...,2]>232))&~((win[...,0]<110)&(win[...,2]>win[...,0]+12)&(win[...,2]<150))&~((win[...,0]>195)&(win[...,1]>195)&(win[...,2]>195))
            SL=int(selw.sum())<450   # sliver mode for cells with little interior: no morphological opening, 15px blobs, tighter colour tolerance
            r['sliver_mode']=bool(SL)
            dd=np.sqrt(((win[...,None,:]-LP[None,None])**2).sum(3)); kk=dd.argmin(2); mm=dd.min(2)<=(12 if SL else 18); tot=max(int(fillw.sum()),1)
            ridx=LN.index('Rural area'); mm=mm&~((kk==ridx)&(dd[...,ridx]>8))   # Rural is flat (139,139,139); looser matches inside elevation shade are shade-tinted pixels, not Rural fill
            for i,nm in enumerate(LN): r[f"L_{nm}"]=blob_px((kk==i)&mm&fillw,15 if SL else 80,not SL)/tot; r[f"Lpx_{nm}"]=int(((kk==i)&mm&fillw).sum())
            r["L_unmatched"]=float((~mm&fillw).sum())/tot
            gt=fillw&~mm&(win[...,1]>win[...,0]+15)&(win[...,1]>win[...,2]+15)&(win[...,0]>=80)&(win[...,0]<=135)
            r['L_green_tint']=blob_px(gt,15 if SL else 80,not SL)/tot   # Forest-hue pixels lightened by elevation shade
            # lavender shade (elevation tint): B-R>=14, R 135..175
            lav=(px[fillpx][:,2]-px[fillpx][:,0]>=14)&(px[fillpx][:,0]>=135)&(px[fillpx][:,0]<=180)
            r["L_lavender_shade"]=float(lav.mean()) if len(lav) else 0
            r["contour_px_inner"]=int(navy.sum())
        else:
            Y0,Y1,X0,X1=sub(box); win=rgb[Y0:Y1,X0:X1].astype(float); selw=sel[Y0:Y1,X0:X1]
            fillw=selw&~((win[...,0]>232)&(win[...,1]>232)&(win[...,2]>232))&~((win[...,0]<110)&(win[...,2]>win[...,0]+12)&(win[...,2]<150))
            SL18=int(selw.sum())<450
            dd=np.sqrt(((win[...,None,:]-TP[None,None])**2).sum(3)); kk=dd.argmin(2); mm=dd.min(2)<=(14 if SL18 else 20); tot=max(int(fillw.sum()),1)
            for i,nm in enumerate(TN): r[f"T_{nm}"]=blob_px((kk==i)&mm&fillw,15 if SL18 else 50,not SL18)/tot; r[f"Tpx_{nm}"]=int(((kk==i)&mm&fillw).sum())
            OV=np.array([LAND["River"],LAND["Bridge"],LAND["Reservoir"]],float); do=np.sqrt(((win[...,None,:]-OV[None,None])**2).sum(3)); ko=do.argmin(2); mo=do.min(2)<=16
            r["T_river_overlay"]=float(((ko==0)&mo&fillw).sum())/tot; r["T_bridge_overlay"]=float(((ko==1)&mo&fillw).sum())/tot; r["T_reservoir_overlay"]=float(((ko==2)&mo&fillw).sum())/tot
            r["T_unmatched"]=float((~(mm|mo)&fillw).sum())/tot
    rows.append(r)
df=pd.DataFrame(rows).fillna(0); df.to_csv(WORK+"features_native.csv",index=False); print(df.shape)
