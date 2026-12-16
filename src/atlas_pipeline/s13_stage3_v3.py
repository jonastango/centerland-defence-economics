"""Stage 3 v3 (2026-12-17 pm): applies the user's grey-shading clarification and the corrected contour rule to the v2 FINAL atlas.
- Dark grey (flat RGB ~139,139,139) = Rural $200M; light grey (elevation shading, RGB ~147-160,151-168,158-185) = Mountain $50M; white/uncoloured = no value.
- 24-cell set re-derived from the v2 atlas (rule II != FINAL among Inside/Partial).
- B7, I2: user directive 'white/uncoloured - not in key' -> no land type, no value (pixel disagreement recorded for independent review).
- C15, F6, G8: user observed Rural; pixels show light grey only (identical RGB to user-Mountain cells; 0-2 flat dark-grey px) -> Mountain retained, user alternative carried as sensitivity.
- Contours: case p.16 'any region containing mountain contour lines' -> any genuine contour pixel inside the cell beyond a 3-px margin (contour_v2.csv).
- 'Lavender' wording replaced by 'light grey'. Rule II (grey under shading = Rural) is superseded by the user's clarification.
Nothing is Verified; import not authorised."""
import os, sys, json, re; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from common import *
import pandas as pd
W=WORK; V2=V2; O=O; PK=PKIN
at=pd.read_csv(V2+"EWC26_Stage3_FINAL_Atlas_512.csv").set_index("Region")
c2=pd.read_csv(W+"contour_v2.csv").set_index("region"); u=pd.read_csv(W+"unmix.csv").set_index("region")
ip=at[at["FINAL Country inclusion"].isin(["Inside","Partial"])]
S24=list(ip.index[ip["Sensitivity: economic value under rule II ($M)"]!=ip["FINAL Economic value ($M)"]]); assert len(S24)==24
USER={"A12":"Mountain","B7":"White/uncoloured — not in the key","C15":"Rural","D14":"Mountain","E14":"Mountain","F6":"Rural","G8":"Rural","H8":"Rural",
      "I2":"White/uncoloured — not in the key","J1":"Mountain","K1":"Mountain","L1":"Mountain","F13":"Mountain","F14":"Mountain","J2":"Mountain","J3":"Mountain",
      "J4":"Mountain","K4":"Mountain","O1":"Mountain","O2":"Mountain","O3":"Mountain","P2":"Mountain","P3":"Mountain","AB10":"Mountain","AC10":"Mountain"}
A=at.copy()
# provenance of v2 values
for col in ["FINAL Land type","FINAL Economic value ($M)","FINAL Mountain contours"]: A["v2 "+col]=at[col]
A=A.drop(columns=["Sensitivity: economic value under rule II ($M)"])
A["Grey-shade user observation (2026-12-17)"]=[USER.get(r,"") for r in A.index]
A["In 24-cell shading-sensitivity set"]=["Yes" if r in S24 else "No" for r in A.index]
A["Alternative value ($M)"]=A["FINAL Economic value ($M)"]; A["Alternative value basis"]=""
A["User observation agreement"]=""
def txt(s): return re.sub(r"[Ll]avender","light grey",str(s)) if isinstance(s,str) else s
for col in A.columns:
    if not pd.api.types.is_numeric_dtype(A[col]): A[col]=A[col].map(txt)
