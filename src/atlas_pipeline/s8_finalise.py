"""Step 8b: FINAL Stage 3 decisions for all 512 cells (one consistent rule set).
Status taxonomy per field: Source-confirmed | Evidence-based interpretation | Imputed assumption | N/A — Outside.
Nothing is Verified. Imputations are labelled. Writes final.pkl."""
import os, sys, json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
W=WORK; PK=PKIN
R=pd.read_pickle(W+"R.pkl"); a=pd.read_csv(W+"claude_assessment.csv").set_index("region"); u=pd.read_csv(W+"unmix.csv").set_index("region")
b=pd.read_csv(W+"boundary_native.csv").pivot(index="region",columns="page")
draft=pd.read_csv(PK+"EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region")
AREA=61.772*59.8
nn=lambda v: v is not None and not (isinstance(v,float) and np.isnan(v)) and str(v)!="nan"
P={p:load(p) for p in("p15","p18")}; BIG={p:np.load(W+f"mask_{p}.npy") for p in P}; ST={p:np.load(W+f"stroke_{p}.npy") for p in P}
def interior_px(page,rid):
    ci,rj=parse(rid); x0,x1,y0,y1=cell_box(page,ci,rj); s=np.zeros(BIG[page].shape,bool); s[int(round(y0)):int(round(y1)),int(round(x0)):int(round(x1))]=True
    s&=BIG[page]&~ST[page]; px=P[page][0][s].astype(float)
    if len(px)==0: return px
    R_,G_,B_=px[:,0],px[:,1],px[:,2]
    keep=~((R_>232)&(G_>232)&(B_>232))&~((R_<110)&(B_>R_+12)&(B_<150))&~((R_<70)&(G_<70)&(B_<70))&~((R_>G_+35)&(R_>B_+35)&(G_<60))
    return px[keep]
def sliver_class(px,pal,tol=25,minpx=5):
    if len(px)==0: return None,{}
    names=list(pal); P_=np.array([pal[k] for k in names],float); d=np.sqrt(((px[:,None]-P_[None])**2).sum(2)); k=d.argmin(1); m=d.min(1)<=tol
    cnt={names[i]:int(((k==i)&m).sum()) for i in range(len(names)) if ((k==i)&m).sum()>0}
    if not cnt: return None,cnt
    best=max(cnt,key=cnt.get); return (best if cnt[best]>=minpx else None),cnt
cells=[f"{c}{i}" for c in COLS for i in range(1,17)]
F={}
# ---------------- 1. inclusion
for r in cells:
    fc=min(b.loc[r,("fc","p15")],b.loc[r,("fc","p18")]); al=min(b.loc[r,("alpha_frac","p15")],b.loc[r,("alpha_frac","p18")]); stv=max(b.loc[r,("stroke_frac","p15")],b.loc[r,("stroke_frac","p18")])
    inn=int(round(min(b.loc[r,("inner_frac","p15")],b.loc[r,("inner_frac","p18")])*AREA))
    if al<0.004 and stv<0.004: inc,st,cf,why="Outside","Source-confirmed","High","no country silhouette or border stroke in the cell on either map"
    elif fc>=0.95: inc,st,cf,why="Inside","Source-confirmed","High" if stv<0.02 else "Medium",f"centreline-inside fraction {fc:.3f}"
    elif inn>=20:
        inc="Partial"; st="Source-confirmed" if inn>=200 else "Evidence-based interpretation"; cf="High" if inn>=200 else "Medium" if inn>=60 else "Low"
        why=f"border crosses cell; visible territory inside stroke = {inn} px (min of p15/p18); centreline-inside fraction {fc:.3f}"
    else: inc,st,cf,why="Outside","Evidence-based interpretation","Low" if fc>=0.016 else "Medium",f"only the border stroke enters the cell; visible territory inside stroke = {inn} px (<20 px rule); centreline-inside fraction {fc:.3f}"
    F[r]=dict(Region=r,inclusion=inc,inclusion_status=st,inclusion_conf=cf,inclusion_basis=why,fc=fc,interior_px=inn)
