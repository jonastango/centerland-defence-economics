# Economics World Cup 2026 — Centerland: final analytical recommendation (Stages 4–7)

**Execution date:** 21 December 2026  
**Regional source:** user-authorised Atlas v5 working release (512 cells; 333 Inside/Partial).  
**Status:** complete and internally reconciled through Stage 7. The portfolio is a budget-feasible greedy benchmark, **not a mathematically proven global optimum**. The project-owner authorisation governs use of Atlas v5; historical raw audit files remain unchanged.

## Executive recommendation

Adopt the pooled-forecast constrained portfolio below as the recommended base strategy. It reduces five-year expected economic loss from **$79,367.5M** to **$43,988.5M**. Procurement and programme cash spending is **$11,000.0M**, producing a total risk-adjusted cost of **$54,988.5M**, compared with **$79,367.5M** for doing nothing. The modelled saving is **$24,379.0M (30.7%)**.

This is an economic decision model, not an operational deployment plan. Locations are grid-based case placements only.

## Stage 4 — risk and exposure baseline

- Conditional economic exposure if war occurs: **$74,875.0M**. This is not expected loss.
- Equal-weight pooled annual war probabilities: **22.4%, 21.0%, 22.0%, 20.6%, 20.0%** for 2027–2031.
- Pooled five-year do-nothing expected loss: **$79,367.5M**.
- Stakeholder five-year baseline expected losses are in `v5_baseline_expected_loss.csv`; the five original stakeholder paths are retained separately.

## Stage 5 — selected strategy

| Measure | Timing | Placement / scope | Financing |
|---|---:|---|---|
| Fighter squadron | 2027 | Q3:Z12; existing Capital Airport runway U9:W9 | Cash |
| Drone factory | 2027 | S3:S4, adjacent eligible cells one step from the T3 airport | Cash; operational 2029 |
| Interceptor drones (55) | 2029 | 55 distinct eligible regions; see `final_drone_deployment.csv` | Cash |
| Tank companies (6) | 2027–29 | F10:G11; H14:I15; W6:X7; P11:Q12; Q6:R7; L3:M4 | Three financed, three cash; item schedule in CSV |
| Radar network 1 | 2028 | M2:S8, mountain site P5 | Cash |
| Radar network 2 | 2029 | E10:K16, mountain site H13 | Cash |
| Diplomacy | 2028, 2030, 2031 | National/regional initiative | $1,000M in each selected year |
| Western Mountain Pass | — | Not selected | — |
| Site hardening | — | Not selected | — |

The H12 radar placement from the superseded portfolio is removed. Both current radar sites are mountainous under v5. Fighter runway eligibility is met by the existing Capital Airport runway inside the fighter coverage's central 4×4. The factory site is specified as S3:S4 and meets the adjacency, terrain and airport-distance requirements. All 55 drones are operational from 2029, two years after the 2027 factory purchase.

## Stage 6 — optimisation, robustness and marginality

The candidate-set greedy search evaluates measures, placements, start years and cash/instalment choices subject to the **$2,500M annual ceiling**. The selected pooled portfolio is not a global optimum certificate; greedy selection is path-dependent and the candidate generator is deliberately bounded. Five path-specific constrained greedy benchmarks were also run and are included in `path_specific_benchmark_comparison.csv`.

The pooled portfolio's total risk-adjusted cost across each forecast is:

| Forecast | Expected loss ($M) | Spend ($M) | Total ($M) |
|---|---:|---:|---:|
| Defence Industry Executive | 105,933.6 | 11,000.0 | 116,933.6 |
| Intelligence Director | 41,084.8 | 11,000.0 | 52,084.8 |
| Minister of Finance | 26,595.5 | 11,000.0 | 37,595.5 |
| The General | 38,792.5 | 11,000.0 | 49,792.5 |
| The Public | 7,536.4 | 11,000.0 | 18,536.4 |
| Pooled mean (equal weights) | 43,988.5 | 11,000.0 | 54,988.5 |
| Median of five | 29,477.9 | 11,000.0 | 40,477.9 |
| Low envelope (min) | 7,536.4 | 11,000.0 | 18,536.4 |
| High envelope (max) | 105,933.6 | 11,000.0 | 116,933.6 |


