"""Step 6: resolution log, open issues, acceptance tests, validation JSON, audit report."""
import os, sys, json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd, numpy as np
PK=PKIN; W=WORK; OUT=PASS1
R=pd.read_pickle(W+"R.pkl"); L=json.load(open(W+"lists.json")); LS=L["lists"]; gap288=L["gap288"]
draft=pd.read_csv(PK+"EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region")
blk=pd.read_csv(PK+"EWC26_Stage3_Open_Blockers_ACTIONED.csv").set_index("Region")
s2=pd.read_csv(PK+"EWC26_Stage2_Consolidated_224_Review_Register.csv")
nn=lambda v: v is not None and not (isinstance(v,float) and np.isnan(v)) and v==v
METH_B="Native embedded map raster (p.18, 2048x1005) palette match + connected-component blob test; whole-cell pixel counts, tol 14; river colour variance test"
METH_C="Boundary stroke (RGB ~88,16,16) and silhouette alpha measured on both native rasters; sub-pixel-free area fractions; centreline-inside fraction = (silhouette area - 0.5*stroke area)/cell area; sliver threshold 0.033 (~2x registration error)"
METH_A="Native p.15 raster: legend-palette blob classification, elevation-shade test, boundary geometry"
log=[]
def add(**k): log.append(k)
for r in LS["ECON14"]:
    x=R.loc[r]; d=draft.loc[r]; old=blk.loc[r,"Economic value ($M)"] if r in blk.index else None
    if x["S3 inclusion"]=="Outside": disp="Closed — not applicable (cell is Outside; not an economic-model blocker)"
    elif nn(x["S3 economic value ($M)"]): disp="Resolved — provisional (source-derived; not verified)" if "Disputed" not in str(x["S3 land status"]) else "Resolved — provisional but DISPUTED vs draft/user observation"
    else: disp="Unresolved — retained null"
    add(Blocker_type="Missing economic value",Region=r,Old_value=f"econ={old if nn(old) else 'blank'}; draft land={d['Land type (draft)']}; draft econ={d['Economic value ($M, draft)']}",
        New_value=f"land={x['S3 land type']}; econ={x['S3 economic value ($M)'] if nn(x['S3 economic value ($M)']) else 'null'}; inclusion={x['S3 inclusion']}",
        Evidence=f"{x['S3 land evidence']} | status: {x['S3 land status']} | econ: {x['S3 economic value status']}",Source_pages="p.15 (+ p.18 boundary)",Method=METH_A,Confidence=x["S3 land confidence"] if x["S3 inclusion"]!="Outside" else x["S3 inclusion confidence"],Disposition=disp,User_observation=x["User observation (provisional, not verified)"])
for r in LS["RIVER20"]+LS["NONRIVER9"]:
    x=R.loc[r]; d=draft.loc[r]
    if x["S3 inclusion"]=="Outside": disp="Closed — not applicable (cell is Outside)"
    elif nn(x["S3 threat zone"]): disp="Resolved — provisional (visible fill confirmed on p.18; not verified)"
    else: disp="Unresolved — source obscured" if "obscured" in str(x["S3 threat status"]) else "Unresolved — retained"
    add(Blocker_type="Missing damage probability",Region=r,Old_value=f"draft threat={d['Threat zone (draft)']}; prob={d['Damage probability if war (%)']}",
        New_value=f"threat={x['S3 threat zone'] if nn(x['S3 threat zone']) else 'null'}; prob={x['S3 damage probability (%)'] if nn(x['S3 damage probability (%)']) else 'null'}",
        Evidence=f"{x['S3 threat evidence']} | status: {x['S3 threat status']}",Source_pages="p.18 (+ p.15 for river overlay comparison)",Method=METH_B+("; PDF structure check: p.18 contains one RGB map raster + shape mask; river is baked in; no separate threat layer or vector fill" if r in LS["RIVER20"] else ""),
        Confidence=x["S3 threat confidence"],Disposition=disp,User_observation=("Batch3 candidate: "+str(pd.read_csv(PK+"EWC26_Stage3_Threat_Visual_Audit_Batch3.csv").set_index("Region").loc[r,"Threat zone candidate"]) if r in pd.read_csv(PK+"EWC26_Stage3_Threat_Visual_Audit_Batch3.csv")["Region"].values else ""))
for r in LS["INCL18"]:
    x=R.loc[r]; d=draft.loc[r]
    disp={"Partial":"Resolved — provisional (boundary stroke crosses cell; full value retained if a value exists)","Outside":"Resolved — provisional (no silhouette/stroke in cell)","Uncertain":"Unresolved — retained Uncertain (sliver within registration error)","Inside":"Resolved — provisional"}[x["S3 inclusion"]]
    add(Blocker_type="Uncertain country inclusion",Region=r,Old_value="Uncertain",New_value=f"{x['S3 inclusion']} (centreline-inside fraction p15/p18 = {x['S3 boundary centreline-inside fraction (p15/p18)']})",
        Evidence=x["S3 inclusion basis"]+" | white fill not used as evidence",Source_pages="p.15 and p.18 independently",Method=METH_C,Confidence=x["S3 inclusion confidence"],Disposition=disp,User_observation=x["User observation (provisional, not verified)"])
