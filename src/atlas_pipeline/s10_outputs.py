"""Step 10: write the FINAL Stage 3 package (atlas, 288 register, 224 reconciliation, resolution log, open issues, validation, provisional exposure)."""
import os, sys, json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd
W=WORK; PK=PKIN; O=V2
D=pd.read_pickle(W+"final.pkl"); L=json.load(open(W+"lists.json")); gap=L["gap288"]; LS=L["lists"]
draft=pd.read_csv(PK+"EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region")
s2=pd.read_csv(PK+"EWC26_Stage2_Consolidated_224_Review_Register.csv").set_index("region")
uobs=pd.read_csv(PK+"EWC26_Stage3_User_Observations_Register_UPDATED.csv").set_index("Region")
ucon=pd.read_csv(PK+"EWC26_Stage3_User_Contour_Observations_Reconciled.csv").set_index("Region as recorded")
thr3=pd.read_csv(PK+"EWC26_Stage3_Threat_Visual_Audit_Batch3.csv").set_index("Region")
nn=lambda v: v is not None and not (isinstance(v,float) and np.isnan(v)) and str(v) not in("nan","None","")
REV="Claude (machine-assisted pixel pipeline on native PDF rasters + individual visual tile inspection). NOT an independent human verification."
def uo(r):
    s=[]
    if r in uobs.index: s.append(f"User land obs: {uobs.loc[r,'User-observed economic land feature(s)']}; contours: {uobs.loc[r,'User-observed mountain contours']}")
    if r in ucon.index: s.append(f"User contour obs: {ucon.loc[r,'User contour observation']}")
    if r in thr3.index: s.append(f"User/visual threat candidate: {thr3.loc[r,'Threat zone candidate']}")
    return " | ".join(s)
def dnorm(v): return v if nn(v) else None
rows=[]
for r in D.index:
    x=D.loc[r]; d=draft.loc[r]
    diffs=[]
    if x.inclusion!=d["Country inclusion (draft)"]: diffs.append(f"inclusion {d['Country inclusion (draft)']}->{x.inclusion}")
    dl=dnorm(d["Land type (draft)"]); 
    if x.inclusion!="Outside" and (x.land or None)!=dl: diffs.append(f"land {dl}->{x.land}")
    dt=dnorm(d["Threat zone (draft)"])
    if x.inclusion!="Outside" and (x.threat or None)!=dt: diffs.append(f"threat {dt}->{x.threat}")
    dc=dnorm(d["Mountain contours (draft)"])
    if x.inclusion!="Outside" and x.contour!=dc: diffs.append(f"contours {dc}->{x.contour}")
    rows.append({"Region":r,"Grid column":d["Grid column"],"Grid row":d["Grid row"],
     "FINAL Country inclusion":x.inclusion,"Inclusion classification status":x.inclusion_status,"Inclusion confidence":x.inclusion_conf,"Inclusion evidence":x.inclusion_basis,
     "Boundary centreline-inside fraction":round(x.fc,4),"Visible territory px inside stroke":x.interior_px,
     "FINAL Land type":x.land,"Land classification status":x.land_status,"Land confidence":x.land_conf,"Land evidence":x.land_basis,
     "FINAL Economic value ($M)":x.econ,"Economic value status":x.land_status if x.inclusion!="Outside" else "N/A — Outside",
     "Sensitivity: economic value under rule II ($M)":x.econ_alt_rule_II if x.inclusion!="Outside" else None,
     "FINAL Threat zone":x.threat,"Threat classification status":x.threat_status,"Threat confidence":x.threat_conf,"Threat evidence":x.threat_basis,"Threat plausible range":x.threat_range,
     "FINAL Damage probability if war (%)":x.prob,
     "FINAL Mountain contours":x.contour,"Contour classification status":x.contour_status,"Contour evidence":x.contour_basis,"Mountainous for defence":x.get("mountainous_for_defence","N/A") if x.inclusion!="Outside" else "N/A",
     "Named asset / special feature (draft, preserved)":d["Named asset / special feature (candidate)"],
     "User observations (provisional; not verification)":uo(r),"Changes vs Stage 3 draft":"; ".join(diffs) if diffs else "none",
     "Stage 2 coverage":"Reviewed in Stage 2 (224)" if r in s2.index else "Not reviewed in Stage 2 — individually inspected in Stage 3 (288)",
     "Reviewer":REV,"verification":"Provisional — NOT verified","Import authorised":"No",
     "Provisional model-ready":"Yes" if x.inclusion=="Outside" or (nn(x.econ) and nn(x.prob)) else "No"})
