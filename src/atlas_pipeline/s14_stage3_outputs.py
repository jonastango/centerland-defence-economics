"""Stage 3 v3 outputs: registers, reconciliation, resolution log, open issues, validation, model input, review package."""
import os, sys, json, re, hashlib; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, cv2
W=WORK; O=O; RP=O+"review_package/"; PK=PKIN; V2=V2
A=pd.read_csv(O+"EWC26_Stage3_Atlas_512_v3.csv").set_index("Region")
for _c in ["Grey-shade user observation (2026-12-17)","User observation agreement","Alternative value basis"]: A[_c]=A[_c].fillna("")
S24=json.load(open(W+"s24.json"))["S24"]
draft=pd.read_csv(PK+"EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region"); s2=pd.read_csv(PK+"EWC26_Stage2_Consolidated_224_Review_Register.csv").set_index("region")
gap=json.load(open(W+"lists.json"))["gap288"]; inc=A["FINAL Country inclusion"]!="Outside"; ip=A[inc]
# ---- 288 register v3 (from v2 register, fields refreshed from v3 atlas)
G=pd.read_csv(V2+"EWC26_Stage3_288_Cell_Review_Register_FINAL.csv").set_index("Region")
for r in G.index:
    G.loc[r,"Land type"]=A.loc[r,"FINAL Land type"]; G.loc[r,"Economic value ($M)"]=A.loc[r,"FINAL Economic value ($M)"]; G.loc[r,"Land status"]=A.loc[r,"Land classification status"]
    G.loc[r,"Contours"]=A.loc[r,"FINAL Mountain contours"]; G.loc[r,"Contour status"]=A.loc[r,"Contour classification status"]
    G.loc[r,"Changes vs v2"]=A.loc[r,"Changes vs v2 FINAL"]
G["Evidence notes"]=G["Evidence notes"].map(lambda s: re.sub(r"[Ll]avender","light grey",str(s)))
G["Atlas version"]="v3"; G.reset_index().to_csv(O+"EWC26_Stage3_288_Cell_Review_Register_v3.csv",index=False)
# ---- 224 reconciliation v3
RC=pd.read_csv(V2+"EWC26_Stage3_224_Reconciliation.csv").set_index("Region")
for r in RC.index:
    x=A.loc[r]; RC.loc[r,"FINAL inclusion/land/threat/contours"]=f"{x['FINAL Country inclusion']} / {x['FINAL Land type']} / {x['FINAL Threat zone']} / {x['FINAL Mountain contours']}"
    RC.loc[r,"Changes vs v2"]=x["Changes vs v2 FINAL"]; RC.loc[r,"User observation (2026-12-17)"]=x["Grey-shade user observation (2026-12-17)"]
RC.reset_index().to_csv(O+"EWC26_Stage3_224_Reconciliation_v3.csv",index=False)
# ---- resolution log v3 = v2 log refreshed + v3 decisions
LG=pd.read_csv(V2+"EWC26_Stage3_Resolution_Log_FINAL.csv")
LG["Evidence and method"]=LG["Evidence and method"].map(lambda s: re.sub(r"[Ll]avender","light grey",str(s)))
new=[]
for r in A.index[(A["Changes vs v2 FINAL"]!="none")|(A["In 24-cell shading-sensitivity set"]=="Yes")|(A.index=="H8")]:
    x=A.loc[r]
    new.append({"Region":r,"Blocker / change type":"v3: "+("24-cell shading set" if r in S24 else "")+(" ; contour rule v2" if "contours" in x["Changes vs v2 FINAL"] else "")+(" ; user observation" if x["Grey-shade user observation (2026-12-17)"] else ""),
      "Old value (draft)":f"v2: land={x['v2 FINAL Land type']}; econ={x['v2 FINAL Economic value ($M)']}; contours={x['v2 FINAL Mountain contours']}",
      "Final value":f"v3: land={x['FINAL Land type']}; econ={x['FINAL Economic value ($M)']}; contours={x['FINAL Mountain contours']}; alt value={x['Alternative value ($M)']} ({x['Alternative value basis']})",
      "Status (incl / land / threat / contour)":f"{x['Inclusion classification status']} / {x['Land classification status']} / {x['Threat classification status']} / {x['Contour classification status']}",
      "Confidence (incl / land / threat)":f"{x['Inclusion confidence']} / {x['Land confidence']} / {x['Threat confidence']}",
      "Evidence and method":f"LAND: {x['Land evidence']} || CONTOUR: {x['Contour evidence']}","Source pages":"p.15 (+p.16 rules)","Imputed?":"No",
      "User observation":x["Grey-shade user observation (2026-12-17)"]+(" — "+x["User observation agreement"] if x["User observation agreement"] else ""),"Disposition":"Closed in v3 — provisional"})
