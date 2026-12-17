# EWC26 Stage 3 — Atlas v5 adjudication and validation status

**Date:** 17 December 2026  
**Atlas:** `EWC26_Stage3_Atlas_512_v5_USER_ADJUDICATED_PROVISIONAL.csv`

## User decisions applied
- AA1, M14, AC12, A14, Q13 and Z11: white / unclassified; no economic value. Their previous country-inclusion labels are retained provisionally.
- B7: Mountain, $50M.
- I2: white / unclassified; no economic value.
- C15: Mountain, $50M.
- F6: Rural, $200M.
- G8: both Rural and Mountain; Rural selected for $200M valuation under the highest-value overlap rule.
- H12 and G16: no mountain contours.

## Technical validation
The updated Atlas and its Stage 4 model-input file pass **18/18 custom v5 consistency checks**.

Checks cover:
- 512 unique region IDs;
- model-input/Atlas alignment;
- permitted inclusion categories;
- outside-cell exclusion;
- threat-zone probability mapping;
- economic-value mapping;
- full value for Partial cells;
- contour/defence flag consistency;
- the recorded user adjudications;
- recomputed totals;
- preservation of provisional labels and the import gate.

## Recomputed provisional totals
- Total economic value: **$168,750M**
- Conditional exposure given war: **$74,875M**

These are not expected losses and remain provisional.

## What this validation does not establish
- It is a consistency validation of the v5 files, not a fresh pixel-level reinspection of all map evidence.
- It does not constitute independent human sign-off.
- The original 31-check Stage 3 validator was written for v3 and cannot be represented as having validated v5.
- Stage 4 has not yet been rerun against the v5 model input.
- H12 is the selected radar site; its contour decision changed to No, so radar siting/eligibility must be re-evaluated in Stage 4.

## Required next action
An independent human reviewer must check the Atlas v5 against the original case maps, complete the v5 sign-off form, and return a correction log if needed. Then rerun Stage 3 validation and Stage 4 using the final adjudicated input. Keep all rows provisional until that process is complete.