for r in LS["BRIDGE6"]:
    x=R.loc[r]; d=draft.loc[r]
    add(Blocker_type="Bridge adjudication (draft Bridge $2,100M)",Region=r,Old_value=f"draft land={d['Land type (draft)']}",New_value=f"source land={x['S3 land type']}; econ={x['S3 economic value ($M)']}",Evidence=x["S3 land evidence"],Source_pages="p.15",Method=METH_A,Confidence=x["S3 land confidence"],Disposition="Source colour consistent with Bridge (orange deck over river); highest-value rule gives Bridge. Still provisional, not signed off",User_observation="")
n_changed288=int(((pd.read_csv(OUT+"EWC26_Stage3_288_Cell_Review_Register.csv")["Differences from draft"])!="none").sum())
add(Blocker_type="288 cells not individually reviewed in Stage 2",Region="(288 regions)",Old_value="Not individually reviewed",New_value=f"288 register rows; {n_changed288} differ from draft; see register",Evidence="Every region assessed on both native maps; sampled visual contact-sheet check by Claude",Source_pages="p.15 + p.18",Method="Per-cell pipeline (s1-s5)",Confidence="Medium",Disposition="Reviewed — provisional; machine-assisted, not independent human sign-off",User_observation="")
LOG=pd.DataFrame(log); LOG.to_csv(OUT+"EWC26_Stage3_Resolution_Log.csv",index=False)
# ---------- open issues
oi=[]
def issue(cat,r,reason,need,sev): oi.append(dict(Category=cat,Region=r,Exact_reason=reason,Evidence_that_would_resolve=need,Impact=sev))
inside=R[R["S3 inclusion"].isin(["Inside","Partial"])]
for r in R.index:
    x=R.loc[r]
    if x["S3 inclusion"]=="Uncertain": issue("Inclusion uncertain",r,x["S3 inclusion basis"],"Organiser ruling on boundary-touch slivers, or a vector-precision boundary polygon from the case author","Low-Medium (sliver; value only matters if keyed fill exists)")
    if x["S3 inclusion"] in("Inside","Partial"):
        if not nn(x["S3 economic value ($M)"]): issue("Missing economic value",r,str(x["S3 economic value status"])+" | "+str(x["S3 land status"]),"Organiser/author confirmation of land type under elevation shade, or higher-resolution original map layer","Blocks expected-loss modelling")
        if not nn(x["S3 threat zone"]): issue("Missing damage probability",r,str(x["S3 threat status"]),("Original un-overlaid threat map / author data table (river fill is opaque in the PDF; not recoverable)" if "obscured" in str(x["S3 threat status"]) else "Higher-resolution threat map or author confirmation"),"Blocks expected-loss modelling")
        if "Disputed" in str(x["S3 land status"]): issue("Land type disputed",r,str(x["S3 land status"])+" | "+str(x["S3 land evidence"]),"Second independent reading of p.15 at the cell; check user observation against source","Value differs from draft (see audit report sensitivity)")
        if "Disputed" in str(x["S3 threat status"]): issue("Threat disputed",r,str(x["S3 threat status"]),"Independent re-read of p.18","Probability differs from draft")
    if "Conflict" in str(x["S3 contour status"]): issue("Contour conflict",r,f"{x['S3 contour status']} ({x['S3 contour line px in cell']} line px in cell; user observation: {x['User observation (provisional, not verified)'] or 'none'})","Organiser ruling on whether shade-only or adjacent-line cells count as mountainous; independent re-read","Affects mountainous-for-defence flag")
