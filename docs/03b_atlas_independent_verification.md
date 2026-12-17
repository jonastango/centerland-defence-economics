# EWC26 Centerland — Independent verification of the 512-cell Regional Atlas

**Date:** 17 December 2026
**Reviewer:** Claude (AI). This is an independent *AI* verification. **It is not the independent human verification** that the expected-loss gate requires.
**Source:** *2026 Economics World Cup Case Study* PDF (SHA-256 `e47be5a8…4164`), pages 15 (land, contours, assets) and 18 (threat). Rules are from pp.15–20.
**Input checked:** `EWC26_Stage3_Atlas_512_v3.csv` (SHA-256 `85599863…f068`). It is preserved unchanged as `EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv`.

**Overall status: NOT fully verified.** 13 cells carry 21 unresolved items. All are listed in `EWC26_Atlas_Unresolved_Cells.csv`. Every row of the corrected atlas keeps `verification = Provisional — NOT verified`, and the original `ewc26_model.py` gate is unchanged.

---

## 1. What was checked and how

The check was built so that it does not reuse the Stage 3 pipeline's own judgements.

| Step | Method | Independence from Stage 3 pipeline |
|---|---|---|
| Source images | Re-extracted from the PDF with `pdfimages`. | Byte-identical to the pipeline's rasters, so both used the same source. |
| Grid calibration | The white grid lines were detected directly in each raster and a regular lattice was fitted to them. Page 15: 30 vertical and 15 horizontal lines, worst fit residual 0.54 px. | New method. It agrees with the pipeline's calibration to within about 1 px across the whole map. |
| Palette | Sampled from the legend swatches on the rendered pages 15 and 18. | Same legend values, sampled independently. |
| Territory (inclusion) | A pixel counts as in-country only if page 18 shows threat fill there. Labels, icons and the border stroke are excluded. The country polygon is filled from the border stroke. | New method. |
| Contours | Navy line pixels present on page 15 but absent at the same position on page 18. This removes labels, icons, bridges and the border. Summit text is removed. A line counts as entering a cell only if it reaches at least 4 px inside the cell edge. | New method (cross-map differencing plus a depth test). |
| Land under elevation shading | Each pixel is modelled as base colour + translucent shade (alpha), solved per pixel. This separates green (Forest) from grey (Rural) under the shading. | New method. |
| Threat | The dominant page 18 fill in each cell. Where rivers hide the fill, the threat-zone outlines are read instead. | Zone-outline reading is new; the pipeline used neighbour imputation. |
| **Visual review** | All 512 cells were inspected on 16 annotated tiles per map. Each tile has 32 cells with the v3 values printed in each cell. A further 34 cells were inspected at 4× zoom, and the river zones at 2.6–5×. | Direct comparison of every record with both maps. |
| Notion | The *Regional Atlas Human Review Register — Batch 1* and the case extraction page were read. Notion was not modified. | Cross-check against the earlier human triage. |

**Status vocabulary used in every table**

| Status | Meaning |
|---|---|
| **Visually confirmed** | The map shows it directly, and the independent pixel evidence agrees. |
| **Proposed interpretation** | Supported, but an interpretive step is needed (shading, river zone outlines, small slivers). |
| **Correction** | v3 value changed. Marked *visually confirmed* or *proposed interpretation*. |
| **Unresolved** | The source cannot settle it, or a human directive conflicts with the source. The v3 value is retained. |

## 2. Coverage

| Cell outcome (512) | Cells |
|---|---|
| Fully visually confirmed (every field) | 265 |
| Outside — visually confirmed | 177 |
| Confirmed with proposed interpretation(s) | 43 |
| Corrected | 14 |
| Unresolved item(s) | 13 |

