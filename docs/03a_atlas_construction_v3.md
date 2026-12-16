# EWC26 Stage 3 — Regional Atlas Completion Report (v3, 17 Dec 2026)

**Status: COMPLETE AS PROVISIONAL. Not independently verified.** All 512 rows carry `verification = Provisional — NOT verified` and `Import authorised = No`. Computational validation (below) is not human verification. The original expected-loss gate in `ewc26_model.py` is unchanged and still refuses this atlas. That is correct.

**Authoritative file:** `EWC26_Stage3_Atlas_512_v3.csv`. It supersedes `EWC26_Stage3_FINAL_Atlas_512.csv` (v2), whose values are preserved in the `v2 …` columns. The original draft columns are preserved as `SOURCE draft: …`.

## 1. Headline numbers

| | v2 (morning 17 Dec) | **v3 (this version)** |
|---|---|---|
| Inside / Partial / Outside / Uncertain | 246 / 87 / 179 / 0 | **246 / 87 / 179 / 0** |
| Inside/Partial cells with a keyed land value | 333 | **331** (B7, I2 unkeyed by user directive) |
| Total value of Inside/Partial cells | $169,300M | **$169,200M** |
| Conditional damage exposure given war, Σ V×q | $74,980M | **$74,970M** |
| Mountainous-for-defence cells | 101 | **104** |
| Validation checks passed | 24/24 | **24/24** (new set, incl. case anchors) |
| Verified records | 0 | 0 |

$74,970M is a **conditional exposure given war**, not an expected loss. Expected loss requires multiplying by a war probability (Stage 4).

## 2. What changed from v2, and why

### 2.1 Grey elevation shading (your clarification applied)
- **Terminology corrected.** The v2 report called the elevation shading "lavender". It is light grey (RGB ≈ 147–160 / 151–168 / 158–185). Every "lavender" in the atlas text is now "light grey".
- **Rule:**
  - Dark grey (flat, RGB 139/139/139) = Rural $200M.
  - Light grey = Mountain $50M.
  - White/uncoloured = not in the key, no value.
- The old "rule II" sensitivity (grey under shading = Rural) is **superseded** and removed.

### 2.2 The 24-cell set (derived from the data, not reused)
- Extracted from the v2 atlas with `ip["Sensitivity: economic value under rule II ($M)"] != ip["FINAL Economic value ($M)"]` over Inside/Partial cells.
- The 24 cells: A12, B7, C15, D14, E14, F6, F13, F14, G8, I2, J1, J2, J3, J4, K1, K4, L1, O1, O2, O3, P2, P3, AB10, AC10.
- This equals your observation list exactly, apart from **H8**. H8 is not in the set: it is flat dark grey and already Rural in both versions. Your Rural for H8 is recorded as agreeing.

| Outcome | Cells | Decision |
|---|---|---|
| Your observation agrees with the pixels (Mountain) | A12, D14, E14, F13, F14, J1, J2, J3, J4, K1, K4, L1, O1, O2, O3, P2, P3, AB10, AC10 (19) | Mountain $50M; marked *user-corroborated* (not independent verification) |
| White / uncoloured (your directive) | **B7, I2** | **No land type, no value** (applied as instructed) |
| You observed Rural; pixels show light grey | **C15, F6, G8** | Mountain $50M retained; your Rural carried as an alternative value |

**Why C15, F6 and G8 stay Mountain:**
- These cells contain 0–2 flat dark-grey pixels.
- Their median colour is identical to cells you classified as Mountain: F6 and G8 are 151/156/166, the same as P2 and J1; C15 is 154/160/172, the same as J2 and J4.
- Your own rule (dark grey = Rural, light grey = Mountain) therefore gives Mountain.
- Each of the three has a flat Rural cell directly to its east (D15, G6, H8), which is consistent with a one-column reading offset.
- **Value at stake:** +$450M total value, +$45M conditional exposure. All three are top-priority items in the review package.

**B7 and I2 — recorded disagreement:**
- The pixels inside the border are a light-grey shaded sliver: 315 px in B7, 33 px in I2, with 0 white pixels. The white visible in those squares is page background outside the national border.
- Your directive is applied. The pixel reading (Mountain, +$100M value, +$10M exposure) is carried as an alternative value and flagged for the independent reviewer.

### 2.3 Mountain contours (rule taken from the case, not an open question)
- **The rule is in the case.** Case p.16 says that "for defence purposes, any region containing mountain contour lines is considered mountainous terrain, regardless of its colour or economic value". The examples are P5 (Forest + contours = mountainous) and P7 (not mountainous). No organiser ruling is needed.
- **v3 rule:** a region is mountainous if any genuine contour-line pixel lies inside it, beyond a 3-px registration margin.
- **Detector v2 excludes:** POI icon rings, labels, bridge-deck outlines and bridge-end tick marks.
- **Detector v2 now keeps:** short contour segments that the white gridlines cut below 62 px.
- **Visual check:** every change was inspected by eye.
  - **Added (7):** E8, M1, Z10 and AD8 are clear lines; D7, G16 and H12 are 3–4 px clips of a line across a corner (Evidence-based, Low confidence).
  - **Removed (4):** Y3, Y6, Z3 and Z6 — the "lines" were the bridge-deck outline, not contours.
- **Anchors:** P5 = Yes (175 px), P7 = No (0 px).
- **Effect on value:** none. Contours only affect defence rules (tank eligibility, radar siting, runway surcharge).