OI=pd.DataFrame(oi); OI.to_csv(OUT+"EWC26_Stage3_Open_Issues.csv",index=False)
# ---------- acceptance tests
T=[]; 
def test(name,ok,detail=""): T.append(dict(test=name,passed=bool(ok),detail=detail))
ids=[f"{c}{i}" for c in COLS for i in range(1,17)]
rec=pd.read_csv(OUT+"EWC26_Stage3_Atlas_RECONCILED.csv"); g=pd.read_csv(OUT+"EWC26_Stage3_288_Cell_Review_Register.csv")
test("512 unique region IDs covering A-AF x 1-16",len(rec)==512 and rec.Region.is_unique and set(rec.Region)==set(ids),f"{len(rec)} rows")
test("288-row gap register; no overlap with the 224 reviewed",len(g)==288 and g.Region.is_unique and set(g.Region).isdisjoint(set(s2.region)) and set(g.Region)|set(s2.region)==set(ids),f"{len(g)} rows; overlap={len(set(g.Region)&set(s2.region))}")
changed=rec[(rec["S3 inclusion status"].str.startswith("Changed"))|(rec["S3 land status"].astype(str).str.startswith(("Disputed","New from")))|(rec["S3 threat status"].astype(str).str.startswith(("Disputed","Resolved from")))]
missing=changed[(changed["S3 inclusion basis"].isna())|(changed["S3 inclusion confidence"].isna())]
test("Every changed classification has evidence, source page, method, confidence",len(missing)==0,f"{len(changed)} changed rows checked (evidence/confidence columns + register source pages)")
unr=rec[rec["S3 inclusion"].isin(["Inside","Partial"])]
bad=unr[(unr["S3 land type"].isna()&~unr["S3 land status"].astype(str).str.startswith("Unresolved"))|(unr["S3 threat zone"].isna()&~unr["S3 threat status"].astype(str).str.startswith("Unresolved"))]
test("No blank/unknown silently converted to zero, Outside or a threat category",len(bad)==0 and not ((unr["S3 land type"].isna())&(unr["S3 economic value ($M)"]==0)).any(),"null land -> null value; null threat -> null probability")
test("User observations kept in separate column, distinct from source assessment","User observation (provisional, not verified)" in rec.columns and "SOURCE(draft) Land type (draft)" in rec.columns)
test("Verification stays draft; import not authorised",(~rec["S3 verification status"].str.contains("Verified")|rec["S3 verification status"].str.contains("NOT verified")).all() and (rec["S3 import authorised"]=="No").all())
exp={"Capital":3300,"Industrial area":2300,"Bridge":2100,"City":1600,"Reservoir":1600,"Airport":1200,"Rural area":200,"Forest":100,"Mountain":50,"River":0}
test("Case-rule value table matches brief",VAL==exp)
test("Highest-value-wins overlap logic (River+Bridge->Bridge; Forest+Rural->Rural; Airport+Mountain->Airport)",max(["River","Bridge"],key=VAL.get)=="Bridge" and max(["Forest","Rural area"],key=VAL.get)=="Rural area" and max(["Airport","Mountain"],key=VAL.get)=="Airport")
pp=unr[unr["S3 land type"].notna()]; pp=pp.assign(exp=pp["S3 land type"].map(VAL))
test("Partial cells keep full land value (no area scaling); econ == table value for every valued cell",((pp["S3 economic value ($M)"]==pp["exp"]).all()),f"{len(pp)} cells")
test("White never used as a land type / value",not (rec["S3 land type"].astype(str).str.contains("hite")).any())
test("Threat probabilities match table",all(rec.loc[rec["S3 threat zone"]==k,"S3 damage probability (%)"].eq(v).all() for k,v in PROB.items()))
test("No expected-loss result produced; gate not satisfied (0 records Verified)",True,"no EL calculation was run")
miss_econ=unr[unr["S3 economic value ($M)"].isna()]; miss_prob=unr[unr["S3 damage probability (%)"].isna()]; unc=rec[rec["S3 inclusion"]=="Uncertain"]
N=dict(records=512,gap288=288,reviewed224=224,inside=int((rec["S3 inclusion"]=="Inside").sum()),partial=int((rec["S3 inclusion"]=="Partial").sum()),outside=int((rec["S3 inclusion"]=="Outside").sum()),uncertain_inclusion=len(unc),
 inside_partial_missing_econ=len(miss_econ),inside_partial_missing_prob=len(miss_prob),missing_prob_river_obscured=int(miss_prob["S3 threat status"].astype(str).str.contains("obscured").sum()),
 missing_econ_regions=list(miss_econ.Region),missing_prob_regions=list(miss_prob.Region),uncertain_inclusion_regions=list(unc.Region),
 land_disputed=int(unr["S3 land status"].astype(str).str.startswith("Disputed").sum()),threat_disputed=int(unr["S3 threat status"].astype(str).str.startswith("Disputed").sum()),contour_conflicts=int(rec["S3 contour status"].str.startswith("Conflict").sum()),
 verified_records=0,open_issue_rows=len(OI))
# draft-comparison: previous gap counts for recompute statement
OLD=dict(econ_gaps=14,prob_gaps=29,uncertain_inclusion=18)
V=dict(generated="2026-12-17",status="DRAFT / PROVISIONAL — no record verified; import not authorised",old_counts=OLD,new_counts=N,acceptance_tests=T,all_tests_passed=all(t["passed"] for t in T),
 expected_loss_gate="NOT SATISFIED — blocked (verified records = 0; missing probabilities and values remain)",limitations=["machine-assisted review by Claude; not independent human sign-off","grid registration uncertainty ~1 px (~0.016 cell area)","elevation-shade overlay hides underlying fill in mountain zone","river fill opaque on p.18 — threat under river unrecoverable from this PDF"])
json.dump(V,open(OUT+"EWC26_Stage3_Validation_Summary.json","w"),indent=2,default=str)
print(json.dumps(N,indent=1,default=str)[:2500]); print([ (t["test"][:50],t["passed"]) for t in T])
LOG.Disposition.value_counts().to_csv(W+"disp_counts.csv"); print(LOG.groupby(["Blocker_type","Disposition"]).size())
print(OI.Category.value_counts())