| Field (333 in-country cells + 179 outside) | Visually confirmed | Proposed interpretation | Correction | Unresolved |
|---|---|---|---|---|
| Country inclusion (512) | 502 | — | 4 | 6 |
| Land type / value | 294 | 27 | 3 | 9 (+2 dependent on inclusion) |
| Mountain contours | 329 | 1 | 1 | 2 (+2 dependent) |
| Threat zone | 306 | 16 | 7 | 4 (+2 dependent) |
| Named assets | All 16 v3 icon cells confirmed | — | — | — |

**Case anchors re-confirmed visually:**
- The Capital is 10 regions (V5, W5, U6–X6, V7–X7, W8).
- P5 is Forest with contours.
- P7 is Rural with no contours.
- AE7 and AE8 are Partial Rural at $200M.
- The Western Mountain Pass cells B10–D10 are flat Forest at Very High threat. No contour line enters them (0 px); the lines run in rows 9 and 11 only.

## 3. Corrections (15 field changes in 14 cells; full detail in `EWC26_Atlas_Change_Log.csv`)

| Cells | Change | Basis | Status | Exposure effect |
|---|---|---|---|---|
| O4, B8, AD10 | Rural $200M → **Forest $100M** | The fill is green under translucent elevation shading (unmixed Forest base: 94–98% of pixels, with no unshaded dark grey). v3's palette match read tinted green as grey. Forest outranks Mountain under p.16 rule 1. | Visually confirmed | −$40M, −$10M, −$10M |
| AA2, B8, X9, Q12 | Inside → **Partial** | The border stroke crosses a corner or edge, and an outside area is visible inside the cell. | Visually confirmed | $0 (full value kept, p.16 rule 3) |
| G5 | Contours No → **Yes** | A contour line runs 10 px into the in-country wedge. | Visually confirmed | $0 (affects tank eligibility) |
| L12, L13, L14 | River threat VH → **Low** | The Very High cluster's outline runs on the K/L boundary, so the river lies outside it; there is no outline toward the Low cells in column M. | Proposed interpretation | $0 (River value is $0) |
| Y4, Z2 | River threat High → **Low** | Outside both adjoining High/Medium cluster outlines; the neighbouring Low fill continues. | Proposed interpretation | $0 |
| AA10, AA11 | River threat High/Low → **Very Low** | East of the High cluster's outline on the Z/AA boundary. | Proposed interpretation | $0 |

**Effect on totals (corrected atlas v4, provisional):**
- Total economic value: **$169,200M → $168,900M**.
- Conditional exposure given war: **$74,970M → $74,910M** (−$60M, −0.08%).
- Inclusion counts: Inside 242 / Partial 91 / Outside 179.

The Stage 4 outputs in this package still run on v3. The only changed values inside regions that the selected Stage 4 package protects are river threats, and rivers are worth $0. The corrections therefore lower baseline exposure by $60M without changing the package comparison.

## 4. Unresolved (13 cells, 21 items; full evidence in `EWC26_Atlas_Unresolved_Cells.csv`)

| Group | Cells | Why it cannot be settled confidently | v3 value kept | Alternative reading |
|---|---|---|---|---|
| Border slivers | AA1, M14 (Outside); AC12, A14, Q13, Z11 (Partial) | 0–6 fill pixels beyond the grid line. A 1-pixel calibration shift flips the answer. AC12/A14 and M14 have the same geometry but different v3 labels. The case sets no minimum sliver. | Yes | −$70M to +$130M |
| Directive vs source | B7, I2 | Your directive: white, not in the key. The raster shows the same light grey-blue shading with contours as neighbouring Mountain cells. | Directive kept | +$5M each if Mountain |
| Observation vs source | C15, F6, G8 | You observed Rural. The raster shows light-grey shading only, the same tone as cells you marked Mountain. | Mountain kept | +$15M each if Rural |
| Marginal contours | **H12**, G16 | A contour line touches the cell edge but goes no more than 2.8 px inside it (within grid-line and registration tolerance). | Yes kept | **H12 is the radar site in the Stage 4 benchmark.** If it is not mountainous, the radar moves to H13 (+$54M). |