# ---------------- 2. land
for r in cells:
    x=F[r]; x.update(land=None,land_status="N/A — Outside",land_conf="",land_basis="",land_alt_rule_II=None)
    if x["inclusion"]=="Outside": continue
    cl=a.loc[r,"claude_land"] if nn(a.loc[r,"claude_land"]) else ""; note=str(a.loc[r,"land_note"]) if nn(a.loc[r,"land_note"]) else ""; conf=a.loc[r,"land_conf"]
    ub=u.loc[r,"unmix_base"] if nn(u.loc[r].get("unmix_base")) else None
    if cl in LAND and not note.startswith("lavender") and not note.startswith("Forest-hue"):
        part_mtn=(cl=="Mountain" and x["inclusion"]=="Partial")   # Mountain read from a border sliver is an interpretation, not a confirmation
        x.update(land=cl,land_status="Source-confirmed" if conf in("High","Medium") and not part_mtn else "Evidence-based interpretation",land_conf=conf,land_basis=f"p15 solid-blob palette match: {note}")
    elif note.startswith("lavender"):
        x.update(land="Mountain",land_status="Evidence-based interpretation",land_conf="Medium" if x["inclusion"]=="Inside" else "Low",
                 land_basis=f"elevation-zone fill only (no flat keyed fill visible); rule I: lavender = Mountain. Unmixing: base {ub}, shade alpha {u.loc[r,'median_alpha']}, median RGB {u.loc[r,'median_rgb']}")
        x["land_alt_rule_II"]=ub
    elif note.startswith("Forest-hue"):
        x.update(land="Forest",land_status="Evidence-based interpretation",land_conf="Low",land_basis=note+f"; Forest > Mountain under highest-value rule")
    else:
        px=interior_px("p15",r); pal=dict(LAND_RASTER); k,cnt=sliver_class(px,pal)
        if k:
            x.update(land=k,land_status="Evidence-based interpretation",land_conf="Low",land_basis=f"sliver classification (all {len(px)} visible fill px inside stroke, tol 25): {cnt}")
        else: x.update(land=None,land_status="PENDING-IMPUTE",land_conf="Low",land_basis=f"sliver has {len(px)} classifiable px: {cnt}")
    # any rule-I Mountain where unmixing shows non-grey base -> highest value
    if x["land"]=="Mountain" and ub in ("Forest","Airport","City","Industrial area","Capital","Reservoir","Bridge") and float(u.loc[r,"median_alpha"])<0.9:
        x.update(land=ub,land_basis=x["land_basis"]+f"; non-grey base {ub} visible under shade -> highest value",land_alt_rule_II=None)
    if x["land"]=="Mountain" and x["land_alt_rule_II"] is None and ub=="Rural area" and float(u.loc[r,"median_alpha"])<0.9: x["land_alt_rule_II"]="Rural area"
# land imputation from the most-inside 4-neighbour
def nbrs(r):
    ci,rj=parse(r); out=[]
    for dc,dr in((0,-1),(0,1),(-1,0),(1,0)):
        c2,r2=ci+dc,rj+dr
        if 0<=c2<32 and 1<=r2<=16: out.append(cell_id(c2,r2))
    return out
for r in cells:
    x=F[r]
    if x["land_status"]=="PENDING-IMPUTE":
        cand=[n for n in nbrs(r) if F[n]["inclusion"]!="Outside" and F[n]["land"]]
        n=max(cand,key=lambda n:F[n]["fc"]) if cand else None
        if n: x.update(land=F[n]["land"],land_status="Imputed assumption",land_conf="Low",land_basis=x["land_basis"]+f"; imputed from adjacent inward cell {n} ({F[n]['land']}) — grid cells carry one fill each and slivers continue the inward cell's zone")
        else: x.update(land=None,land_status="Unresolved — no evidence",land_basis=x["land_basis"])
    x["econ"]=VAL[x["land"]] if x["land"] else None
    x["econ_alt_rule_II"]=VAL[x["land_alt_rule_II"]] if x.get("land_alt_rule_II") else x["econ"]