LG=pd.concat([LG,pd.DataFrame(new)],ignore_index=True); LG.to_csv(O+"EWC26_Stage3_Resolution_Log_v3.csv",index=False)
# ---- open issues v3
OI=[]
def add(t,r,d,res,bp,bd): OI.append(dict(Type=t,Regions=r,Detail=d,What_would_resolve=res,Blocks_provisional_modelling=bp,Blocks_definitive_modelling=bd))
imp=ip.index[ip["Threat classification status"]=="Imputed assumption"]
add("External dependency — threat under river overlay",", ".join(imp),f"{len(imp)} threat zones imputed from 4-neighbours (21 river cells + AC12). The case PDF has one opaque raster; no threat table or underlying layer exists (checked p.18-19 text, raster, SVG). River cells are $0 value, so exposure effect is $0; AC12 $50M x 10% = $5M.","Organiser/author data or clarification","No","Yes (labelled imputation)")
add("User directive vs pixel evidence","B7, I2","User: white/uncoloured, not in key -> no value (applied). Pixels: light-grey shaded sliver inside border; white seen is page background outside border. Value effect if Mountain: +$100M total, +$10M conditional exposure.","Independent reviewer decision","No","Yes")
add("User observation vs pixel evidence","C15, F6, G8","User: Rural. Pixels: light grey only, identical tone to user-Mountain cells; each has a flat-Rural eastern neighbour (possible column offset). Retained Mountain; Rural alternative = +$450M total value.","Independent reviewer re-read with grid overlay (review_package annotated map)","No","Yes")
lowi=ip.index[ip["Inclusion classification status"]!="Source-confirmed"]; so=A.index[(~inc)&(A["Inclusion classification status"]!="Source-confirmed")]
add("Boundary slivers",", ".join(list(lowi)+list(so)),f"{len(lowi)} Partial slivers with 20-199 visible px and {len(so)} stroke-only cells classed Outside under the 20-px rule","Organiser ruling on border-touch cells / reviewer check","No","Yes")
mc=ip.index[ip["Contour classification status"]!="Source-confirmed"]
add("Marginal contours",", ".join(mc),"1-14 contour px inside cell (lines clip the cell); counted under 'any region containing contour lines'","Reviewer check (affects tank eligibility/radar siting only, not value)","No","Only if defence rules use them")
add("Independent human sign-off","all 512","No independent human verification; every row 'Provisional — NOT verified'; ewc26_model.py gate blocks definitive expected loss (unchanged)","Reviewer completes review_package and signs SIGN_OFF_FORM.md","No","Yes")
pd.DataFrame(OI).to_csv(O+"EWC26_Stage3_Open_Issues_v3.csv",index=False)
# ---- model input v3
MI=A.reset_index()[["Region","FINAL Country inclusion","FINAL Land type","FINAL Economic value ($M)","Value used in provisional exposure ($M)","Value-used note","Land classification status","Alternative value ($M)","Alternative value basis",
   "FINAL Threat zone","FINAL Damage probability if war (%)","Threat classification status","Threat plausible range","FINAL Mountain contours","Mountainous for defence","verification"]]
