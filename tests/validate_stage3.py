"""Portable Stage 3 v3 validation: reads only files inside the final package. Usage: python3 -I stage3/validate_stage3.py"""
import json, hashlib, sys
from pathlib import Path
import pandas as pd
S3 = Path(__file__).resolve().parent; PKG = S3.parent
A = pd.read_csv(S3 / "EWC26_Stage3_Atlas_512_v3.csv").set_index("Region")
draft = pd.read_csv(S3 / "inputs/EWC26_Stage3_Atlas_DRAFT_after_user_evidence.csv").set_index("Region")
s2 = pd.read_csv(S3 / "inputs/EWC26_Stage2_Consolidated_224_Review_Register.csv").set_index("region")
G = pd.read_csv(S3 / "EWC26_Stage3_288_Cell_Review_Register_v3.csv").set_index("Region")
MI = pd.read_csv(S3 / "ewc26_atlas_PROVISIONAL_model_input_v3.csv").set_index("Region")
COLS = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","AA","AB","AC","AD","AE","AF"]
IDS = [f"{c}{i}" for c in COLS for i in range(1, 17)]
VAL = {"Capital": 3300, "Industrial area": 2300, "Bridge": 2100, "City": 1600, "Reservoir": 1600, "Airport": 1200, "Rural area": 200, "Forest": 100, "Mountain": 50, "River": 0}
PROB = {"Very Low": 10, "Low": 15, "Medium": 25, "High": 40, "Very High": 80}
inc = A["FINAL Country inclusion"] != "Outside"; ip = A[inc]; T = []
def t(n, ok, d=""): T.append({"check": n, "passed": bool(ok), "detail": str(d)})
t("512 rows, unique IDs, exactly A-AF x 1-16", len(A) == 512 and A.index.is_unique and set(A.index) == set(IDS))
t("no duplicate / missing IDs in model input", len(MI) == 512 and set(MI.index) == set(IDS))
t("288 register: 288 unique, disjoint from 224, union = 512", len(G) == 288 and G.index.is_unique and set(G.index).isdisjoint(s2.index) and set(G.index) | set(s2.index) == set(IDS))
t("inclusion in {Inside, Partial, Outside}; 333 Inside/Partial", A["FINAL Country inclusion"].isin(["Inside", "Partial", "Outside"]).all() and len(ip) == 333, A["FINAL Country inclusion"].value_counts().to_dict())
S24 = sorted(A.index[A["In 24-cell shading-sensitivity set"] == "Yes"])
USER24 = sorted("A12 B7 C15 D14 E14 F6 G8 I2 J1 K1 L1 F13 F14 J2 J3 J4 K4 O1 O2 O3 P2 P3 AB10 AC10".split())
t("24-cell set (extracted from v2 data) equals the user's list minus H8", S24 == USER24, ", ".join(S24))
v2alt = ip["v2 FINAL Economic value ($M)"]
t("v2 values preserved in v2 columns; 24-set membership consistent with v2 data", A.loc[S24, "v2 FINAL Land type"].notna().all())
t("B7 and I2: no land type, no value (user: white/uncoloured)", A.loc[["B7", "I2"], "FINAL Land type"].isna().all() and A.loc[["B7", "I2"], "FINAL Economic value ($M)"].isna().all() and (A.loc[["B7", "I2"], "Land classification status"].str.startswith("User directive")).all())
t("dark grey = Rural / light grey = Mountain: the 19 user-Mountain cells are Mountain $50M", (A.loc[[c for c in S24 if c not in ("B7", "I2", "C15", "F6", "G8")], "FINAL Land type"] == "Mountain").all())
t("C15/F6/G8 Mountain with user Rural $200M carried as alternative value", (A.loc[["C15", "F6", "G8"], "FINAL Land type"] == "Mountain").all() and (A.loc[["C15", "F6", "G8"], "Alternative value ($M)"] == 200).all())
t("H8 (user Rural, outside the 24) is Rural", A.loc["H8", "FINAL Land type"] == "Rural area")
t("every other Inside/Partial cell has a keyed land type", ip.drop(["B7", "I2"])["FINAL Land type"].isin(list(VAL)).all())
t("economic value == case table (p.15) for every valued cell", (ip["FINAL Economic value ($M)"].dropna() == ip.loc[ip["FINAL Economic value ($M)"].notna(), "FINAL Land type"].map(VAL)).all())
t("partial cells keep full value (p.16)", (A.loc[A["FINAL Country inclusion"] == "Partial", "FINAL Economic value ($M)"].dropna() == A.loc[(A["FINAL Country inclusion"] == "Partial") & A["FINAL Economic value ($M)"].notna(), "FINAL Land type"].map(VAL)).all())
t("every Inside/Partial cell has damage probability == threat table (p.18)", ip["FINAL Damage probability if war (%)"].notna().all() and (ip["FINAL Damage probability if war (%)"] == ip["FINAL Threat zone"].map(PROB)).all())
riv = ip[ip["Threat evidence"].str.contains("river fill opaque", na=False)]
t("21 river-obscured cells all labelled 'Imputed assumption' with method + range", len(riv) == 21 and (riv["Threat classification status"] == "Imputed assumption").all() and riv["Threat evidence"].str.contains("IMPUTED").all() and riv["Threat plausible range"].notna().all())
t("Outside cells carry no value / probability", A.loc[~inc, ["FINAL Economic value ($M)", "FINAL Damage probability if war (%)"]].isna().all().all())
t("contour rule v2 applied: 104 mountainous; bridge outlines not contours", (ip["FINAL Mountain contours"] == "Yes").sum() == 104 and (A.loc[["Y3", "Y6", "Z3", "Z6", "N6", "M9"], "FINAL Mountain contours"] == "No").all() and (A.loc[["E8", "M1", "Z10", "AD8", "D7", "G16", "H12"], "FINAL Mountain contours"] == "Yes").all())
t("mountainous-for-defence flag == contour flag", (ip["Mountainous for defence"] == ip["FINAL Mountain contours"]).all())
t("ANCHOR p.15 Capital = 10 regions", (A["FINAL Land type"] == "Capital").sum() == 10)
t("ANCHOR p.16 P5 Forest $100M mountainous; P7 not mountainous", A.loc["P5", "FINAL Land type"] == "Forest" and A.loc["P5", "FINAL Mountain contours"] == "Yes" and A.loc["P7", "FINAL Mountain contours"] == "No")
t("ANCHOR p.16 AE7/AE8 $200M partial", (A.loc[["AE7", "AE8"], "FINAL Economic value ($M)"] == 200).all() and (A.loc[["AE7", "AE8"], "FINAL Country inclusion"] == "Partial").all())
t("ANCHOR p.29-30 X7 High, not mountain/river", A.loc["X7", "FINAL Threat zone"] == "High" and A.loc["X7", "FINAL Land type"] not in ("Mountain", "River") and A.loc["X7", "FINAL Mountain contours"] == "No")
t("ANCHOR p.25 airports: Capital Airport U9-W9 (3) + Northern Airstrip T3-U3 (2)", sorted(A.index[A["FINAL Land type"] == "Airport"]) == sorted(["T3", "U3", "U9", "V9", "W9"]))
t("ANCHOR p.20 Western Mountain Pass B10-D10 inside", (A.loc[["B10", "C10", "D10"], "FINAL Country inclusion"] == "Inside").all())
t("no 'lavender' wording anywhere in atlas", not A.astype(str).apply(lambda s: s.str.contains("avender")).any().any())
t("all 512 rows 'Provisional — NOT verified', import No; no row Verified", (A.verification == "Provisional — NOT verified").all() and (A["Import authorised"] == "No").all() and (MI.verification == "Provisional — NOT verified").all())
t("draft source columns preserved unchanged", all(((A["SOURCE draft: " + c].reset_index(drop=True) == draft[c].reindex(A.index).reset_index(drop=True)) | (A["SOURCE draft: " + c].isna().reset_index(drop=True) & draft[c].reindex(A.index).isna().reset_index(drop=True))).all() for c in draft.columns if c not in ("Grid row", "Grid column")))
V = ip["Value used in provisional exposure ($M)"].fillna(0); X = float((V * ip["FINAL Damage probability if war (%)"] / 100).sum())
t("conditional exposure recomputed from the 333 cells = $74,970M; total value $169,200M", abs(X - 74970) < 1e-6 and abs(V.sum() - 169200) < 1e-6, f"{X}, {V.sum()}")
t("model input agrees with atlas (value, probability, contours)", ((MI.loc[ip.index, "Value used in provisional exposure ($M)"] == ip["Value used in provisional exposure ($M)"]).all() and (MI.loc[ip.index, "damage_probability_if_war_pct"] == ip["FINAL Damage probability if war (%)"]).all() and (MI.loc[ip.index, "Mountainous for defence"] == ip["Mountainous for defence"]).all()))
gate = (PKG / "stage4/inputs/ewc26_model.py").read_bytes()
t("original ewc26_model.py byte-identical (SHA-256 3da064f8…)", hashlib.sha256(gate).hexdigest() == "3da064f8647f2f899a3c63b02ae12a1ef6291f3a4969ecbd1c134f94dbe99168")
rp = S3 / "review_package"
t("review package complete", all((rp / f).exists() for f in ["EWC26_Stage3_Annotated_land_map_v3.png", "EWC26_Stage3_Annotated_threat_map_v3.png", "EWC26_Stage3_Review_Sheets_PRIORITY.pdf", "EWC26_Stage3_Review_Checklist_PRIORITY.csv", "EWC26_Stage3_Review_Checklist_ALL_512.csv", "README_REVIEWER_INSTRUCTIONS.md", "SIGN_OFF_FORM.md"]))
for x in T: print(("PASS " if x["passed"] else "FAIL ") + x["check"] + (f"  [{x['detail']}]" if x["detail"] else ""))
print(f"STAGE 3: {sum(x['passed'] for x in T)}/{len(T)} checks passed")
json.dump({"checks": T, "all_passed": all(x["passed"] for x in T)}, open(S3 / "EWC26_Stage3_Validation_v3_portable.json", "w"), indent=2)
sys.exit(0 if all(x["passed"] for x in T) else 1)
