import os, sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from paths import *
import json, pandas as pd
O=PASS1
V=json.load(open(O+"EWC26_Stage3_Validation_Summary.json")); N=V["new_counts"]
R=pd.read_csv(O+"EWC26_Stage3_Atlas_RECONCILED.csv").set_index("Region"); OI=pd.read_csv(O+"EWC26_Stage3_Open_Issues.csv"); LOG=pd.read_csv(O+"EWC26_Stage3_Resolution_Log.csv"); G=pd.read_csv(O+"EWC26_Stage3_288_Cell_Review_Register.csv")
disp=R[R["S3 land status"].astype(str).str.startswith("Disputed")]
rows="\n".join(f"| {r} | {x['SOURCE(draft) Land type (draft)']} (${x['SOURCE(draft) Economic value ($M, draft)']:.0f}M) | {x['S3 land type']} (${x['S3 economic value ($M)']:.0f}M) |" for r,x in disp.iterrows())
conf=R[R["S3 contour status"].astype(str).str.startswith("Conflict")]
md=f"""# EWC26 Stage 3 — Audit Report (DRAFT / PROVISIONAL)
Generated 2026-12-17. Machine-assisted review by Claude. **Not an independent human sign-off. No record is Verified; import is not authorised; no expected-loss result was produced.**

## 1. Headline
| Item | Before (Stage 3 draft) | After this pass |
|---|---|---|
| Inside/Partial cells missing economic value | 14 | **{N['inside_partial_missing_econ']}** ({', '.join(N['missing_econ_regions'])}) |
| Inside/Partial cells missing damage probability | 29 | **{N['inside_partial_missing_prob']}** ({N['missing_prob_river_obscured']} river-obscured + {N['inside_partial_missing_prob']-N['missing_prob_river_obscured']} other) |
| Uncertain country inclusion | 18 | **{N['uncertain_inclusion']}** ({', '.join(N['uncertain_inclusion_regions'])}) |
| Cells not individually reviewed | 288 | 0 (register of 288 written; machine-assisted) |
| Verified records | 0 | 0 |

Counts after review: Inside {N['inside']}, Partial {N['partial']}, Outside {N['outside']}, Uncertain {N['uncertain_inclusion']} (total 512).
The missing-value counts changed shape rather than only shrinking: the 18 inclusion cells are now mostly Partial, so those with no keyed colour inside the boundary (J1, L1, AC2, I2, Z11, Q13) now appear as missing economic values, and S2 (a new boundary sliver) as missing value and probability.

## 2. Source finding that drives everything
The PDF (Skia/Google Docs, 41 pp) embeds each map on p.15 and p.18 as a native **2048x1005 RGB raster with a shape mask** (about 64 px per cell, versus about 56 px in the 300-dpi renders). All analysis used these rasters (extracted with pdfimages, originals untouched). The two rasters are co-registered to <0.25 px (phase correlation of the country silhouettes). The grid was fitted from axis-label centroids plus gridline scoring (about 1 px, about 0.016 cell area).
- **River overlay:** on p.18 the river fill is a single opaque colour (74,134,208), zero variance in all 20 river cells; the SVG conversion shows no separate vector threat layer. The hidden threat colour is **not recoverable from this PDF** by channel separation or contrast. These 20 stay `Unresolved—source obscured`. No neighbour inference was used.
- **"White" cells:** in your 18 inclusion cells and in C7/U10/L14/J16, white is the page background outside the national boundary (the raster is transparent there). The in-boundary sliver of most of these cells does carry keyed colours.
- **Palette:** the raster renders Capital as (201,162,39), not the legend-page value (195,164,66); the raster palette was used (disclosed in code).

## 3. Workstream A — C7 and V10
- **V10: Outside** (confidence High on both pages). No silhouette or stroke pixels in the cell; the nearest stroke clears the cell edge by about 2.5 px. Economic value is not applicable and **not an economic-model blocker**. The previous Partial classification is changed.
- **C7: Partial** (centreline-inside fraction 0.19-0.20). The only in-boundary area is a strip of lavender at the Mountain swatch colour (median about 161,171,191; D7 and the 3,709 m peak area match the swatch to within a few RGB units), with contour fragments. I assign **Mountain, $50M, confidence Low-Medium, DISPUTED against your 'no keyed fill' observation**. If the organiser treats elevation shade as not-a-land-type, the correct value is null (`No keyed land type identifiable from source`), not zero. This is the first item to adjudicate.

## 4. Workstream B — threat probabilities (23 cells)
- 20 river cells: unresolved, source obscured (High confidence in the conclusion).
- P2 Low, V2 Low, F6 Very Low, B7 Very Low, C7 Very Low: **confirmed from visible p.18 pixels** (whole-cell palette counts, hundreds of px each), now source-supported rather than user-only. J16 Very High: 78 px of exact Very High fill inside the boundary (not stroke colour 88,16,16): confirmed, Medium confidence, small area.
- U10: unresolved (label/border interference; only 12 High-coloured px, under 0.4% of the cell, consistent with anti-alias bleed). L14: unresolved, source obscured (only visible fill is river). V10: not applicable (Outside).

## 5. Workstream C — 18 inclusion cells
Measured independently on p.15 and p.18 (they agree to within 0.01). Method: centreline-inside fraction; sliver threshold 0.033 (about 2x registration error). Results: Partial — J1, L1, I2, X2, Q3, AF4, G5, D7, A8, X10, D16 (fraction >=0.056) and AC2, Z11, Q13 (Low confidence, fractions 0.035-0.043); Outside — W10 (High); **Uncertain retained** — AC12, A14, M14 (fractions 0.021-0.025, within registration error, no fill pixels). No ambiguous cell was converted to Outside. Keyed fills found in several (Rural: X2, Q3, AF4, G5, X10; Forest: A8, D16; Mountain: D7), all provisional.

## 6. Workstream D — 288 cells
Derived by cross-checking the 224-row Stage 2 register against the 512 atlas rows (disjoint; union = 512). Every region was classified from both native maps. Result: {int((G['Differences from draft']=='none').sum())} of 288 agree with the draft on all fields; {int((G['Differences from draft']!='none').sum())} differ (W2 inclusion sliver; contour conflicts AA4, AD8, V8, W8, X8). Visual check was a sampled contact sheet, not a by-eye review of all 288.

## 7. Disputes needing adjudication (value changes vs draft)
| Cell | Draft land (value) | Source assessment (value) |
|---|---|---|
{rows}

K1 and B7: the draft/user Airport (and Forest) is **not source-supported** (no pixels near the Airport colour 180,188,200; strip is shade-blended). Land and value are retained null. D9/E9/G8 Airport (user estimate 5%) is also not source-supported.
Contours: {len(conf)} draft 'Yes' cells have no contour line pixels inside the cell (lines run in neighbouring cells); source assessment is No/Uncertain and conflicts are in Open Issues. User contour observations that said Yes for H12, H14, I14, L5, M10 are not reproduced by the source in-cell.

## 8. Acceptance tests
All {len(V['acceptance_tests'])} passed: {V['all_tests_passed']} (see Validation_Summary.json). These are internal consistency tests, not verification of the map reading.

## 9. Limitations
Machine-assisted; a second independent reading of the disputed and Low-confidence cells is still needed. Registration error about 1 px; slivers under about 4% of a cell are not reliably classifiable. Elevation shade hides the underlying fill in the mountain zones. Contour test is a pixel-line test (>=60 px in cell = Yes) calibrated to the draft, not a semantic judgement.

## 10. Recommendation on expected-loss modelling
**Not fit.** Blocked by: {N['inside_partial_missing_prob']} Inside/Partial cells with no damage probability ({N['missing_prob_river_obscured']} unrecoverable from the PDF), {N['inside_partial_missing_econ']} without an economic value, {N['uncertain_inclusion']} uncertain inclusions, and 0 Verified records (the model's own gate refuses to run). Fastest route: obtain the author's un-overlaid threat data/map for the river cells (or an organiser ruling), then an independent second read of the {len(disp)} disputed and Low-confidence cells. A sensitivity run is possible only if you explicitly authorise a clearly labelled non-definitive scenario treatment of the unresolved cells.
"""
open(O+"EWC26_Stage3_Audit_Report.md","w").write(md); print(len(md))