# ---------------- 3. threat
for r in cells:
    x=F[r]; x.update(threat=None,threat_status="N/A — Outside",threat_conf="",threat_basis="",threat_range="")
    if x["inclusion"]=="Outside": continue
    t=R.loc[r,"S3 threat zone"]; ts=str(R.loc[r,"S3 threat status"]); tc=R.loc[r,"S3 threat confidence"]
    if nn(t) and t in THREAT:
        x.update(threat=t,threat_status="Source-confirmed" if tc in("High","Medium") else "Evidence-based interpretation",threat_conf=tc,threat_basis=f"p18: {R.loc[r,'S3 threat evidence']}")
        continue
    obsc="obscured" in ts or a.loc[r,"claude_threat"]=="Unresolved—source obscured"
    px=interior_px("p18",r); k,cnt=sliver_class(px,THREAT,tol=22,minpx=5)
    if k and not obsc:
        x.update(threat=k,threat_status="Evidence-based interpretation",threat_conf="Low",threat_basis=f"sliver classification of visible p18 fill inside stroke (tol 22): {cnt}")
    else:
        x.update(threat_status="PENDING-IMPUTE",threat_basis=("river fill opaque on p18 (RGB 74,134,208, zero variance); underlying threat colour not present in the PDF" if obsc else f"insufficient visible threat fill ({cnt})"))
order=list(THREAT)
for pss in range(4):
    for r in cells:
        x=F[r]
        if x["threat_status"]!="PENDING-IMPUTE": continue
        nb=[n for n in nbrs(r) if F[n]["inclusion"]!="Outside" and F[n]["threat"] and (pss>0 or F[n]["threat_status"]!="Imputed assumption")]
        if not nb: continue
        zs=[F[n]["threat"] for n in nb]; hi=max(zs,key=order.index); lo=min(zs,key=order.index)
        method="neighbour consensus" if hi==lo else "conservative maximum of adjacent zones"
        x.update(threat=hi,threat_status="Imputed assumption",threat_conf="Low" if hi!=lo or pss>0 else "Medium",
                 threat_basis=x["threat_basis"]+f"; IMPUTED ({method}) from 4-neighbours "+", ".join(f"{n}={F[n]['threat']}" for n in nb)+(f" (pass {pss+1}, uses imputed neighbours)" if pss>0 else ""),
                 threat_range=f"{lo} ({PROB[lo]}%) to {hi} ({PROB[hi]}%)")
for r in cells:
    x=F[r]; x["prob"]=PROB[x["threat"]] if x["threat"] else None
    if x["threat_status"]=="PENDING-IMPUTE": x["threat_status"]="Unresolved — no evidence"
    if x["threat_range"]=="" and x["threat"]: x["threat_range"]=f"{x['threat']} ({x['prob']}%)"
# ---------------- 4. contours (any genuine contour line inside the cell => mountainous)
for r in cells:
    x=F[r]; lp=int(a.loc[r,"contour_line_px"])
    if x["inclusion"]=="Outside": x.update(contour="N/A",contour_status="N/A — Outside",contour_basis=""); continue
    yes=lp>=15
    x.update(contour="Yes" if yes else "No",contour_status="Source-confirmed" if (lp>=60 or lp==0) else "Evidence-based interpretation",
             contour_basis=f"{lp} contour-line px inside cell (lines spanning >62 px; POI rings/labels excluded); threshold 15 px")
    x["mountainous_for_defence"]=x["contour"]
pd.DataFrame(F.values()).set_index("Region").to_pickle(W+"final.pkl")
D=pd.DataFrame(F.values()).set_index("Region")
print(D.inclusion.value_counts().to_dict()); print(D.land_status.value_counts().to_dict()); print(D.threat_status.value_counts().to_dict()); print(D.contour.value_counts().to_dict())
ip=D[D.inclusion!="Outside"]; print("missing econ",list(ip[ip.econ.isna()].index),"missing prob",list(ip[ip.prob.isna()].index))
print(D.loc["J1 K1 L1 AC2 I2 S2 B7 Z11 Q13 C7 AC12 A14 U10 F6 P2 G7 G8 D9 E9".split(),["inclusion","land","land_status","econ","econ_alt_rule_II","threat","threat_status"]].to_string())