for r,obs in USER.items():
    fl=A.loc[r,"FINAL Land type"]
    if obs.startswith("White"):
        n_in=int(u.loc[r,"n_px"]) if pd.notna(u.loc[r,"n_px"]) else 0
        A.loc[r,["FINAL Land type","FINAL Economic value ($M)","Land classification status","Land confidence"]]=[None,None,"User directive — white/uncoloured, not in key (no value)","Low"]
        A.loc[r,"Land evidence"]=(f"USER DIRECTIVE applied: cell observed as white/uncoloured, not in the key; no land type or value assigned (case: white is not a keyed type). "
                                  f"Pixel evidence disagrees: the in-boundary sliver ({n_in} classifiable px) is light-grey elevation shading (median RGB {u.loc[r,'median_rgb']}), 0 white px; "
                                  f"the white the eye sees is page background outside the border. Flagged for independent review.")
        A.loc[r,["Alternative value ($M)","Alternative value basis"]]=[50.0,"Pixel reading: light-grey shading = Mountain $50M"]
        A.loc[r,"User observation agreement"]="User directive applied (pixel evidence differs)"
    elif obs=="Rural" and fl=="Mountain":
        A.loc[r,"Land classification status"]="Evidence-based interpretation"; A.loc[r,"Land confidence"]="Low"
        A.loc[r,"Land evidence"]=(f"Light grey only: median RGB {u.loc[r,'median_rgb']}, 0-2 flat dark-grey (Rural) px in cell — identical tone to cells the user classified Mountain. "
                                  f"Applying the user's rule (dark grey = Rural, light grey = Mountain) to the pixels gives Mountain. User observed Rural; its eastern neighbour is flat Rural, consistent with a one-column reading offset. Flagged for independent review.")
        A.loc[r,["Alternative value ($M)","Alternative value basis"]]=[200.0,"User observation: Rural $200M"]
        A.loc[r,"User observation agreement"]="Conflicts — pixel rule retained, user value as sensitivity"
    elif obs=="Mountain" and fl=="Mountain":
        A.loc[r,"User observation agreement"]="Agrees (user-corroborated; not independent verification)"
        A.loc[r,"Land evidence"]=str(A.loc[r,"Land evidence"])+"; user observation (2026-12-17) Mountain agrees"
    elif obs=="Rural" and fl=="Rural area":
        A.loc[r,"User observation agreement"]="Agrees (user-corroborated; not independent verification)"
for r in S24:
    if A.loc[r,"Alternative value basis"]=="": A.loc[r,"Alternative value basis"]="Rule II (grey under shading = Rural) superseded by user clarification; no alternative carried"
# contours v2
inc=A["FINAL Country inclusion"]!="Outside"
for r in A.index:
    if not inc[r]: continue
    px=int(c2.loc[r,"contour_px_v2"]); yes=px>=1
    A.loc[r,"FINAL Mountain contours"]="Yes" if yes else "No"; A.loc[r,"Mountainous for defence"]="Yes" if yes else "No"
    A.loc[r,"Contour classification status"]="Source-confirmed" if (px==0 or px>=15) else "Evidence-based interpretation"
    A.loc[r,"Contour evidence"]=f"{px} genuine contour-line px inside cell beyond 3-px margin (v2 detector: bridge-deck outlines, bridge-end ticks, POI rings and labels excluded; short gridline-cut segments kept). Rule: case p.16 'any region containing mountain contour lines'."
A["Changes vs v2 FINAL"]=[ "; ".join([f"{k} {A.loc[r,'v2 '+k]}->{A.loc[r,k]}" for k in ["FINAL Land type","FINAL Economic value ($M)","FINAL Mountain contours"] if str(A.loc[r,'v2 '+k])!=str(A.loc[r,k]) and not (pd.isna(A.loc[r,'v2 '+k]) and pd.isna(A.loc[r,k]))]) or "none" for r in A.index]
A["Value used in provisional exposure ($M)"]=A["FINAL Economic value ($M)"].fillna(0.0).where(inc,None)
A["Value-used note"]=["Outside — excluded" if not inc[r] else ("No keyed land type (white) — case rule: no value, contributes $0" if pd.isna(A.loc[r,"FINAL Economic value ($M)"]) else "") for r in A.index]
A["Provisional model-ready"]=["Yes" if (not inc[r]) or (pd.notna(A.loc[r,"FINAL Damage probability if war (%)"])) else "No" for r in A.index]
A["Atlas version"]="v3 — 2026-12-17 (user grey-shading clarification + contour rule v2)"
A.reset_index().to_csv(O+"EWC26_Stage3_Atlas_512_v3.csv",index=False)
json.dump({"S24":S24},open(W+"s24.json","w"))
print(A.loc[A["Changes vs v2 FINAL"]!="none","Changes vs v2 FINAL"].to_string())