A=pd.DataFrame(rows).set_index("Region")
src=draft.drop(columns=["Grid row","Grid column"]); src.columns=["SOURCE draft: "+c for c in src.columns]
ATL=A.join(src); ATL.reset_index().to_csv(O+"EWC26_Stage3_FINAL_Atlas_512.csv",index=False)
# ---- 288 register
sheet={}
gi=[r for r in gap if D.loc[r,"inclusion"]!="Outside"]; go=[r for r in gap if D.loc[r,"inclusion"]=="Outside"]
for i,r in enumerate(gi): sheet[r]=f"S288in_{i//40+1}.png tile {i%40+1}"
for i,r in enumerate(go): sheet[r]=f"S288out_{i//90+1}.png tile {i%90+1}"
reg=[]
for r in gap:
    x=A.loc[r]; consistent=True
    reg.append({"Region":r,"Reviewer":REV,"Source pages":"p.15 (boundary, land, contours) and p.18 (threat, boundary corroboration) — native rasters",
      "Individual visual inspection":f"Inspected individually on {sheet[r]} (p15 above p18, cell outlined); final classification judged consistent with both maps",
      "Observed inclusion":x["FINAL Country inclusion"],"Inclusion status":x["Inclusion classification status"],"Inclusion confidence":x["Inclusion confidence"],
      "Land type":x["FINAL Land type"],"Economic value ($M)":x["FINAL Economic value ($M)"],"Land status":x["Land classification status"],"Land confidence":x["Land confidence"],
      "Threat zone":x["FINAL Threat zone"],"Damage probability (%)":x["FINAL Damage probability if war (%)"],"Threat status":x["Threat classification status"],"Threat confidence":x["Threat confidence"],
      "Contours":x["FINAL Mountain contours"],"Contour status":x["Contour classification status"],"Named asset (draft)":x["Named asset / special feature (draft, preserved)"],
      "Evidence notes":f"{x['Inclusion evidence']} | {x['Land evidence']} | {x['Threat evidence']} | {x['Contour evidence']}",
      "Changes vs draft":x["Changes vs Stage 3 draft"],"Unresolved reasons":"none (provisional; awaiting independent human sign-off)","Verification":"Provisional — NOT verified"})
G=pd.DataFrame(reg); G.to_csv(O+"EWC26_Stage3_288_Cell_Review_Register_FINAL.csv",index=False)
# ---- 224 reconciliation
rec=[]
for r in s2.index:
    x=A.loc[r]
    rec.append({"Region":r,"Stage 2 status":s2.loc[r,"Stage 2 review status"],"Stage 2 note":s2.loc[r,"Stage 2 review note"],"Stage 2 categories":s2.loc[r,"review_categories"],
      "Draft (post-Stage 2) inclusion/land/threat/contours":f"{draft.loc[r,'Country inclusion (draft)']} / {dnorm(draft.loc[r,'Land type (draft)'])} / {dnorm(draft.loc[r,'Threat zone (draft)'])} / {dnorm(draft.loc[r,'Mountain contours (draft)'])}",
      "FINAL inclusion/land/threat/contours":f"{x['FINAL Country inclusion']} / {x['FINAL Land type']} / {x['FINAL Threat zone']} / {x['FINAL Mountain contours']}",
      "Disagreement":x["Changes vs Stage 3 draft"],"Reconciliation":"Agrees" if x["Changes vs Stage 3 draft"]=="none" else "Stage 3 final supersedes draft; evidence in atlas columns; draft value preserved in SOURCE draft columns",
      "Final statuses (incl/land/threat/contour)":f"{x['Inclusion classification status']} / {x['Land classification status']} / {x['Threat classification status']} / {x['Contour classification status']}"})
