# EWC26 Stage 4 — Analytical Model Report (17 Dec 2026)

**Status: COMPLETE AS PROVISIONAL.** Every regional figure uses the Stage 3 v3 atlas, which has not had independent human sign-off. All regional outputs are labelled `PROVISIONAL`.

The original `ewc26_model.py` is used unchanged:
- its SHA-256 matches the original upload;
- its own self-tests still pass;
- its `baseline_expected_loss` gate is tested and still refuses the provisional atlas.

Definitive expected-loss figures are therefore **blocked**, by design.

Portfolios in this report are **analytical benchmarks for Stage 5, not a recommended strategy.** All money is $M, undiscounted, 2027–2031.

## 1. What was built and checked

| Component | File |
|---|---|
| Model engine (case rules pp.12–36, stacking, timing, financing) | `ewc26_stage4.py` |
| All outputs | `run_stage4.py`, `run_stage4_constrained.py` |
| Optimisation: greedy reproduction, local search, best per forecast, calculation traces, break-evens, robustness | `optimise_stage4.py` → `outputs/19`–`24`; method in **`OPTIMISATION_METHODOLOGY.md`** |
| Feasibility of the selected package | `feasibility_checks.py` → `outputs/25_feasibility_checks.json` |
| Independent re-computation of outputs (separate arithmetic, not the engine) | `validate_stage4.py` → `outputs/18_independent_validation.json` |
| Reconciliation of the separate `EWC26_Stage4_Analytical_Package` (v2 atlas) | `legacy_reconciliation/` |
| Charts | `make_charts.py` → `outputs/charts/` |
| Original model and inputs (unchanged) and atlas v3 model input | `inputs/` |
| Rebuild everything / run every test | `RUN_ALL_STAGE4.sh`; `../run_all_tests.py [--reproduce]` → `../TEST_RESULTS.txt` |

**Tests run and passed:**
- **24/24 engine tests** (`outputs/00_model_tests.csv`). They cover every worked example in the case:
  - diplomacy: 50 → 42.5% and 20 → 17%;
  - Air-defence battery (AD): $450M / $650M cash, $88M and $220M instalments;
  - Western Mountain Pass (WMP): 80 → 76 / 72 / 68%;
  - AD 80 → 48%, fighter 80 → 40%, tank 80 → 52%, radar 40 → 50%;
  - hardening $2,300M → $1,150M;
  - X7: 40% → 20% → 13% with the AD inactive;
  - the combined 17% × 48% = 8.16% example;
  - tank exclusion on mountainous regions;
  - delivery timing and the drone factory's 2-year lead;
  - financing adds exactly 10%;
  - the original gate.
- **32/32 independent checks** (`outputs/18_independent_validation.json`). They include:
  - re-deriving every budget-constrained portfolio's annual spend from its item list (max difference $0.000M);
  - recomputing every break-even from the atlas cells;
  - checking that the selected package's items, annual table and 333 cell rows sum to the reported totals;
  - checking regret arithmetic, feasibility and the legacy reconciliation.
- **Clean-room reproduction:** `run_all_tests.py --reproduce` rebuilt Stage 3 and Stage 4 from inputs in a temporary copy. 18/18 key outputs were byte-identical, and all four suites passed there too (`TEST_RESULTS.txt`).

## 2. Audit findings — errors found and corrected

1. **Western Mountain Pass effect.** The previous Stage 4 handover said "5/10/15 percentage points". Case p.20 says *5%, 10%, 15% of the original value*, with the example 80% → 76%, 72%, 68%. This is now implemented multiplicatively (×0.95 in year 1, ×0.90 in year 2, ×0.85 from year 3), applied to every region.
2. **WMP financing.** The generic `purchase_payments()` would schedule $3,000M as $660M × 5 years. The WMP now uses its own function: exactly 3 × $1,100M, starting in the purchase year.
   - Started in 2030, $1,100M falls after 2031; it is reported and counted in total cost.
   - A test guards against the generic function being used for the WMP.
3. **"Exposure" mislabelled as loss.** The earlier figures of $74,980M and $75,535M were conditional exposures given war, not expected losses. The recalculated base is **$74,970M** (atlas v3). The rule-II figure ($75,535M) is superseded.
4. **Financing switch bug (found and fixed during this build).** Instalment variants briefly priced the same as cash. The fix is `with_financing()`, plus a test that instalments add exactly 10% and a validation check that instalment spend exceeds cash spend.
5. **Double counting checked:**
   - Healthcare redirection is a *funding source*. Its opportunity cost is reported separately and not added to economic cost again.
   - Oil revenue is financing and is excluded from risk-adjusted cost.
   - Instalment interest and the WMP's $300M interest are counted once.
   - Operating costs run from the purchase year to 2031 only.
   - Diplomacy is costed only in implemented years.
