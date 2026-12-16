"""Independent human review package for the Stage 3 v3 atlas (computational validation != human verification)."""
import os, sys, json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
from PIL import ImageDraw, ImageFont
W=WORK; O=O; RP=O+"review_package/"
A=pd.read_csv(O+"EWC26_Stage3_Atlas_512_v3.csv").set_index("Region"); S24=json.load(open(W+"s24.json"))["S24"]
inc=A["FINAL Country inclusion"]!="Outside"
AB={"Capital":"CAP","Industrial area":"IND","Bridge":"BRG","City":"CTY","Reservoir":"RES","Airport":"AIR","Rural area":"RUR","Forest":"FOR","Mountain":"MTN","River":"RIV"}
TB={"Very Low":"VL","Low":"L","Medium":"M","High":"H","Very High":"VH"}
# ---- priority list
cats={}
def tag(rs,c):
    for r in rs: cats.setdefault(r,[]).append(c)
tag(["B7","I2"],"P1 user directive (white) vs pixel light-grey sliver")
tag(["C15","F6","G8"],"P1 user Rural vs pixel light grey (possible column offset)")
tag(A.index[A["Threat classification status"]=="Imputed assumption"],"P1 imputed threat (river overlay / no visible fill)")
tag(A.index[inc&(A["Inclusion classification status"]!="Source-confirmed")],"P2 border sliver inclusion (20-199 px)")
tag(A.index[(~inc)&(A["Inclusion classification status"]!="Source-confirmed")],"P2 stroke-only cell classed Outside")
tag(A.index[inc&(A["Land classification status"].isin(["Evidence-based interpretation","Imputed assumption"]))],"P2 land is an interpretation")
tag(A.index[inc&(A["Threat classification status"]=="Evidence-based interpretation")],"P2 threat read from sliver")
tag(A.index[inc&(A["Contour classification status"]!="Source-confirmed")],"P2 marginal contour (1-14 px)")
tag(A.index[A["Changes vs v2 FINAL"].str.contains("contours")],"P2 contour changed in v3")
tag([r for r in S24 if r not in("B7","I2","C15","F6","G8")],"P3 24-set: user Mountain agrees with pixels")
tag(A.index[A["FINAL Land type"]=="Bridge"],"P3 bridge adjudication")
tag(["P5","P7","AE7","AE8","X7","B10","C10","D10","T3","U3","U9","V9","W9"],"CAL case anchor (should match case text)")
rows=[]
RANK={'P1':0,'P2':1,'P3':2,'CAL':3}
for r,cs in sorted(cats.items(),key=lambda kv:(min(RANK[c.split()[0]] for c in kv[1]),len(kv[0].rstrip('0123456789')),kv[0])):
    x=A.loc[r]
    rows.append({"Region":r,"Priority":min((c.split()[0] for c in cs),key=lambda z:RANK[z]),"Why review":"; ".join(cs),"Current inclusion":x["FINAL Country inclusion"],"Current land":x["FINAL Land type"] if pd.notna(x["FINAL Land type"]) else "(none — white/unkeyed)",
      "Current value $M":x["FINAL Economic value ($M)"],"Alternative value $M":x["Alternative value ($M)"] if pd.notna(x["Alternative value basis"]) and str(x["Alternative value basis"]).strip() and not str(x["Alternative value basis"]).startswith("Rule II") else "",
      "Current threat":x["FINAL Threat zone"],"Threat status":x["Threat classification status"],"Current contours":x["FINAL Mountain contours"],"User observation":x["Grey-shade user observation (2026-12-17)"] if pd.notna(x["Grey-shade user observation (2026-12-17)"]) else "",
      "Reviewer: inclusion OK? (Y/N)":"","Reviewer: land/value OK? (Y/N)":"","Reviewer: threat OK? (Y/N)":"","Reviewer: contours OK? (Y/N)":"","Reviewer correction":"","Reviewer initials":"","Date":""})
