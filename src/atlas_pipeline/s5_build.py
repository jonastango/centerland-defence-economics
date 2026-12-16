"""Step 5: reconcile draft atlas with Claude's native-raster source assessment; write all Stage 3 outputs.
Nothing is marked Verified; import stays 'No'. No expected-loss calculation is performed."""
import os, sys, json, re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, numpy as np
PK=PKIN; W=WORK; OUT=PASS1
draft=pd.read_csv(PK+"EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region")
s2=pd.read_csv(PK+"EWC26_Stage2_Consolidated_224_Review_Register.csv")
uobs=pd.read_csv(PK+"EWC26_Stage3_User_Observations_Register_UPDATED.csv").set_index("Region")
ucont=pd.read_csv(PK+"EWC26_Stage3_User_Contour_Observations_Reconciled.csv").set_index("Region as recorded")
blk=pd.read_csv(PK+"EWC26_Stage3_Open_Blockers_ACTIONED.csv").set_index("Region")
a=pd.read_csv(W+"claude_assessment.csv").set_index("region"); f=pd.read_csv(W+"features_native.csv").set_index("region")
LISTS=dict(
 INCL18="J1 L1 AC2 I2 X2 Q3 AF4 G5 D7 A8 W10 X10 Z11 AC12 Q13 A14 M14 D16".split(),
 RIVER20="Z2 Y4 L5 M5 N5 Y5 N7 Z7 M8 N8 Z8 AA9 Z9 AA10 L10 M10 AA11 L11 L12 L13".split(),
 NONRIVER9="P2 V2 F6 B7 C7 U10 V10 L14 J16".split(),
 ECON14="K1 V2 K5 F6 B7 C7 G8 AC9 D9 E9 U10 V10 L14 J16".split(),
 BRIDGE6="Y3 Z3 N6 Y6 Z6 M9".split())
SRC="Case Study PDF p.15 (land/border/contours) and p.18 (threat), native embedded 2048x1005 map rasters"
REVIEWER="Claude (Stage 3 native-raster pixel pipeline; machine-assisted, not an independent human review)"
nn=lambda v: v is not None and not (isinstance(v,float) and np.isnan(v)) and v==v
# ---------- 288 derivation
reviewed224=set(s2["region"]); all512=list(draft.index)
gap288=[r for r in all512 if draft.loc[r,"Stage 2 visual QA status"]=="Not individually reviewed in Stage 2"]
assert set(gap288).isdisjoint(reviewed224) and set(gap288)|reviewed224==set(all512)==set(all512) and len(gap288)==288
# ---------- reconcile
def uobs_text(r):
    return "; ".join(str(x) for x in [uobs.loc[r,"User-observed economic land feature(s)"],uobs.loc[r,"User-observed mountain contours"]] if pd.notna(x)) if r in uobs.index else ""