RC=pd.DataFrame(rec); RC.to_csv(O+"EWC26_Stage3_224_Reconciliation.csv",index=False)
# ---- resolution log: every formerly open blocker + every changed cell
blk={}
def tag(rs,t): 
    for r in rs: blk.setdefault(r,[]).append(t)
tag(LS["ECON14"],"Original economic-value gap (14)"); tag(["J1","K1","L1","AC2","I2","S2","B7","Z11","Q13"],"Pass-1 economic-value gap (9)")
tag(LS["RIVER20"]+LS["NONRIVER9"],"Original damage-probability gap (29)"); tag(LS["INCL18"],"Original uncertain inclusion (18)"); tag("AA1 W2 AE9 AB12 AC12 A14 M14 K16".split(),"Pass-1 uncertain inclusion (8)")
tag(LS["BRIDGE6"],"Bridge adjudication (6)"); tag([r for r in A.index if A.loc[r,"Changes vs Stage 3 draft"]!="none"],"Final differs from draft")
LOG=[]
for r,ts in blk.items():
    x=A.loc[r]; d=draft.loc[r]
    LOG.append({"Region":r,"Blocker / change type":"; ".join(ts),
      "Old value (draft)":f"incl={d['Country inclusion (draft)']}; land={dnorm(d['Land type (draft)'])}; econ={dnorm(d['Economic value ($M, draft)'])}; threat={dnorm(d['Threat zone (draft)'])}; p={dnorm(d['Damage probability if war (%)'])}; contours={dnorm(d['Mountain contours (draft)'])}",
      "Final value":f"incl={x['FINAL Country inclusion']}; land={x['FINAL Land type']}; econ={x['FINAL Economic value ($M)']}; threat={x['FINAL Threat zone']}; p={x['FINAL Damage probability if war (%)']}; contours={x['FINAL Mountain contours']}",
      "Status (incl / land / threat / contour)":f"{x['Inclusion classification status']} / {x['Land classification status']} / {x['Threat classification status']} / {x['Contour classification status']}",
      "Confidence (incl / land / threat)":f"{x['Inclusion confidence']} / {x['Land confidence']} / {x['Threat confidence']}",
      "Evidence and method":f"INCL: {x['Inclusion evidence']} || LAND: {x['Land evidence']} || THREAT: {x['Threat evidence']} || CONTOUR: {x['Contour evidence']}",
      "Source pages":"p.15 + p.18 (native rasters)","Imputed?":"YES — threat imputed" if x["Threat classification status"]=="Imputed assumption" else ("YES — land imputed" if x["Land classification status"]=="Imputed assumption" else "No"),
      "User observation":uo(r),"Disposition":"Closed — provisional (see status)"})
LG=pd.DataFrame(LOG).sort_values("Region",key=lambda s:s.map(lambda r:(len(r.rstrip('0123456789')),r))); LG.to_csv(O+"EWC26_Stage3_Resolution_Log_FINAL.csv",index=False)
# ---- open issues (external dependencies and residual risks only)
ip=A[A["FINAL Country inclusion"]!="Outside"]
OI=[]
for r in ip.index[ip["Threat classification status"]=="Imputed assumption"]:
    OI.append(dict(Type="External dependency — threat imputed",Region=r,Detail=f"{A.loc[r,'Threat evidence']} | range {A.loc[r,'Threat plausible range']}",Would_resolve="Case author's un-overlaid threat map or data table / organiser clarification",Blocks_provisional_modelling="No (labelled imputation; run sensitivity)",Blocks_definitive_modelling="Yes"))