## 3. Status of every classification (333 Inside/Partial cells)

| Field | Source-confirmed | Evidence-based interpretation | User directive | Imputed assumption |
|---|---|---|---|---|
| Inclusion | 322 | 11 | — | 0 |
| Land / value | 294 | 36 | 2 (B7, I2) | 1 (AC12) |
| Threat / probability | 306 | 5 | — | 22 |
| Contours | 330 | 3 | — | 0 |

- **Source-confirmed:** unambiguous pixel evidence on the native 2048×1005 rasters embedded in the case PDF, plus individual visual inspection of every tile.
- **User observations:** kept in their own columns, `Grey-shade user observation (2026-12-17)` and `User observation agreement`. They are never treated as verification.

## 4. River threat probabilities
- **Not recoverable from the case materials.** The case PDF holds one RGB map raster per page. On p.18 the river is a single opaque colour (74,134,208) with zero variance across all 21 cells. The vector (SVG) conversion shows no separate threat layer, and pp.18–19 contain no threat table.
- **The imputation is retained.** Of the 21 river cells, 12 use the consensus of their non-river 4-neighbours and 9 use the conservative maximum of their neighbours (range recorded). AC12 (Mountain sliver, no visible threat fill) uses the neighbour consensus. Every imputed cell is labelled `Imputed assumption`, with method, neighbours and plausible range in `Threat evidence` and `Threat plausible range`.
- **Economic implication: $0.** All 21 are River cells worth $0, so their probabilities do not change exposure or expected loss at any point in the range (Stage 4 sensitivity 14 confirms this). AC12 contributes $5M ($50M × 10%).
- **Where it could matter:** if a river region were converted to a runway ($1,200M), which Stage 4 does not do.

## 5. Validation (all run; results in `EWC26_Stage3_Validation_v3.json` and `EWC26_Stage3_Validation_v3_portable.json`)

**Two validators, both run:**
- **Pipeline validator** (`scripts/stage3/s14_stage3_outputs.py`): 24/24.
- **Portable validator** (`stage3/validate_stage3.py`): 31/31. It reads only package files and adds checks for:
  - the 24-set against your list, and H8;
  - B7 and I2 unclassified;
  - dark grey = Rural and light grey = Mountain;
  - the contour changes;
  - all 21 river cells labelled imputed;
  - the model input agreeing with the atlas;
  - $74,970M recomputed from the 333 cells;
  - the review package being complete.

**Reproducibility:** `sh scripts/stage3/RUN_ALL_STAGE3.sh` rebuilds the whole pipeline (native rasters → v2 → v3 → review package) from `stage3/inputs/` and `stage3/pipeline_work/raw/`. A clean-room rebuild produced byte-identical atlas, registers, logs, open issues, model input, checklists and annotated map (see `../TEST_RESULTS.txt`).

**Checks in the pipeline validator:**

All 24 checks pass:
- **Structure:** 512 unique IDs, exactly A–AF × 1–16; grid row/column consistency; the 288 register is disjoint from the 224 and together they make 512.
- **Classification:** no Uncertain inclusion; the 24-set re-derived from data matches your list; B7 and I2 are unclassified; every other Inside/Partial cell is keyed.
- **Values and probabilities:** values match the case table; Partial cells keep full value; probabilities match the threat table; imputed values are labelled; Outside cells carry nothing.
- **Case anchors:** Capital = 10 regions (p.15); P5 Forest $100M mountainous; P7 not mountainous; AE7/AE8 $200M Partial (p.16); X7 High and neither mountain nor river (pp.29–30); airports = Capital Airport U9–W9 + Northern Airstrip T3–U3 (p.25); pass B10–D10 inside Centerland (p.20).
- **Integrity:** bridge cells not flagged as contours; no "lavender" wording; nothing Verified; draft columns byte-for-byte preserved; `ewc26_model.py` SHA-256 unchanged.

## 6. Independent verification — what is still required
Use the review package in `review_package/`; `README_REVIEWER_INSTRUCTIONS.md` explains it. It contains:
- annotated land and threat maps covering all 512 cells;
- a 17-page PDF of 101 priority cells (27 P1, 50 P2, 11 P3, 13 case-anchor calibration cells);
- a priority checklist and an all-512 checklist with blank reviewer columns;
- `SIGN_OFF_FORM.md`.

Until a person other than the analyst completes this, the atlas stays provisional and the definitive expected-loss gate stays closed.

## 7. Files
- **Atlas:** `EWC26_Stage3_Atlas_512_v3.csv`
- **Registers:** `EWC26_Stage3_288_Cell_Review_Register_v3.csv`, `EWC26_Stage3_224_Reconciliation_v3.csv`
- **Logs:** `EWC26_Stage3_Resolution_Log_v3.csv`, `EWC26_Stage3_Open_Issues_v3.csv`
- **Validation and model input:** `EWC26_Stage3_Validation_v3.json`, `ewc26_atlas_PROVISIONAL_model_input_v3.csv`
- **Review:** `review_package/`
- **Scripts:** `../scripts/stage3/`. The whole pipeline is `RUN_ALL_STAGE3.sh`, with package-relative paths in `paths.py`; `s12`–`s15` are the v3 steps.
- **Pipeline inputs:** `inputs/` (unchanged copies of the supplied Stage 2/3 files) and `pipeline_work/raw/` (native map rasters from case PDF pp.15 and 18).
- **Portable validator:** `validate_stage3.py`