Risk scaling of the pooled path is in `final_risk_sensitivity.csv` (0.5× to 2.0×). The case assumes annual war probabilities are independent year-specific inputs and does not require conditional updating after earlier peace years. All five stakeholder paths remain visible rather than being collapsed into a single forecast.

## Stage 7 — final fiscal plan

| Year | Portfolio cash ($M) | Defence budget ($M) | Healthcare redirection ($M) | Healthcare left ($M) | Funding gap ($M) |
|---|---:|---:|---:|---:|---:|
| 2027 | 2,486.0 | 1,500.0 | 986.0 | 14.0 | 0.0 |
| 2028 | 2,478.5 | 1,500.0 | 978.5 | 21.5 | 0.0 |
| 2029 | 2,478.5 | 1,500.0 | 978.5 | 21.5 | 0.0 |
| 2030 | 1,778.5 | 1,500.0 | 278.5 | 721.5 | 0.0 |
| 2031 | 1,778.5 | 1,500.0 | 278.5 | 721.5 | 0.0 |
| **Total** | **11,000.0** | **7,500.0** | **3,500.0** | **1,500.0** | **0.0** |

All annual requirements remain at or below $2,500M and healthcare redirection remains below $1,000M in every year. The base case rejects Northland's offer and assumes no oil revenue. If accepted, $350M/year would reduce healthcare diversion where there is residual need; it does not change expected loss in the case model. The offer's environmental and political externalities, including reversal of the 83% referendum, are not monetised. The decision should therefore be framed as a political/economic judgement, not as a pure fiscal optimisation.

## Assumptions and limitations

1. Atlas v5 is used under the user's explicit project-owner authorisation. The separate working model-input copy records this authorisation for the unchanged model gate; original source files and audit history are preserved.
2. Equal-weight pooled mean is the central forecast because no stakeholder has been assigned a superior evidential weight. The path-specific outputs show the consequences of alternative beliefs.
3. The search is a transparent greedy heuristic over a bounded candidate set. It is not a proof of global optimality; alternative weights, candidates or constraints may change the package.
4. Cash and instalment timing follows the case: operating costs are paid annually from purchase year; instalment principal carries 10% one-time interest; the factory's two-year lead is respected.
5. The factory's location is now explicitly recorded (S3:S4; corrected from T3:T4 in the 22 Dec audit, because T3 is the airstrip itself), closing the previous location omission. The case does not specify an economic value adjustment for the factory site.
6. No WMP or hardening is selected in the pooled constrained solution because their marginal cost-effectiveness is lower once the chosen portfolio is in place.
7. The model is undiscounted and does not quantify indirect, persistent, environmental or political welfare effects beyond what the case specifies.

## Quality assurance

**24/24 final checks passed.** Full detail: `final_feasibility_checks.csv`. The 24 original Stage 4 model tests are retained in `v5_model_tests.csv`; this close-out adds checks for exact item placements, factory location, drone count/lead time, radar terrain, non-overlap, annual cash ceilings and Stage 7 funding.

## Reproducibility and output index

Run `python finalise_stages4_7.py` from this folder after ensuring `pooled_cap2500.pkl` is present. Main outputs: `final_stages4_7_summary.json`, `final_portfolio_items.csv`, `final_drone_deployment.csv`, `final_portfolio_all_forecasts.csv`, `final_portfolio_annual_forecasts.csv`, `final_stage7_fiscal_plan.csv`, `final_risk_sensitivity.csv`, `path_specific_benchmark_comparison.csv`, and `final_feasibility_checks.csv`.