rec=[]
for r in all512:
    d=draft.loc[r]; c=a.loc[r]; ft=f.loc[r]
    inc_d=d["Country inclusion (draft)"]; inc_c=c.claude_inclusion
    row=dict(Region=r)
    # inclusion
    row["S3 inclusion"]=inc_c; row["S3 inclusion confidence"]=c.inclusion_conf
    row["S3 inclusion basis"]=f"{c.inclusion_note}; p15 fc={c.fc_p15:.3f}, p18 fc={c.fc_p18:.3f}; alpha(p15)={c.alpha_p15:.3f}"
    row["S3 boundary centreline-inside fraction (p15/p18)"]=f"{c.fc_p15:.3f} / {c.fc_p18:.3f}"
    row["S3 inclusion status"]="Unchanged vs draft" if inc_c==inc_d else f"Changed: draft {inc_d} -> {inc_c}"
    # land
    dl=d["Land type (draft)"]; dl=None if pd.isna(dl) else dl
    land_note=str(c.land_note) if pd.notna(c.land_note) else ""
    shade=land_note.startswith("lavender")
    if inc_c=="Outside": land,lst,lconf,lbasis=None,"N/A — outside","High","outside national boundary"
    elif inc_c=="Uncertain" and not c.claude_land: land,lst,lconf,lbasis=None,"Unresolved","Low","inclusion uncertain"
    else:
        cl=c.claude_land
        if cl=="Uncertain": 
            if dl and dl!="Uncertain": land,lst,lconf,lbasis=dl,"Draft retained — source inconclusive","Low",land_note
            else: land,lst,lconf,lbasis=None,"Unresolved — no keyed land type identifiable from source","Low",land_note
        elif shade:
            if dl in ("Rural area","Mountain"): land,lst,lconf,lbasis=dl,"Draft retained — shade-only evidence, consistent but not independently resolvable","Low",land_note
            else: land,lst,lconf,lbasis=None,"Unresolved — shade-only; no keyed land colour identifiable (draft/user value not source-supported)","Low",land_note
        else:
            land=cl; lconf=c.land_conf; lbasis=land_note
            lst="Confirmed by source assessment" if cl==dl else (f"Disputed — draft {dl} vs source {cl}" if dl and dl!="Uncertain" else f"Resolved from source: {cl} (draft {dl or 'blank'})")
    row.update({"S3 land type":land,"S3 land status":lst,"S3 land confidence":lconf,"S3 land evidence":lbasis})
    # economic value
    if inc_c=="Outside": ev,evs=None,"N/A — outside boundary (not a blocker)"
    elif land is None: ev,evs=None,"Null — "+("No keyed land type identifiable from source" if "Unresolved" in lst else "inclusion/land unresolved")
    else: ev,evs=VAL[land],"From land type via case-rule table (highest value wins)"
    row["S3 economic value ($M)"]=ev; row["S3 economic value status"]=evs
    # threat
    dt=d["Threat zone (draft)"]; dt=None if pd.isna(dt) else dt; ct=c.claude_threat if pd.notna(c.claude_threat) else None
    if inc_c=="Outside": th,ths,thc,thb=None,"N/A — outside","High","outside boundary"
    elif ct in THREAT: 
        th,thc,thb=ct,c.threat_conf,str(c.threat_note); ths="Confirmed by source assessment" if ct==dt else (f"Disputed — draft {dt} vs source {ct}" if dt and dt!="Uncertain" else f"Resolved from source (draft {dt or 'blank'})")
    elif str(ct).startswith("Unresolved—source obscured"): th,ths,thc,thb=None,"Unresolved—source obscured","High",str(c.threat_note)
    else: th,ths,thc,thb=None,"Unresolved","Low",str(c.threat_note)
    row.update({"S3 threat zone":th,"S3 threat status":ths,"S3 threat confidence":thc,"S3 threat evidence":thb,"S3 damage probability (%)":PROB.get(th) if th else None})
    # contour
    cc=c.claude_contour; dc=d["Mountain contours (draft)"]; dc=None if pd.isna(dc) else dc
    row["S3 contours (source assessment)"]=cc; row["S3 contour line px in cell"]=int(c.contour_line_px)
    row["S3 contour status"]="N/A — outside" if cc=="Outside" else ("Agrees with draft" if cc==dc else f"Conflict: draft {dc} vs source {cc}")
    row["S3 icon/asset detected (p15)"]=c.icon_detected
    row["User observation (provisional, not verified)"]=uobs_text(r)
    row["S3 verification status"]="Draft — Stage 3 source-assessed; NOT verified"; row["S3 import authorised"]="No"
    rec.append(row)
R=pd.DataFrame(rec).set_index("Region").astype(object)
# ---------- special handling: workstream A/B explicit evidence (pixel counts on the whole cell box, tolerance 14)
r18,_=load("p18"); big=np.load(W+"mask_p18.npy")
def box_counts(r,pal):
    ci,rj=parse(r); x0,x1,y0,y1=cell_box("p18",ci,rj); s=np.zeros(big.shape,bool); s[int(y0):int(y1),int(x0):int(x1)]=True; s&=big
    px=r18[s].astype(float); return {k:int((np.sqrt(((px-np.array(v))**2).sum(1))<=14).sum()) for k,v in pal.items()}
TPAL=dict(THREAT); TPAL["River"]=LAND["River"]
box_ev={r:box_counts(r,TPAL) for r in LISTS["NONRIVER9"]}
for r in ["P2","V2","F6","B7","C7","J16"]:
    ev=box_ev[r]; top=max(THREAT,key=lambda k:ev[k]); n=ev[top]
    if n>=70:
        R.loc[r,["S3 threat zone","S3 threat status","S3 threat confidence"]]=[top,"Confirmed from source pixels (whole-cell count)","High" if n>=150 else "Medium"]
        R.loc[r,"S3 damage probability (%)"]=PROB[top]; R.loc[r,"S3 threat evidence"]=f"p18 whole-cell palette counts (tol14): {ev}; area inside boundary only"
for r in ["U10","V10","L14"]:
    R.loc[r,"S3 threat evidence"]=f"p18 whole-cell palette counts (tol14): {box_ev[r]}"
R.loc["V10",["S3 threat zone","S3 threat status"]]=[None,"N/A — outside (V10 has no silhouette/stroke pixels; not a blocker)"]
R.loc["U10",["S3 threat zone","S3 threat status","S3 threat confidence"]]=[None,"Unresolved — label/border interference; only 12 High-coloured px (<0.4% of cell, consistent with anti-alias bleed from U9)","Low"]; R.loc["U10","S3 damage probability (%)"]=None
R.loc["L14",["S3 threat zone","S3 threat status","S3 threat confidence"]]=[None,"Unresolved—source obscured (only visible fill inside boundary is opaque river colour)","High"]
# C7 / V10 land
R.loc["V10",["S3 land type","S3 land status","S3 economic value ($M)","S3 economic value status","S3 inclusion status"]]=[None,"N/A — outside",None,"N/A — outside boundary (not a blocker)","Outside confirmed on both pages; changed from draft Partial"]
# user-observation 'white / no keyed land type' vs source finding (user evidence kept separate; not overwritten)
for r in R.index:
    uo=str(R.loc[r,"User observation (provisional, not verified)"]); 
    if r in uobs.index:
        feat=str(uobs.loc[r,"User-observed economic land feature(s)"]).lower()
        if (feat.startswith("white") or feat.startswith("no identifiable")) and nn(R.loc[r,"S3 land type"]) and R.loc[r,"S3 inclusion"]!="Outside":
            R.loc[r,"S3 land status"]=str(R.loc[r,"S3 land status"])+" | user described cell as white/no keyed land type; the white seen is the page background outside the boundary, but the in-boundary sliver carries keyed-colour pixels (user observation kept separately, not overwritten)"
