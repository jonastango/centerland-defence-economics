# EWC26 Stage 4 — Atlas v5 downstream refresh

**Execution date:** 21 December 2026  
**Atlas source:** `EWC26_Stage3_Atlas_512_v5_USER_ADJUDICATED_PROVISIONAL.csv` (512 rows).  
**Authority:** project-owner instruction to treat v5 as the authoritative, verified working Atlas. The raw v5 CSV and historical review/audit records were not modified. A separate model-input copy sets `verification=Verified` to apply that instruction through the unchanged model gate.

## 1. Validation and exposure

- 512 unique grid cells loaded; 333 Inside/Partial and 179 Outside.
- All 24 Stage 4 model tests passed, including the original expected-loss gate accepting the authorised working copy.
- Conditional exposure given war: **$74,875M**. This is not expected loss; annual war probabilities are applied separately.
- Pooled-mean five-year do-nothing expected loss: **$79,367.5M**.

## 2. Forecast expected-loss results

| Forecast | Five-year baseline expected loss ($M) |
|---|---:|
| Defence Industry Executive | 187,187.5 |
| Intelligence Director | 83,111.3 |
| Minister of Finance | 47,171.3 |
| The General | 66,638.8 |
| The Public | 12,728.8 |
| Equal-weight pooled mean | 79,367.5 |

## 3. Carried-forward portfolio re-evaluation

The existing Stage 5 portfolio was re-evaluated against v5. This is a **fixed-portfolio benchmark**, not a fresh global or local optimum. It carries forward the fighter at Q3:Z12, 55 drones from 2029, seven tank companies, diplomacy in 2028/2030/2031 and the radar network. The radar site was reassessed because H12 is no longer mountainous under v5. The highest-scoring eligible 7x7 radar coverage centred on mountainous cell **H13** (weighted V×q coverage score $17,835M).

| Forecast | Baseline EL ($M) | Portfolio spend ($M) | Portfolio EL ($M) | Total cost ($M) |
|---|---:|---:|---:|---:|
| Executive | 187,187.5 | 10,970.0 | 106,421.8 | 117,391.8 |
| Intelligence | 83,111.3 | 10,970.0 | 41,449.5 | 52,419.5 |
| Finance | 47,171.3 | 10,970.0 | 26,723.4 | 37,693.4 |
| General | 66,638.8 | 10,970.0 | 38,940.1 | 49,910.1 |
| Public | 12,728.8 | 10,970.0 | 7,559.7 | 18,529.7 |
| Pooled mean | 79,367.5 | 10,970.0 | 44,218.9 | 55,188.9 |

Under the pooled mean, the fixed package reduces expected loss by **$35,148.6M** before subtracting the $10,970M programme cost. Risk-adjusted total cost is **$55,188.9M**, compared with $79,367.5M for doing nothing, a difference of $24,178.6M (30.5%).

## 4. Marginal removal tests (pooled forecast)

| Item | Marginal net benefit ($M) |
|---|---:|
| Fighter | 10,482.0 |
| Factory and 55 drones (joint) | 4,290.6 |
| Tank 1 | 1,044.2 |
| Tank 2 | 610.8 |
| Tank 3 | 312.2 |
| Tank 4 | 277.1 |
| Tank 5 | 216.9 |
| Tank 6 | 54.1 |
| Tank 7 | 9.5 |
| Diplomacy 2028 | 631.5 |
| Diplomacy 2030 | 217.4 |
| Diplomacy 2031 | 182.0 |
| Radar network (relocated to H13) | 216.2 |

These are removal tests and are not additive because measures interact and coverage overlaps. The final tank remains marginal.

## 5. Fiscal constraint warning

The item-level cash-flow reconstruction of the carried-forward package produces annual spend of **$2,486M, $1,796M, $2,696M, $1,996M and $1,996M** for 2027–2031. The 2029 requirement exceeds the $2,500M annual ceiling by **$196M**. This differs from the old Stage 5/6 annual schedule and must be resolved before the portfolio can be called feasible. Do not reuse the old Stage 7 funding table as final.

## 6. Interpretation and limitations

1. The old Stage 5/6 figures based on the earlier Atlas are superseded by this v5 fixed-portfolio re-evaluation.
2. The carried-forward package is **not re-optimised**. Full greedy/local search did not complete within the available execution window. Therefore the figures above are comparative re-evaluation, not proof of an optimal or feasible package.
3. The radar placement at H12 is invalid under v5; H13 is the best eligible coverage centre found by the weighted V×q criterion.
4. Financing cash-flow assumptions need final item-level confirmation; the resulting 2029 cap breach is explicitly retained rather than hidden.
5. The original Atlas v5 file, Atlas v3 and historical audit records are preserved unchanged.

## 7. Outputs

- `v5_baseline_expected_loss.csv`
- `v5_exposure_by_land_type.csv`
- `v5_exposure_by_threat.csv`
- `v5_portfolio_forecast_reconciliation.csv`
- `v5_selected_portfolio_annual.csv`
- `v5_marginal_removal_tests.csv`
- `v5_model_tests.csv`
- `v5_refresh_summary.json`
- `run_v5_refresh.py` and isolated Stage 4 model/input copy