MI=MI.rename(columns={"FINAL Economic value ($M)":"economic_value_m","FINAL Damage probability if war (%)":"damage_probability_if_war_pct"})
MI.to_csv(O+"ewc26_atlas_PROVISIONAL_model_input_v3.csv",index=False)
# ---- validation
T=[]
def t(n,ok,d=""): T.append({"check":n,"passed":bool(ok),"detail":d})
ids=[f"{c}{i}" for c in COLS for i in range(1,17)]
t("512 rows, unique IDs, exact A-AF x 1-16",len(A)==512 and A.index.is_unique and set(A.index)==set(ids))
t("grid row/column consistent",all(f"{c}{r}"==g for g,c,r in zip(A.index,A["Grid column"],A["Grid row"])))
t("288 register: 288 unique, disjoint from 224, union 512",len(G)==288 and set(G.index).isdisjoint(s2.index) and set(G.index)|set(s2.index)==set(ids))
t("inclusion has no Uncertain",A["FINAL Country inclusion"].isin(["Inside","Partial","Outside"]).all(),A["FINAL Country inclusion"].value_counts().to_dict())
t("24-cell set re-derived from v2 data and equals user list minus H8",sorted(S24)==sorted([k for k in ["A12","B7","C15","D14","E14","F6","G8","I2","J1","K1","L1","F13","F14","J2","J3","J4","K4","O1","O2","O3","P2","P3","AB10","AC10"]]),", ".join(S24))
t("B7 and I2 unclassified (no land type, no value)",A.loc[["B7","I2"],"FINAL Land type"].isna().all() and A.loc[["B7","I2"],"FINAL Economic value ($M)"].isna().all())
t("every other Inside/Partial cell has a keyed land type",ip.drop(["B7","I2"])["FINAL Land type"].isin(list(VAL)).all())
t("economic value == case table (highest-value logic) for all valued cells",(ip["FINAL Economic value ($M)"].dropna()==ip.loc[ip["FINAL Economic value ($M)"].notna(),"FINAL Land type"].map(VAL)).all())
t("case value table matches p.15",VAL=={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0})
t("every Inside/Partial cell has a damage probability equal to threat table",ip["FINAL Damage probability if war (%)"].notna().all() and (ip["FINAL Damage probability if war (%)"]==ip["FINAL Threat zone"].map(PROB)).all())
t("imputed probabilities labelled; river cells never Source-confirmed",(ip.loc[ip["Threat evidence"].str.contains("river fill opaque",na=False),"Threat classification status"]=="Imputed assumption").all())
t("Outside cells carry no value/probability",A.loc[~inc,["FINAL Economic value ($M)","FINAL Damage probability if war (%)"]].isna().all().all())
t("ANCHOR p.15: Capital = 10 regions",(A["FINAL Land type"]=="Capital").sum()==10)
t("ANCHOR p.16: P5 Forest $100M and mountainous",A.loc["P5","FINAL Land type"]=="Forest" and A.loc["P5","FINAL Economic value ($M)"]==100 and A.loc["P5","FINAL Mountain contours"]=="Yes")
t("ANCHOR p.16: P7 not mountainous",A.loc["P7","FINAL Mountain contours"]=="No")
t("ANCHOR p.16: AE7 and AE8 $200M (partial, full value)",(A.loc[["AE7","AE8"],"FINAL Economic value ($M)"]==200).all() and (A.loc[["AE7","AE8"],"FINAL Country inclusion"]=="Partial").all())
t("ANCHOR p.29-30: X7 High threat (40%), not mountain/river",A.loc["X7","FINAL Threat zone"]=="High" and A.loc["X7","FINAL Land type"] not in("Mountain","River") and A.loc["X7","FINAL Mountain contours"]=="No")
t("ANCHOR p.25: Capital Airport 3 regions + Northern Airstrip 2 regions",sorted(A.index[A["FINAL Land type"]=="Airport"])==sorted(["T3","U3","U9","V9","W9"]))
t("ANCHOR p.20: Western Mountain Pass B10-D10 inside Centerland",(A.loc[["B10","C10","D10"],"FINAL Country inclusion"]=="Inside").all())
t("bridge-deck outlines not counted as contours (Y3,Y6,Z3,Z6,N6,M9)",(A.loc[["Y3","Y6","Z3","Z6","N6","M9"],"FINAL Mountain contours"]=="No").all())
t("no 'lavender' wording remains in atlas",not A.astype(str).apply(lambda s:s.str.contains("avender")).any().any())
t("all records Provisional — NOT verified; import No",(A.verification=="Provisional — NOT verified").all() and (A["Import authorised"]=="No").all())
t("draft source columns preserved",all(((A["SOURCE draft: "+c].reset_index(drop=True)==draft[c].reindex(A.index).reset_index(drop=True))|(A["SOURCE draft: "+c].isna().reset_index(drop=True)&draft[c].reindex(A.index).isna().reset_index(drop=True))).all() for c in draft.columns if c not in("Grid row","Grid column")))
gate=open(MODEL,"rb").read()
t("ewc26_model.py gate source unchanged (sha256 equals original upload 3da064f8…)",hashlib.sha256(gate).hexdigest()==MODEL_SHA256,hashlib.sha256(gate).hexdigest()[:16])
vu=ip["Value used in provisional exposure ($M)"]; q=ip["FINAL Damage probability if war (%)"]/100
alt=ip["Alternative value ($M)"].fillna(0)
EXP={"total_value_inside_partial_$M":float(vu.sum()),"conditional_exposure_given_war_$M":round(float((vu*q).sum()),1),
     "alt_user_C15_F6_G8_Rural_$M":round(float((vu.where(~ip.index.isin(["C15","F6","G8"]),200)*q).sum()),1),
     "alt_B7_I2_Mountain_$M":round(float((vu.where(~ip.index.isin(["B7","I2"]),50)*q).sum()),1),
     "superseded_rule_II_v2_$M":75535.0,"v2_base_$M":74980.0}
V={"atlas_version":"v3","generated":"2026-12-17","checks":T,"all_passed":all(x["passed"] for x in T),"counts":{"inside":int((A['FINAL Country inclusion']=='Inside').sum()),"partial":int((A['FINAL Country inclusion']=='Partial').sum()),"outside":int((~inc).sum()),
  "valued_cells":int(ip["FINAL Economic value ($M)"].notna().sum()),"unkeyed_white_cells":["B7","I2"],"mountainous_yes":int((ip["FINAL Mountain contours"]=="Yes").sum()),
  "status_land":ip["Land classification status"].value_counts().to_dict(),"status_threat":ip["Threat classification status"].value_counts().to_dict(),"status_inclusion":ip["Inclusion classification status"].value_counts().to_dict(),
  "status_contour":ip["Contour classification status"].value_counts().to_dict(),"verified_records":0},"exposure":EXP,
  "fitness":{"provisional_modelling":"Suitable (labelled imputations + sensitivities)","definitive_modelling":"Blocked — independent human sign-off outstanding; gate unchanged"}}
json.dump(V,open(O+"EWC26_Stage3_Validation_v3.json","w"),indent=2,default=str)
print([(x["check"][:60],x["passed"]) for x in T if not x["passed"]] or "ALL PASS",len(T)); print(json.dumps(V["counts"],default=str)); print(EXP)