R["S3 economic value ($M)"]=pd.to_numeric(R["S3 economic value ($M)"],errors="coerce")
# ---------- write reconciled atlas (all draft source columns preserved)
base=draft.copy(); base.columns=["SOURCE(draft) "+c if c not in("Grid row","Grid column") else c for c in base.columns]
full=base.join(R); full.index.name="Region"; full.reset_index().to_csv(OUT+"EWC26_Stage3_Atlas_RECONCILED.csv",index=False)
# ---------- 288 register
reg=[]
for r in gap288:
    c=a.loc[r]; d=draft.loc[r]; x=R.loc[r]
    unres=[]
    if x["S3 inclusion"]=="Uncertain": unres.append("inclusion uncertain (sliver within registration error)")
    if x["S3 inclusion"]!="Outside":
        if x["S3 land type"] is None or pd.isna(x["S3 land type"]): unres.append("land type unresolved")
        if x["S3 threat zone"] is None or pd.isna(x["S3 threat zone"]): unres.append("threat zone unresolved")
    if "Conflict" in x["S3 contour status"]: unres.append("contour status conflicts with draft")
    if "Disputed" in str(x["S3 land status"]): unres.append("land type disputed vs draft")
    if "Disputed" in str(x["S3 threat status"]): unres.append("threat disputed vs draft")
    confs=[x["S3 inclusion confidence"]]+([x["S3 land confidence"],x["S3 threat confidence"]] if x["S3 inclusion"]!="Outside" else [])
    order={"Low":0,"Medium":1,"High":2}; cmin=min((order.get(q,0) for q in confs if isinstance(q,str)),default=0); cmin=["Low","Medium","High"][cmin]
    changed=[k for k,v in [("inclusion",x["S3 inclusion status"]),("land",str(x["S3 land status"])),("threat",str(x["S3 threat status"])),("contour",x["S3 contour status"])] if ("Changed" in v or "Disputed" in v or "Conflict" in v or "New from source" in v)]
    reg.append({"Region":r,"Stage 2 status":d["Stage 2 visual QA status"],"Reviewer":REVIEWER,"Source pages":"p.15 (boundary, land, contours, icons) + p.18 (threat, boundary corroboration)",
      "Draft inclusion":d["Country inclusion (draft)"],"Observed inclusion":x["S3 inclusion"],"Inclusion confidence":x["S3 inclusion confidence"],"Boundary centreline-inside fraction (p15/p18)":x["S3 boundary centreline-inside fraction (p15/p18)"],
      "Draft land":d["Land type (draft)"],"Observed land type":x["S3 land type"],"Land status":x["S3 land status"],"Land evidence":x["S3 land evidence"],
      "Draft threat":d["Threat zone (draft)"],"Observed threat zone":x["S3 threat zone"],"Threat status":x["S3 threat status"],
      "Draft contours":d["Mountain contours (draft)"],"Observed contours":x["S3 contours (source assessment)"],"Contour line px in cell":x["S3 contour line px in cell"],
      "Named asset / special feature (draft)":d["Named asset / special feature (candidate)"],"Icon disc detected p15":x["S3 icon/asset detected (p15)"],
      "Confidence (minimum across fields)":cmin,"Evidence notes":x["S3 inclusion basis"]+" | land: "+str(x["S3 land evidence"])+" | threat: "+str(x["S3 threat evidence"]),
      "Differences from draft":", ".join(changed) if changed else "none","Unresolved reasons":"; ".join(unres) if unres else "none","Disposition":"Agrees with draft; no change" if not changed and not unres else ("Differs from draft — logged for adjudication" if changed else "Retained unresolved"),"Verification status":"Draft — NOT verified"})
G=pd.DataFrame(reg); G.to_csv(OUT+"EWC26_Stage3_288_Cell_Review_Register.csv",index=False)
R.to_pickle(W+"R.pkl"); json.dump(dict(gap288=gap288,lists=LISTS),open(W+"lists.json","w"))
print("288 rows",len(G),"| differ:",(G["Differences from draft"]!="none").sum(),"| unresolved:",(G["Unresolved reasons"]!="none").sum())
print(R["S3 inclusion"].value_counts().to_dict())