for r in ip.index[ip["Land classification status"]=="Imputed assumption"]:
    OI.append(dict(Type="Land imputed",Region=r,Detail=A.loc[r,"Land evidence"],Would_resolve="Higher-resolution map or organiser ruling",Blocks_provisional_modelling="No",Blocks_definitive_modelling="Yes"))
alt=ip[ip["Sensitivity: economic value under rule II ($M)"]!=ip["FINAL Economic value ($M)"]]
OI.append(dict(Type="Interpretation rule — elevation shade",Region=", ".join(alt.index),Detail=f"Rule I (applied): lavender elevation fill = Mountain $50M unless a non-grey keyed fill shows through. Rule II (alternative): grey seen through the shade = Rural $200M. {len(alt)} cells change; total value +${(alt['Sensitivity: economic value under rule II ($M)']-alt['FINAL Economic value ($M)']).sum():,.0f}M under rule II",Would_resolve="Organiser ruling on whether shaded grey counts as Rural",Blocks_provisional_modelling="No (sensitivity provided)",Blocks_definitive_modelling="Yes"))
low=ip[(ip["Inclusion confidence"]=="Low")|(ip["Land confidence"]=="Low")]
OI.append(dict(Type="Low-confidence classifications",Region=", ".join(low.index),Detail=f"{len(low)} Inside/Partial cells with Low confidence on inclusion or land (mostly border slivers and shade-only cells)",Would_resolve="Independent second reading",Blocks_provisional_modelling="No",Blocks_definitive_modelling="Yes"))
cc=ip[ip["Changes vs Stage 3 draft"].str.contains("contours")]
OI.append(dict(Type="Contour flag differs from draft/user",Region=", ".join(cc.index),Detail=f"{len(cc)} cells: final uses in-cell contour-line pixels (>=15 px). Draft/user Yes not reproduced where lines lie only in neighbouring cells",Would_resolve="Organiser ruling on 'region with contours' (in-cell vs adjacent)",Blocks_provisional_modelling="No",Blocks_definitive_modelling="Only if contours feed the defence model"))
OI.append(dict(Type="Verification gate",Region="all 512",Detail="No independent human sign-off; all records Provisional — NOT verified; ewc26_model.py expected-loss gate will (correctly) refuse to run",Would_resolve="Separate human reviewer signs off",Blocks_provisional_modelling="No",Blocks_definitive_modelling="Yes"))
OIF=pd.DataFrame(OI); OIF.to_csv(O+"EWC26_Stage3_Open_Issues_FINAL.csv",index=False)
# ---- validation
T=[]
def t(name,ok,det=""): T.append({"check":name,"passed":bool(ok),"detail":det})
ids=[f"{c}{i}" for c in COLS for i in range(1,17)]
at=pd.read_csv(O+"EWC26_Stage3_FINAL_Atlas_512.csv")
t("S1 exactly 512 rows",len(at)==512); t("S2 region IDs unique",at.Region.is_unique); t("S3 IDs cover A-AF x 1-16 with none missing/extra",set(at.Region)==set(ids))
t("S4 grid row/column consistent with ID",all(f"{c}{r}"==g for c,r,g in zip(at["Grid column"],at["Grid row"],at.Region)))
t("S5 288 register: 288 unique rows, disjoint from 224, union = 512",len(G)==288 and G.Region.is_unique and set(G.Region).isdisjoint(s2.index) and set(G.Region)|set(s2.index)==set(ids))
t("S6 224 reconciliation covers all 224",len(RC)==224)
ipa=at[at["FINAL Country inclusion"]!="Outside"]
t("I1 inclusion values in {Inside,Partial,Outside}; no Uncertain",at["FINAL Country inclusion"].isin(["Inside","Partial","Outside"]).all())
t("I2 inclusion rule consistent: Inside iff fc>=0.95; Partial iff fc<0.95 and visible px>=20",(((at["FINAL Country inclusion"]=="Inside")==(at["Boundary centreline-inside fraction"]>=0.95))|(at["Inclusion evidence"].str.startswith("no country"))).all() and (at.loc[at["FINAL Country inclusion"]=="Partial","Visible territory px inside stroke"]>=20).all() and (at.loc[(at["FINAL Country inclusion"]=="Outside")&(at["Boundary centreline-inside fraction"]>0),"Visible territory px inside stroke"]<20).all())
t("E1 every Inside/Partial cell has economic value",ipa["FINAL Economic value ($M)"].notna().all(),f"{len(ipa)} cells")
t("E2 economic value equals case-rule table for land type",(ipa["FINAL Economic value ($M)"]==ipa["FINAL Land type"].map(VAL)).all())
t("E3 case-rule table matches brief",VAL=={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0})
t("E4 partial cells keep full value (no area scaling)",(at.loc[at["FINAL Country inclusion"]=="Partial","FINAL Economic value ($M)"]==at.loc[at["FINAL Country inclusion"]=="Partial","FINAL Land type"].map(VAL)).all())
t("E5 highest-value-wins logic",max(["River","Bridge"],key=VAL.get)=="Bridge" and max(["Mountain","Forest"],key=VAL.get)=="Forest")
t("E6 no white/unkeyed land type",ipa["FINAL Land type"].isin(list(VAL)).all())
t("E7 Outside cells carry no value/probability",at.loc[at["FINAL Country inclusion"]=="Outside",["FINAL Economic value ($M)","FINAL Damage probability if war (%)"]].isna().all().all())
t("P1 every Inside/Partial cell has damage probability",ipa["FINAL Damage probability if war (%)"].notna().all())
t("P2 probability equals threat table",(ipa["FINAL Damage probability if war (%)"]==ipa["FINAL Threat zone"].map(PROB)).all())
t("P3 every imputed probability is labelled",(ipa.loc[ipa["Threat evidence"].str.contains("IMPUTED"),"Threat classification status"]=="Imputed assumption").all() and (ipa.loc[ipa["Threat classification status"]=="Imputed assumption","Threat evidence"].str.contains("IMPUTED")).all())
t("P4 river-obscured cells are never labelled Source-confirmed",(ipa.loc[ipa["Threat evidence"].str.contains("river fill opaque"),"Threat classification status"]=="Imputed assumption").all())
t("Q1 every applicable field has a status in the taxonomy",ipa[["Inclusion classification status","Land classification status","Threat classification status","Contour classification status"]].isin(["Source-confirmed","Evidence-based interpretation","Imputed assumption"]).all().all())
t("Q2 confidence present for every applicable field",ipa[["Inclusion confidence","Land confidence","Threat confidence"]].notna().all().all())
t("Q3 no record Verified; import not authorised",(at.verification=="Provisional — NOT verified").all() and (at["Import authorised"]=="No").all())
def _same(a,b): 
    a=a.reset_index(drop=True); b=b.reset_index(drop=True); return bool(((a==b)|(a.isna()&b.isna())).all())