**Interpretive caveat (not counted as unresolved because you decided it):**
- 20 Mountain cells are light-grey shading over a grey base. They are Mountain under your rule (light grey = Mountain).
- In three of them, J1, P3 and F14, part of the cell is close to unshaded dark grey. A strict reading of p.16 rule 1 (Rural + Mountain → Rural $200M) would add about $52M of exposure.
- You explicitly classed these three Mountain, so they are left as they are.

## 5. Special features and assets
- All 16 named assets in v3 sit on the correct icon cell.
- The review also identifies each asset's full footprint: the Northern Airstrip is T3–U3 (2 regions), the Capital Airport is U9–W9 (3 regions), and the Mine is E10, F10, F11 and G11.
- It also identifies the bridge names (East Bridge Y3/Z3, Capital Bridge Y6/Z6, North Bridge N6, Central Bridge M9), the summit markers (M2 2,770 m, E8 3,709 m, C13 3,447 m, AB11 2,528 m) and the Western Mountain Pass (B10–D10).
- These 55 additions are in the verification table only. The v3 asset column is labelled *preserved*, so it was not changed in the corrected CSV.

## 6. Agreement with the Notion human triage (Batch 1)
- **V10 and W10 Outside: agreed.** The apparent fill is the airport label halo.
- **Six bridge cells: agreed.**
- **V9 and U10:**
  - V9 is a Partial airport cell.
  - U10 is a Partial Rural sliver inside the High outline.
- **Mixed-colour cells:**
  - K5 is Forest, with a green base.
  - D9 and E9 are Rural plus opaque shading, so Rural $200M.
  - G8 is shaded grey, so Mountain. This is the C15/F6/G8 conflict above.
  - AC9 is Forest under shading.
- **Pass contours:** Notion noted B10 as a mountainous candidate. This review finds **no contour line in B10, C10 or D10**.

## 7. Limitations
1. **This is not human verification.** The gate stays closed. A person still has to complete `review_package/SIGN_OFF_FORM.md`. The 13 unresolved cells and the 3 land corrections are where their time matters most.
2. **Resolution.** About 62 × 60 raster pixels per cell. Lines and slivers within about 2 px of a cell edge are inherently ambiguous.
3. **Elevation shading** is a translucent overlay. Land under it is inferred by unmixing, not read from a flat legend colour. That is why 27 land fields are "proposed interpretation".
4. **River threat zones** are not printed anywhere. The 21 river cells are read from zone outlines (14 kept, 7 corrected), and River value is $0, so this has no economic effect.
5. **Labels and icons** hide some pixels. Where they do, the evidence comes from the uncovered parts of the cell or from the other map.

## 8. Files (`stage3/independent_verification/`)

| File | Content |
|---|---|
| `EWC26_Atlas_512_Verification_Table.csv` | 512 rows: v3 values, verified values, status and evidence for each field, features, overall status |
| `EWC26_Stage3_Atlas_512_v4_CORRECTED.csv` | Same 70 columns and order as v3. Corrections applied; `verification` unchanged |
| `EWC26_Stage3_Atlas_512_v3_ORIGINAL.csv` | Untouched v3 copy |
| `EWC26_Atlas_Change_Log.csv` | 15 field changes with evidence and exposure effect |
| `EWC26_Atlas_Unresolved_Cells.csv` | 21 items with evidence, the v3 value kept, and the alternative-reading effect |
| `evidence/` | Review tiles (both maps), zoom sheets, per-cell pixel evidence, calibration |
| `scripts/` | All verification scripts. `RUN_VERIFICATION.sh` rebuilds every output byte-identically (tested). `check_deliverables.py` runs 15 integrity checks: 15/15 pass (`verification_checks.json`) |

After adding this folder, the full package test suite was rerun (`run_all_tests.py --reproduce`): all suites pass, and the reproduction gives 18/18 identical outputs.