CL=pd.DataFrame(rows); CL.to_csv(RP+"EWC26_Stage3_Review_Checklist_PRIORITY.csv",index=False)
full=A.reset_index()[["Region","FINAL Country inclusion","FINAL Land type","FINAL Economic value ($M)","FINAL Threat zone","FINAL Damage probability if war (%)","FINAL Mountain contours","Land classification status","Threat classification status"]].copy()
for c in ["Reviewer agrees (Y/N)","Reviewer correction","Reviewer initials"]: full[c]=""
full.to_csv(RP+"EWC26_Stage3_Review_Checklist_ALL_512.csv",index=False)
# ---- annotated maps (native raster x2)
for page,key in (("p15","land"),("p18","threat")):
    rgb,al=load(page); im=rgb.astype(np.uint8).copy(); im[al<128]=(255,255,255)
    im=cv2.resize(im,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC); pil=Image.fromarray(im); d=ImageDraw.Draw(pil)
    try: f=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",17); fs=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",14)
    except: f=fs=ImageFont.load_default()
    for ci in range(32):
        for rj in range(1,17):
            r=cell_id(ci,rj); x0,x1,y0,y1=[2*v for v in cell_box(page,ci,rj)]; x=A.loc[r]
            pr=r in cats and any(c.startswith("P1") for c in cats[r])
            d.rectangle([x0,y0,x1,y1],outline=(255,0,255) if pr else (0,0,0),width=4 if pr else 1)
            d.text((x0+4,y0+3),r,fill=(0,0,0),font=fs,stroke_width=2,stroke_fill=(255,255,255))
            if not inc[r]: continue
            if key=="land": lab=(AB.get(x["FINAL Land type"],"WHITE") if pd.notna(x["FINAL Land type"]) else "NONE")+("^" if x["FINAL Mountain contours"]=="Yes" else "")
            else: lab=TB.get(x["FINAL Threat zone"],"?")+("*" if x["Threat classification status"]=="Imputed assumption" else "")
            d.text((x0+4,y0+50),lab,fill=(0,0,0),font=f,stroke_width=3,stroke_fill=(255,255,255))
    d.rectangle([0,0,1500,24],fill=(255,255,255)); d.text((6,3),("LAND v3 (p.15): code = land type, ^ = contours (mountainous); magenta box = P1 priority" if key=="land" else "THREAT v3 (p.18): VL/L/M/H/VH, * = IMPUTED (not source-confirmed); magenta box = P1 priority"),fill=(0,0,0),font=fs)
    pil.save(RP+f"EWC26_Stage3_Annotated_{key}_map_v3.png")
# ---- priority sheets PDF
P={p:load(p) for p in ("p15","p18")}
def tile(r):
    out=[]
    for p in ("p15","p18"):
        rgb,al=P[p]; ci,rj=parse(r); x0,x1,y0,y1=cell_box(p,ci,rj); px,py=x1-x0,y1-y0
        xa,xb,ya,yb=max(int(x0-.5*px),0),min(int(x1+.5*px),2048),max(int(y0-.5*py),0),min(int(y1+.5*py),1005)
        t=rgb[ya:yb,xa:xb].astype(np.uint8).copy(); t[al[ya:yb,xa:xb]<128]=(255,255,255)
        S=300; sx,sy=S/(xb-xa),S/(yb-ya); t=cv2.resize(t,(S,S),interpolation=cv2.INTER_NEAREST)
        cv2.rectangle(t,(int((x0-xa)*sx),int((y0-ya)*sy)),(int((x1-xa)*sx),int((y1-ya)*sy)),(255,0,255),2); out.append(t)
    return np.hstack([out[0],np.full((300,6,3),255,np.uint8),out[1]])
pages=[]; per=6
for k in range(0,len(CL),per):
    pg=Image.new("RGB",(1754,1240),"white"); d=ImageDraw.Draw(pg); d.text((30,12),f"EWC26 Stage 3 v3 — independent review sheets (left: land map p.15, right: threat map p.18; cell outlined in magenta) — page {k//per+1}",fill=(0,0,0),font=fs)
    for j,(_,row) in enumerate(CL.iloc[k:k+per].iterrows()):
        cx=30+(j%2)*870; cy=45+(j//2)*395
        pg.paste(Image.fromarray(tile(row.Region)),(cx,cy+60))
        d.text((cx,cy),f"{row.Region}  [{row.Priority}]  incl={row['Current inclusion']}  land={row['Current land']} (${row['Current value $M']}M)  threat={row['Current threat']}  contours={row['Current contours']}",fill=(0,0,0),font=fs)
        why=row["Why review"]; d.text((cx,cy+20),why[:115],fill=(120,0,120),font=fs); d.text((cx,cy+38),(why[115:230]+("  | user: "+row["User observation"] if row["User observation"] else ""))[:115],fill=(120,0,120),font=fs)
    pages.append(pg)
pages[0].save(RP+"EWC26_Stage3_Review_Sheets_PRIORITY.pdf",save_all=True,append_images=pages[1:],resolution=150)
print(len(CL),"priority cells;",len(pages),"pages;",CL.Priority.value_counts().to_dict())
