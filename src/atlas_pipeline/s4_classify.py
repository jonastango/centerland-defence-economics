"""Step 4: source-derived per-cell classification (Claude's assessment) for all 512 cells.
Inputs: features_native.csv, boundary_native.csv, native rasters. Output: claude_assessment.csv
All outputs are DRAFT/PROVISIONAL machine+visual assessments, not verified."""
import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
W=WORK
rgb15,al15=load("p15"); big15=np.load(W+"mask_p15.npy")
f=pd.read_csv(W+"features_native.csv").set_index("region")
b=pd.read_csv(W+"boundary_native.csv").pivot(index="region",columns="page")
# ---- contour / icon components on p15
R,G,B=rgb15[...,0],rgb15[...,1],rgb15[...,2]
navy=((R<110)&(B>R+12)&(B<150)&(al15>127)).astype(np.uint8)
lab,n=ndi.label(navy,structure=np.ones((3,3)))
objs=ndi.find_objects(lab); area=ndi.sum(navy,lab,range(1,n+1))
disc=np.zeros(navy.shape,bool)
icon_centres=[]
for i,sl in enumerate(objs):
    h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start; a=area[i]
    if 30<=h<=60 and 30<=w<=60 and abs(h-w)<=6 and a>250:   # navy ring/disc of POI icon (~44px)
        disc[sl]|=lab[sl]==i+1; icon_centres.append(((sl[1].start+sl[1].stop)/2,(sl[0].start+sl[0].stop)/2))
line=(navy>0)&~ndi.binary_dilation(disc,iterations=3)
# remove tiny specks and text-like compact components
keep=np.zeros_like(line)
for i,sl in enumerate(objs):
    h=sl[0].stop-sl[0].start; w=sl[1].stop-sl[1].start
    if area[i]>=20 and max(h,w)>62 and not disc[sl][lab[sl]==i+1].any(): keep[sl]|=lab[sl]==i+1   # contour lines span >62px; POI rings (~46px) and label glyphs do not