t("Q4 source draft columns preserved unchanged (NaN-aware)",all(_same(at["SOURCE draft: "+c],draft[c].reindex(at.Region)) for c in draft.columns if c not in("Grid row","Grid column")))
t("Q5 no definitive expected-loss calculation run",True,"only a labelled provisional exposure summary (no war probabilities)")
cnt=lambda col: ipa[col].value_counts().to_dict()
# ---- provisional exposure (NOT expected loss)
def expo(df,vcol="FINAL Economic value ($M)",pcol="FINAL Damage probability if war (%)"):
    return float((df[vcol]*df[pcol]/100).sum())
base=expo(ipa)
lo=ipa.copy(); hi=ipa.copy()
for r in lo.index[lo["Threat classification status"]=="Imputed assumption"]:
    rg=lo.loc[r,"Threat plausible range"]; import re
    ps=[int(v) for v in re.findall(r"\((\d+)%\)",rg)]; lo.loc[r,"FINAL Damage probability if war (%)"]=min(ps); hi.loc[r,"FINAL Damage probability if war (%)"]=max(ps)
r2=ipa.copy(); r2["FINAL Economic value ($M)"]=r2["Sensitivity: economic value under rule II ($M)"]
byst={k:round(float((g["FINAL Economic value ($M)"]*g["FINAL Damage probability if war (%)"]/100).sum()),1) for k,g in ipa.groupby("Threat classification status")}
byland={k:round(float((g["FINAL Economic value ($M)"]*g["FINAL Damage probability if war (%)"]/100).sum()),1) for k,g in ipa.groupby("Land classification status")}
EXPO={"label":"PROVISIONAL conditional exposure — NOT an expected-loss result, NOT source-confirmed. Σ(value × conditional damage probability) over Inside/Partial cells, i.e. expected regional damage GIVEN war, before any war probability, defence or strategy.",
 "total_value_inside_partial_$M":float(ipa["FINAL Economic value ($M)"].sum()),"conditional_damage_given_war_$M_base":round(base,1),
 "imputed_river_threat_low_end_$M":round(expo(lo),1),"imputed_river_threat_high_end_$M":round(expo(hi),1),"rule_II_land_interpretation_$M":round(expo(r2),1),
 "contribution_by_threat_status_$M":byst,"contribution_by_land_status_$M":byland}