6. **Two Stage 4 packages existed.** Your separate `EWC26_Stage4_Analytical_Package` (fiscal-only `stage4_model.py`, with no effectiveness or optimisation code) reads the **v2** atlas input `ewc26_atlas_PROVISIONAL_model_input.csv`.
   - That is why it reports $74,980M / $75,535M.
   - The v3 figure is **$74,970M**. The $10M difference is exactly B7 + I2: v2 valued each as Mountain $50M in a Very Low (10%) zone; v3 gives them no value, per your directive.
   - The reconciled outputs are `legacy_reconciliation/stage4_provisional_atlas_sensitivity_v3.json` and `…_sensitivities_v3.csv`, with the cell-level difference in `exposure_v2_vs_v3_cell_differences.csv`.
   - Its rule-II case is superseded.
7. **Rules tightened in the optimiser; neither changes the result.**
   - The WMP must start by 2029, so its three instalments fall within 2027–31; this matches the other package.
   - Identical systems may not cover the same region (strict reading of p.32).
   - The re-run reproduces $10,880M / $44,251.1M exactly.
8. **Units and probabilities.** $M throughout. Percentages are converted to decimals once, in the loaders. Diplomacy and WMP are multiplicative; radar is +10 percentage points of effectiveness.

## 3. Regional exposure (PROVISIONAL)

- **Conditional damage exposure given war: Σ V×q = $74,970M**, from a total value of $169,200M across 333 Inside/Partial regions.
- **By land type:** Industrial $28.5B (38%), City $13.6B, Capital $13.2B, Rural $8.4B, Bridge $5.0B, Airport $2.4B, Reservoir $1.9B, Forest $1.5B, Mountain $0.3B. Industrial, City and Capital together account for **74%**.
- **By threat zone:** High $35.7B and Very High $32.7B, so **91% of exposure is in High/Very High zones**. The ten most exposed regions hold 24.5%.
- **Stage 3 sensitivities are immaterial:**
  - C15/F6/G8 as Rural: +$45M of exposure (+0.06%).
  - B7/I2 as Mountain: +$10M.
  - Imputed river threats: $0 at the low end; +$35M even if all are set to Very High.

## 4. War-probability forecasts

**Disagreement:**
- **Range:** the five stakeholders differ by 38–55 percentage points in every year, a max/min ratio of 11–22×.
- **Five-year sums of annual p:** Public 17%, Finance 63%, General 89%, Intelligence 111%, Defence Industry Executive 250%.
- **Direction:** Intelligence is the only rising path, driven by capabilities expected to become operational in 2029 (p.11).