line=keep
out=[]
for ci in range(32):
  for rj in range(1,17):
    rid=cell_id(ci,rj); x0,x1,y0,y1=cell_box("p15",ci,rj); xs=slice(int(x0)+3,int(x1)-3); ys=slice(int(y0)+3,int(y1)-3)
    lp=int(line[ys,xs].sum()); ic=[c for c in icon_centres if x0<=c[0]<x1 and y0<=c[1]<y1]
    r=f.loc[rid]; bb=b.loc[rid]
    fc=min(bb[("fc","p15")],bb[("fc","p18")]); fcmax=max(bb[("fc","p15")],bb[("fc","p18")]); alpha=min(bb[("alpha_frac","p15")],bb[("alpha_frac","p18")]); stroke=max(bb[("stroke_frac","p15")],bb[("stroke_frac","p18")])
    # ---- inclusion
    if alpha<0.004 and stroke<0.004: inc,ic_conf,ic_note="Outside","High","no silhouette or stroke pixels in cell on either page"
    elif fc>=0.95: inc,ic_conf,ic_note="Inside","High" if stroke<0.02 else "Medium",f"centreline-inside fraction {fc:.3f}; stroke_frac {stroke:.3f}"
    elif fc>=0.033: inc="Partial"; ic_conf="High" if fc>=0.10 else "Medium" if fc>=0.05 else "Low"; ic_note=f"boundary stroke crosses cell; centreline-inside fraction {fc:.3f} (min of pages)"
    else: inc,ic_conf,ic_note="Uncertain","Low",f"stroke touches cell but centreline-inside fraction {fc:.3f}-{fcmax:.3f} is within registration error (~0.016 per px)"
    inner=r["p15_n_inner"]
    # ---- land
    land,land_conf,land_note,shares="", "", "",{}
    if inc!="Outside":
        nfill=r.get("p15_fill_n",0)
        for k in LAND: shares[k]=r.get("L_"+k,0)
        cand=[k for k in LAND if shares[k]>0]   # shares already count only solid blobs >=80px
        mtn_lav=r.get("L_lavender_shade",0)
        if shares['Mountain']<0.5 and mtn_lav>=0.4: shares['Mountain']=0.0   # minor Mountain-colour blobs inside an elevation-shade gradient are shade tiles, not a separate land fill
        if nfill<25: land,land_conf,land_note="Uncertain","Low",f"only {int(nfill)} fill px visible inside boundary (stroke/label dominated)"
        elif cand:
            land=max(cand,key=lambda k:VAL[k]); land_conf="High" if shares[land]>=0.25 and len(cand)<=2 else "Medium"
            land_note="; ".join(f"{k} {shares[k]:.0%}" for k in sorted(cand,key=lambda k:-shares[k]))
            if "Mountain" in cand and land=="Mountain": land_note+=" (lavender elevation shade)"
        elif r.get('L_green_tint',0)>=0.3: land,land_conf,land_note="Forest","Low",f"Forest-hue fill lightened by elevation shade ({r.get('L_green_tint',0):.0%}); not an exact palette match"
        elif mtn_lav>=0.4: land,land_conf,land_note="Rural area","Low",f"lavender elevation-shade blend ({mtn_lav:.0%}); underlying fill inferred Rural (grey base), not separable"
        else: land,land_conf,land_note="Uncertain","Low",f"no legend colour within tolerance (unmatched {r.get('L_unmatched',0):.0%})"
    # ---- threat
    thr,thr_conf,thr_note="","",""
    if inc!="Outside":
        ts={k:r.get("T_"+k,0) for k in THREAT}; tc=[k for k in THREAT if ts[k]>0]   # blobs >=50px only
        riv=r.get("T_river_overlay",0)+0*r.get("T_reservoir_overlay",0)
        nT=r.get("p18_fill_n",0)
        if tc:
            if len(tc)==1: thr=tc[0]; thr_conf="High" if ts[thr]>=0.5 and nT>=100 else "Medium"
            else: thr,thr_conf="Mixed","Low"
            thr_note="; ".join(f"{k} {ts[k]:.0%}" for k in sorted(tc,key=lambda k:-ts[k]))+(f"; river overlay {riv:.0%}" if riv>=0.06 else "")
        elif riv>=0.5: thr,thr_conf,thr_note="Unresolved—source obscured","High","threat fill replaced by opaque river colour (74,134,208), zero variance; no threat colour recoverable"
        elif r.get("T_reservoir_overlay",0)>=0.5: thr,thr_conf,thr_note="Unresolved—source obscured","Medium","reservoir/dam fill replaces threat fill"
        else: thr,thr_conf,thr_note="Unresolved","Low",f"no threat palette colour within tolerance (fill px {int(nT)})"
    out.append(dict(region=rid,claude_inclusion=inc,inclusion_conf=ic_conf,inclusion_note=ic_note,fc_p15=bb[("fc","p15")],fc_p18=bb[("fc","p18")],alpha_p15=bb[("alpha_frac","p15")],alpha_p18=bb[("alpha_frac","p18")],stroke_frac=stroke,
        claude_land=land,land_conf=land_conf,land_note=land_note,claude_threat=thr,threat_conf=thr_conf,threat_note=thr_note,
        contour_line_px=lp,claude_contour=("Outside" if inc=="Outside" else "Yes" if lp>=60 else "Uncertain" if lp>=15 else "No"),icon_detected="Yes" if ic else "No",lavender_share=r.get("L_lavender_shade",0),fill_px_p15=r.get("p15_fill_n",0),fill_px_p18=r.get("p18_fill_n",0)))
o=pd.DataFrame(out); o.to_csv(W+"claude_assessment.csv",index=False)
print(o.claude_inclusion.value_counts().to_dict()); print(o.claude_land.value_counts().to_dict()); print(o.claude_threat.value_counts().to_dict()); print(len(icon_centres),"icon discs")
