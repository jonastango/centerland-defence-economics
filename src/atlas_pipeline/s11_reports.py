import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from paths import *
import json, pandas as pd
O=V2; PK=PKIN
V=json.load(open(O+"EWC26_Stage3_Validation_Results_FINAL.json")); N=V["counts"]; E=V["provisional_exposure"]
at=pd.read_csv(O+"EWC26_Stage3_FINAL_Atlas_512.csv").set_index("Region"); ip=at[at["FINAL Country inclusion"]!="Outside"]
OI=pd.read_csv(O+"EWC26_Stage3_Open_Issues_FINAL.csv")
L=lambda st,f: ", ".join(ip.index[ip[f+" classification status"]==st])
alt=ip[ip["Sensitivity: economic value under rule II ($M)"]!=ip["FINAL Economic value ($M)"]]
dv=(alt["Sensitivity: economic value under rule II ($M)"]-alt["FINAL Economic value ($M)"]).sum()
riv=ip[(ip["Threat classification status"]=="Imputed assumption")&(ip["FINAL Land type"]=="River")]
rt="\n".join(f"| {r} | {x['FINAL Threat zone']} ({x['FINAL Damage probability if war (%)']:.0f}%) | {x['Threat plausible range']} | {'consensus' if 'consensus' in x['Threat evidence'] else 'conservative max'} |" for r,x in riv.iterrows())
checks="\n".join(f"| {c['check']} | {'PASS' if c['passed'] else 'FAIL'} |" for c in V["checks"])
md=f"""# EWC26 Stage 3 — Completion Report (FINAL, PROVISIONAL)
**Date:** 2026-12-17 · **Reviewer:** Claude. Machine-assisted pixel analysis of the native map rasters in the case PDF, plus individual visual inspection of tiles. **This is not independent human verification.** All 512 records are marked `Provisional — NOT verified`; import is not authorised.

## Verdict
**Stage 3 is closed as provisional.**
- **Provisional economic modelling:** the atlas is suitable, provided the labelled imputations and the two sensitivities below are carried through.
- **Definitive, source-confirmed modelling:** the atlas is not suitable. That needs an independent human sign-off and two external answers: an organiser ruling on the elevation-shade rule, and the author's threat data for the river cells.

| | Before Stage 3 | Final |
|---|---|---|
| Inside / Partial / Outside / Uncertain | 246 / 71 / 177 / 18 | **{N['inside']} / {N['partial']} / {N['outside']} / 0** |
| Inside/Partial missing economic value | 14 | **0** |
| Inside/Partial missing damage probability | 29 | **0** |
| Cells not individually reviewed | 288 | **0** |
| Records changed vs Stage 3 draft | — | {N['cells_changed_vs_draft']} (draft values preserved in `SOURCE draft:` columns) |
| Verified records | 0 | 0 |

## 1. Classification status (Inside/Partial cells, n={len(ip)})
| Field | Source-confirmed | Evidence-based interpretation | Imputed assumption |
|---|---|---|---|
| Inclusion | {N['status_inclusion'].get('Source-confirmed',0)} | {N['status_inclusion'].get('Evidence-based interpretation',0)} | 0 |
| Land / economic value | {N['status_land'].get('Source-confirmed',0)} | {N['status_land'].get('Evidence-based interpretation',0)} | {N['status_land'].get('Imputed assumption',0)} |
| Threat / damage probability | {N['status_threat'].get('Source-confirmed',0)} | {N['status_threat'].get('Evidence-based interpretation',0)} | {N['status_threat'].get('Imputed assumption',0)} |
| Contours | {N['status_contour'].get('Source-confirmed',0)} | {N['status_contour'].get('Evidence-based interpretation',0)} | 0 |

**Source-confirmed:** the pixel evidence is unambiguous and the visual inspection agrees.

**Evidence-based interpretations:**
- **Inclusion:** {L('Evidence-based interpretation','Inclusion')}.
- **Land:** {L('Evidence-based interpretation','Land')}.
- **Threat:** {L('Evidence-based interpretation','Threat')}.

**Imputed assumptions:**
- **Threat:** {L('Imputed assumption','Threat')}.
- **Land:** {L('Imputed assumption','Land')}.

## 2. Rules applied, identically to all 512 cells
1. **Source:** the native 2048×1005 map rasters embedded on PDF p.15 and p.18 (about 64 px per cell). The two pages are co-registered to under 0.25 px, and grid registration is about 1 px.
2. **Inclusion:**
   - Inside if the boundary-centreline-inside fraction is ≥ 0.95.
   - Partial if it is below 0.95 and at least 20 px of visible territory fill lies inside the border stroke on both maps.
   - Otherwise Outside. A cell crossed only by the stroke, with no visible fill, counts as Outside.
   - Ambiguous cells are not forced. The 6 stroke-only cells ({', '.join(at.index[(at['FINAL Country inclusion']=='Outside')&(at['Inclusion classification status']!='Source-confirmed')])}) are labelled as interpretations.
3. **Land:**
   - Solid-blob legend palette match, highest value wins, and Partial cells keep full value.
   - White is never a land type.
   - **Elevation-shade rule I (applied):** the lavender elevation fill is Mountain ($50M). If a non-grey keyed fill (e.g. Forest green) shows through it, the higher value wins. Unshaded flat grey is Rural.
   - The shade was unmixed per pixel as `pixel = base + α(Mountain − base)`. The α values fall into discrete bands, confirming a translucent overlay.
   - **Rule II (sensitivity only):** grey seen through the shade counts as Rural ($200M). It changes {len(alt)} cells by +${dv:,.0f}M of total value.
4. **Threat:**
   - Palette match on visible p.18 fill.
   - Slivers use the visible fill inside the stroke when at least 5 px share one colour.
   - **River cells:** the river colour on p.18 is opaque (74,134,208) with zero variance. The PDF has no separate threat layer, so the underlying colour does not exist in the source.
   - **Imputation:** each river cell takes the zone of its non-river in-country 4-neighbours. If they agree, that zone (consensus). If they disagree, the highest zone (conservative maximum), with the full range recorded. Never labelled source-confirmed.
5. **Contours:**
   - Yes if ≥ 15 px of genuine contour line lies inside the cell. Lines must span more than 62 px; POI rings and labels are excluded.
   - Any genuine contour makes the cell mountainous for defence, regardless of land type.

## 3. Decisions on the previously open items
**Economic gaps:**
- **C7:** Mountain, $50M. The in-boundary strip matches the Mountain swatch (median RGB 162,172,192, α≈0.97).
- **J1, K1, L1, I2, B7:** Mountain, $50M under rule I. They become $200M under rule II.
- **AC2:** City, $1,600M. 50 of the 69 visible px are City; it is part of the East City block.
- **S2, Z11, Q13:** Rural, $200M (sliver majority).
- **AC12:** Mountain, imputed from AC11.
- **A14:** Mountain.
- **V10:** Outside. Not applicable.

**Airport claims:**
- K1, B7 and G8 become Mountain; D9 and E9 become Rural.
- No pixel within 7 RGB of the Airport colour (180,188,200) appears in any of them, except stray anti-alias pixels in G8.
- Your observations are preserved in the `User observations` column.

**Threat gaps (25):**
- **Visible fill:** U10 High (17 px vs 10 Very Low); S2 Low; Q13 Low; Z11 Low (6 px; neighbour Z10 is High); A14 Very Low.
- **Imputed:** AC12 (neighbour consensus) and the 21 river cells below.

| River cell | Imputed zone | Plausible range | Method |
|---|---|---|---|
{rt}

**Materiality:** all 21 imputed river cells are River ($0M), so their imputed probabilities contribute **$0** to conditional damage, at both the low and high ends of the range. The only imputed value carrying economic weight is AC12 ($50M × 10% = $5M).

**Uncertain inclusion (8):** AC12 and A14 are Partial. AA1, W2, AE9, AB12, M14 and K16 are Outside: only the stroke enters these cells, with no visible fill.

**Contours:** the final contour flag differs from the draft in {len(at[at['Changes vs Stage 3 draft'].str.contains('contours')])} cells, mostly draft Yes → No where the lines lie only in neighbouring cells. These include your Yes for H12, H14, I14, L5 and M10.

**288-cell review:** all 288 were rendered individually, with p.15 above p.18 and the cell outlined, and each tile was inspected. The sheets are in `inspection_evidence/`. 116 in-country and 172 Outside tiles were all consistent with the final classification.

**224 reconciliation:** see `EWC26_Stage3_224_Reconciliation.csv`. Every disagreement with the post-Stage-2 draft is listed with the final evidence.

## 4. Provisional exposure (NOT expected loss; no war probability, no strategy)
- Total value of Inside/Partial cells: **${E['total_value_inside_partial_$M']:,.0f}M**.
- Conditional damage given war, Σ(V·q): **${E['conditional_damage_given_war_$M_base']:,.0f}M** base.
- River-imputation range: ${E['imputed_river_threat_low_end_$M']:,.0f}M to ${E['imputed_river_threat_high_end_$M']:,.0f}M.
- Under rule II: ${E['rule_II_land_interpretation_$M']:,.0f}M.

| Threat status | Contribution ($M) |
|---|---|
| Source-confirmed | {E['contribution_by_threat_status_$M'].get('Source-confirmed',0):,.0f} |
| Evidence-based interpretation | {E['contribution_by_threat_status_$M'].get('Evidence-based interpretation',0):,.0f} |
| Imputed assumption | {E['contribution_by_threat_status_$M'].get('Imputed assumption',0):,.0f} |

**{E['contribution_by_threat_status_$M'].get('Source-confirmed',0)/E['conditional_damage_given_war_$M_base']*100:.1f}% of conditional damage rests on source-confirmed threat classifications**, and {E['contribution_by_land_status_$M'].get('Source-confirmed',0)/E['conditional_damage_given_war_$M_base']*100:.1f}% on source-confirmed land values.

## 5. Final validation ({sum(c['passed'] for c in V['checks'])}/{len(V['checks'])} passed)
| Check | Result |
|---|---|
{checks}

## 6. Outstanding external dependencies (do not block provisional modelling)
1. **River threats:** the case author's un-overlaid threat data for the 21 river cells. Economically immaterial: $0 exposure effect.
2. **Elevation-shade rule:** an organiser ruling on rule I vs rule II. Up to +${dv:,.0f}M of total value; +${E['rule_II_land_interpretation_$M']-E['conditional_damage_given_war_$M_base']:,.0f}M of conditional damage.
3. **Contours:** an organiser ruling on whether "region with contours" means in-cell only. This matters only if the defence model uses mountainousness.
4. **Sign-off:** an independent human reading of the Low-confidence and interpreted cells, then sign-off. The `ewc26_model.py` gate will keep refusing definitive runs until then. That is correct.

## 7. Files
- `EWC26_Stage3_FINAL_Atlas_512.csv`: the authoritative provisional atlas, with all source draft columns preserved.
- `EWC26_Stage3_288_Cell_Review_Register_FINAL.csv` and `EWC26_Stage3_224_Reconciliation.csv`.
- `EWC26_Stage3_Resolution_Log_FINAL.csv` (every former blocker and every change).
- `EWC26_Stage3_Open_Issues_FINAL.csv`.
- `EWC26_Stage3_Validation_Results_FINAL.json`.
- `stage4_handover/`.
- `scripts/` (re-run with `RUN_ORDER.sh`).
- `inspection_evidence/`.
"""
open(O+"EWC26_Stage3_Completion_Report_FINAL.md","w").write(md)
orig=open(PK+"EWC26_Stage4_ClaudeCode_Handover.md").read()
h=f"""# EWC26 Stage 4 Handover — UPDATED after Stage 3 closure (2026-12-17)

## What changed
- **Atlas:** Stage 3 is closed as provisional. The modelling atlas is `ewc26_atlas_PROVISIONAL_model_input.csv` (512 rows; columns `economic_value_m`, `damage_probability_if_war_pct`, `verification`). The full provenance version is `../EWC26_Stage3_FINAL_Atlas_512.csv`.
- **Coverage:** every Inside/Partial cell ({len(ip)}) has a value and a probability, and inclusion has no Uncertain cells.
- **Status labels:** each value carries a `Source-confirmed`, `Evidence-based interpretation` or `Imputed assumption` status.
- `verification` = `Provisional — NOT verified` for all rows. **The `expected_loss` gate in `ewc26_model.py` will still refuse, and it should.** Do not edit the atlas to say Verified.

## How Stage 4 may use it
1. **Allowed:** a separately labelled **provisional** run that reads the provisional input directly, without bypassing or editing the verified-only function. Label every output "PROVISIONAL — Stage 3 atlas not independently verified".
2. **Required sensitivities in any provisional run:**
   - **Rule II land values:** use the `Sensitivity: economic value under rule II ($M)` column, {len(alt)} cells.
   - **Imputed threat:** low and high ends from `Threat plausible range`. These are economically immaterial for river cells (value $0).
3. **Keep the five stakeholder forecast paths separate. No strategy recommendations** until the user authorises Stage 4 decision work.
4. **Provisional conditional exposure** (Σ V·q, given war): ${E['conditional_damage_given_war_$M_base']:,.0f}M, or ${E['rule_II_land_interpretation_$M']:,.0f}M under rule II. Total Inside/Partial value is ${E['total_value_inside_partial_$M']:,.0f}M.
5. **Definitive modelling** remains blocked on: independent human sign-off, an organiser ruling on rule I vs II, and author threat data for the river cells (immaterial).

---
## Original Stage 4 handover (preserved unchanged below)
{orig}
"""
open(O+"stage4_handover/EWC26_Stage4_Handover_UPDATED.md","w").write(h); print("ok",len(md),len(h))