**Treatment:**
- **All five paths are kept separate** in every output. Four derived paths are labelled "analytical": pooled mean, median, min envelope and max envelope.
- **Analytical base case: equal-weight pooled mean** (22.4, 21.0, 22.0, 20.6, 20.0%).
  - Expected loss is linear in p, so the equal-weight average of the five stakeholders' expected losses equals the expected loss at the pooled path.
  - The pooled path is therefore the risk-neutral central case if no stakeholder is more credible than another.
  - Unequal weights are a defensible Stage 5 choice (for example, discounting the Defence Industry Executive's commercial interest, noted on p.11), but they must be argued.
- **Robustness is judged across all five paths** using regret (Section 7), not on the pooled path alone.
- **Limitation:** the case treats years independently (p.12). Summing p across years therefore implies more than one expected war-start for the Intelligence Director (1.11) and the Executive (2.5), and damage can recur. This follows the case instruction; no persistence or discounting is added.

**Baseline five-year expected loss (no measures, PROVISIONAL) = 74,970 × Σp:**

| Path | Public | Finance | General | Intelligence | Executive | **Pooled** | Median |
|---|---|---|---|---|---|---|---|
| $M | 12,745 | 47,231 | 66,723 | 83,217 | 187,425 | **79,468** | 53,229 |

## 5. Measure economics — break-even war probabilities
Each measure is evaluated alone, from 2027. The break-even is the constant annual war probability at which the expected loss avoided equals cost (`06_standalone_measure_benchmarks_PROVISIONAL.csv`).

| Measure (best placement) | Five-year cost | Break-even p | Pooled-path net benefit |
|---|---|---|---|
| AD battery on the Capital (V5:X7) | $650M | **3.05%** | +$3,861M |
| Fighter squadron, Q3:Z12, Capital Airport runway | $3,000M | **3.71%** | +$14,132M |
| Drone factory (2027) + 85 drones from 2029 | $2,300M | 3.76% | +$10,478M |
| Tank company (F10:G11) | $400M | 4.02% | +$1,707M |
| Western Mountain Pass (2027, 3 × $1,100M) | $3,300M | **7.34%** | +$6,154M |
| Diplomacy, per year (no other measures) | $1,000M | **8.89%** | +$1,519M in 2027 |
| Site hardening, single best region R4 | $300M | 6.52% | — |
| Site hardening, 50 highest-exposure regions | $15,000M | 10.18% (average over the 50) | +$16,228M |

**Full calculation:** every break-even, with its cost, financing, operating cost, exposure and formula, is in `OPTIMISATION_METHODOLOGY.md` §6 and `outputs/20_breakeven_calculations.csv`. The validator recomputes each one from the atlas cells.

**Reading this:**
- Every stakeholder except the Public has a mean annual p above 10%, so most measures pay for themselves on four of the five paths.
- On the Public path (mean 3.4%), only the Capital AD battery passes.
- Diplomacy's and hardening's break-evens rise once other protection has reduced exposure. That is why portfolios use them selectively.
- **WMP timing:** starting in 2027 is worth +$6,154M on the pooled path, 2028 +$3,702M, 2029 +$1,318M. Starts in 2030 or 2031 are not allowed in the optimiser, because the three instalments must fall inside 2027–31; they would have negative value anyway (−$1,028M and −$2,550M).

## 6. Benchmark portfolios

A greedy search adds, one at a time, the measure, start year and financing choice that most reduces total risk-adjusted cost (spend + expected loss). It respects every case rule: aerial systems don't stack, tanks never protect mountain or river regions, the fighter's runway sits in the central 4×4 of its coverage, drones need the factory's 2-year lead, and the WMP uses its fixed instalments.

**Unconstrained (pooled path):**
- Spend $16,950M, expected loss $32,698M, **total $49,648M**, against $79,468M for doing nothing.
- **Infeasible:** peak-year spend is $10,130M. Even with instalments the five-year spend is $17,800M, about $3.56B a year. Both exceed the $2.5B/yr ceiling of the defence budget plus full healthcare redirect.

**Budget-constrained, at most $2,500M in any year (pooled path) — the feasible benchmark:**
- **Contents:**
  - Fighter squadron (Capital Airport, 2027);
  - drone factory 2027 + 55 drones from 2029;
  - 7 tank companies (2027–29, some financed);
  - radar sited at H12 (2029);
  - diplomacy in 2028, 2030 and 2031;
  - no WMP: under the cap, its $1,100M instalments crowd out measures with better value.
- **Totals:** spend **$10,880M**, expected loss **$44,251M**, total **$55,131M**. That is −$24,337M (−30.6%) against doing nothing.
- **Annual spend:** $2,486M, $2,449M, $2,449M, $1,749M, $1,749M.
  - Healthcare redirect needed: about $950–986M/yr in 2027–29 and $249M/yr in 2030–31. That is $3,380M of healthcare opportunity cost over five years.
  - With oil revenue the redirect falls to about $600–636M/yr in 2027–29 and zero afterwards.
- **Cap variants (pooled path):**
  - **$1,500M (budget only):** total $59,324M.
  - **$1,850M (budget + oil):** total $58,459M. The extra $350M/yr of capacity lowers risk-adjusted cost by $866M, on top of the $1,750M of revenue itself.
  - **$2,500M:** total $55,131M.
  - Redirecting healthcare money is therefore worth about $4.2B in risk-adjusted cost, against the $3.4B of healthcare funding it uses.

## 7. Robustness across the five forecasts (budget-constrained, `16_…`)

**Pooled benchmark versus doing nothing, total cost by path:**

| Path | Do nothing | Pooled benchmark |
|---|---|---|
| Executive | $187.4B | **$117.4B** |
| Intelligence | $83.2B | **$52.3B** |
| General | $66.7B | **$49.9B** |
| Finance | $47.2B | **$37.6B** |
| **Public** | **$12.7B** | $18.4B |

**Regret against the best package found for each path** (local search, `24_robustness_matrix_PROVISIONAL.csv`; method and full table in `OPTIMISATION_METHODOLOGY.md` §7):

| Path | Do nothing | Selected (pooled) | Best found for path | Regret of selected | Regret of do nothing |
|---|---|---|---|---|---|
| Executive | 187,425.0 | 117,387.2 | 117,155.5 | 231.7 | 70,269.5 |
| Intelligence | 83,216.7 | 52,341.9 | 51,425.0 | 916.9 | 31,791.7 |
| Finance | 47,231.1 | 37,624.3 | 36,537.4 | 1,086.9 | 10,693.7 |
| General | 66,723.3 | 49,855.1 | 49,207.0 | 648.0 | 17,516.3 |
| Public | 12,744.9 | 18,447.1 | 12,671.4 | **5,775.7** | 73.5 |

- **Worst case:** the selected package's maximum regret is **$5.8B** (Public path); on the other four paths it is at most $1.1B. Doing nothing's maximum regret is **$70.3B** (Executive path).
- **Superseded table:** `16b_…` holds the earlier greedy-only regret table, measured against the best greedy design per path. It is superseded by `24_…`, because local search lowered the best-known cost on the Intelligence path (−$959M) and the Executive path (−$232M).

**Inference:** a package built on the pooled path performs close to the best achievable on every path except the Public's, where any spending above the Capital AD battery is regretted. Doing nothing is the least robust choice.

**War probability scaled (pooled path, unconstrained benchmark held fixed):** benchmark total $33.3B / $66.0B / $82.3B at ×0.5 / ×1.5 / ×2, against do-nothing $39.7B / $119.2B / $158.9B.

## 8. Oil refinery (p.36)
- **Value:** the contract adds $350M/yr, $1,750M over five years.
- **No modelled interaction:** the case gives no link between the oil decision and war probability or regional damage, so it is separable from the defence portfolio.
- **Decision rule:** accept only if the unquantified environmental and political costs — including reversing the 83% referendum, and any strategic dependence on Northland — are judged below $350M/yr. This is a judgement for Stage 5; the model supplies the threshold and the budget effect (Section 6).

## 9. Assumptions and limitations (labelled)
1. **Provisional atlas:** no independent human sign-off. The B7/I2 and C15/F6/G8 alternatives and the imputed river threats are carried as sensitivities.
2. **Greedy benchmark:** it is a transparent heuristic, not a proven optimum. Better portfolios may exist; Stage 5 should treat benchmarks as lower bounds on achievable improvement.
3. **Placement simplifications:**
   - Coverage windows lie inside the 32×16 grid.
   - Radar coverage is centred on its mountainous site.
   - A tank's 2×2 block must contain no mountainous or river region (strict reading of p.24).
   - A feasible drone-factory site (two adjacent non-mountainous regions within 8 steps of an airport) is assumed to exist near the Capital Airport.
4. **Capital Airport fighter conversion cost $0:** p.25 says "quickly adapted"; no cost is given. Runway conversion and the 40% mountain surcharge are implemented but not used by the benchmarks.
5. **Cash option for the WMP:** shown only as a labelled sensitivity. Base case and benchmarks use the case's 3 × $1,100M arrangement.
6. **Scope of costs:** undiscounted; no indirect, supply-chain or persistent war damage; years independent (case p.12).
7. **Scope of analysis:** economic and fiscal comparison on the case's fictional grid; not operational military advice.

## 10. Outputs (`outputs/`)
- **00** tests
- **01 / 01b** forecasts and disagreement
- **02** baseline expected loss
- **03 / 03b** exposure decomposition and top 30 regions
- **04** diplomacy by year
- **05** WMP by start year
- **06** standalone measures
- **07** procurement and financing schedules (every item × year × cash/instalments, WMP, diplomacy, runways)
- **08 / 09 / 10** unconstrained benchmarks, regret and fiscal
- **11** original no-policy fiscal template
- **12** fiscal sensitivity grid (healthcare 0–1,000 × oil × cash/instalments)
- **13** oil frame
- **14** sensitivities
- **15 / 16 / 16b / 17** budget-constrained benchmarks, robustness, regret summary and fiscal
- **18** independent validation (32 checks)
- **19 / 19b** greedy vs local search and the move log
- **20** break-even calculations
- **21 / 22 / 23** selected package: items, annual table, 333 cell rows by year
- **24 / 24b** robustness matrix and best package per path
- **25** feasibility checks
- `optimisation_results_PROVISIONAL.json`
- `stage4_summary_PROVISIONAL.json` and `charts/`

**Reproduce:**
```
sh stage4/RUN_ALL_STAGE4.sh              # all Stage 4 outputs, about 3 minutes
python3 -I run_all_tests.py --reproduce  # every test + clean-room rebuild comparison
```