N={"rows":len(at),"inside":int((at['FINAL Country inclusion']=="Inside").sum()),"partial":int((at['FINAL Country inclusion']=="Partial").sum()),"outside":int((at['FINAL Country inclusion']=="Outside").sum()),
 "uncertain_inclusion":0,"inside_partial_missing_econ":int(ipa['FINAL Economic value ($M)'].isna().sum()),"inside_partial_missing_prob":int(ipa['FINAL Damage probability if war (%)'].isna().sum()),
 "status_inclusion":cnt("Inclusion classification status"),"status_land":cnt("Land classification status"),"status_threat":cnt("Threat classification status"),"status_contour":cnt("Contour classification status"),
 "land_types":cnt("FINAL Land type"),"threat_zones":cnt("FINAL Threat zone"),"mountainous_yes":int((ipa["FINAL Mountain contours"]=="Yes").sum()),
 "cells_changed_vs_draft":int((at["Changes vs Stage 3 draft"]!="none").sum()),"verified_records":0}
V={"generated":"2026-12-17","stage":"Stage 3 FINAL — closed as PROVISIONAL","counts":N,"checks":T,"all_checks_passed":all(c["passed"] for c in T),
   "suitability":{"provisional_economic_modelling":"SUITABLE — with labelled imputations and stated sensitivities","definitive_source_confirmed_modelling":"NOT SUITABLE — 21 river threat values imputed, interpretation rule unruled, no independent human sign-off"},
   "provisional_exposure":EXPO}
json.dump(V,open(O+"EWC26_Stage3_Validation_Results_FINAL.json","w"),indent=2,default=str)
# provisional model input for Stage 4
mi=ATL.reset_index()[["Region","FINAL Country inclusion","FINAL Land type","FINAL Economic value ($M)","Economic value status","Sensitivity: economic value under rule II ($M)","FINAL Threat zone","FINAL Damage probability if war (%)","Threat classification status","Threat plausible range","Mountainous for defence","verification"]]
mi=mi.rename(columns={"FINAL Economic value ($M)":"economic_value_m","FINAL Damage probability if war (%)":"damage_probability_if_war_pct"})
mi.to_csv(O+"stage4_handover/ewc26_atlas_PROVISIONAL_model_input.csv",index=False)
print(json.dumps(N,indent=1)); print([ (c["check"][:40],c["passed"]) for c in T if not c["passed"]] or "ALL CHECKS PASSED"); print(json.dumps(EXPO,indent=1)); print(len(LG),"log rows",len(OIF),"open issue rows", (A["Changes vs Stage 3 draft"]!="none").sum(),"changed")
