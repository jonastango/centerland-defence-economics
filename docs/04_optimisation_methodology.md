# EWC26 Stage 4 — Optimisation Methodology and Calculations (PROVISIONAL)

Every number here is produced by scripts in this folder and re-checked by `validate_stage4.py`, which uses separate arithmetic from the atlas and item lists, not the engine. All figures use the **provisional** Stage 3 v3 atlas, are in **$M**, cover **2027–2031**, and are **undiscounted**. The selected package is an **analytical benchmark for Stage 5, not a strategy recommendation**.

## 1. Where the code is

| What | File |
|---|---|
| Case rules, effectiveness, stacking, timing, costs and financing (the engine) | `ewc26_stage4.py` (`evaluate`, `apply`, `greedy`, `identical_overlap`, `wmp_payments`, `with_financing`) |
| Greedy construction runs, budget-constrained | `run_stage4_constrained.py` → outputs `15`–`17` |
| Local search, best package per forecast, traces, break-evens, robustness | `optimise_stage4.py` → outputs `19`–`24` |
| Feasibility checks (factory site, runway, radar site, overlap, cap) | `feasibility_checks.py` → output `25` |
| Tests | `test_engine.py` (24 case-example tests), `validate_stage4.py` (32 independent checks), `../run_all_tests.py` |

**Reproduce:**
```
sh stage4/RUN_ALL_STAGE4.sh
python3 -I run_all_tests.py --reproduce
```
The `--reproduce` run rebuilds everything in a clean copy. 18/18 key outputs are byte-identical; see `TEST_RESULTS.txt`.

## 2. Effectiveness assumptions — all from the case (no invented figures)

| Measure | Effect used | Coverage / placement rule | Cost | Case page |
|---|---|---|---|---|
| Air-defence battery | damage probability ×0.60 (×0.50 with radar) | 3×3 block; centre in Centerland | $400M + $50M/yr | 23, 26, 31 |
| Fighter squadron | ×0.50 (×0.40 with radar) | 10×10 block; runway in the central 4×4 (Capital Airport U9–W9) | $1,500M + $300M/yr | 23, 25 |
| Tank company | ×0.65, applied after any aerial system | 2×2 block; no mountainous or river region | $300M + $20M/yr | 24, 30 |
| Interceptor drone | ×0.70 (×0.60 with radar) | 1 region; needs an operational factory | $20M each | 24, 27 |
| Drone factory | enables drones 2 years after purchase | 2 adjacent non-mountainous regions within 8 steps of an airport | $600M | 27, 32 |
| Radar network | +10 percentage points to AD/fighter/drone in range | 7×7 block; sited on a mountainous region | $300M + $50M/yr | 26 |
| Site hardening | damage value ×0.50 | 1 region | $300M | 27, 30 |
| Western Mountain Pass | every region ×0.95 / ×0.90 / ×0.85 in years 1 / 2 / 3+ | — | 3 × $1,100M (incl. $300M interest) | 20, 31 |
| Diplomacy | war probability ×0.85 in that year | — | $1,000M per year | 13, 31 |

**Interaction rules:**
- Aerial systems don't stack; only the strongest applies (p.29).
- A tank applies after aerial protection (p.30).
- Hardening, WMP and diplomacy multiply (pp.30–31).
- Identical systems may not cover the same region. This is the strict reading of p.32 and is enforced.

**Timing and financing:**
- Everything is delivered at the start of its purchase year; the drone factory needs 2 years (p.32, p.27).
- Operating costs run from the purchase year to 2031 and cannot be financed (p.31–32).
- Optional instalments run to 2031 with a one-time 10% fee (p.32).
- The WMP must start by 2029 so that its three instalments fall inside the horizon.

**Labelled assumptions:**
- Converting Capital Airport for fighters costs $0 (p.25 says "quickly adapted"; no price is given).
- Radar coverage is centred on its site.
- Coverage windows lie inside the grid.

## 3. Objective and constraint

- **Total risk-adjusted cost** = Σ_t spend_t + Σ_t p_t·d_t·E_t, where:
  - spend includes any instalment interest;
  - p_t is the annual war probability;
  - d_t = 0.85 in diplomacy years, otherwise 1;
  - E_t = Σ_i V_i · h_i,t · q_i,t (V = region value, h = hardening factor, q = protected damage probability).
- **Constraint:** spend_t ≤ $2,500M in every year, i.e. the $1,500M defence budget plus the full $1,000M healthcare redirect (p.34).
- **Oil:** revenue is shown separately (financing, not a reduction in risk).
- **Healthcare:** redirected money is a funding source; its opportunity cost is reported and not added a second time.

## 4. Algorithm

1. **Greedy construction.** Repeatedly add the single candidate × start year × financing choice that lowers total cost most and keeps every year within the cap. The candidates are:
   - diplomacy in each year;
   - the WMP;
   - hardening of the top 45 regions;
   - the top 25 AD windows;
   - the top 4 fighter windows that satisfy the runway rule;
   - the top 22 eligible tank windows;
   - the top 6 radar windows;
   - the drone factory, with drones then added on every region where the marginal saving exceeds $20M.
2. **Local search.** Apply the best of these moves until none lowers cost: remove an item; change an item's start year or financing; add any candidate. Drones are re-chosen after each accepted move.
3. **Best package per forecast.** Run the local search on each path, starting from whichever tested package is cheapest on that path.
4. **Limits.** This is a transparent heuristic, not a proof of global optimality. Section 7 reports the evidence on how close it gets.

## 5. Reproduction of the reported figures

| | Recorded earlier | Re-run (`19_…`) |
|---|---|---|
| Spend | $10,880M | **$10,880.0M** |
| Expected loss | $44,251.1M | **$44,251.1M** |
| Total | $55,131.1M | **$55,131.1M** |
| Local-search improvement | — | **$0.0M** (no improving move exists) |

Against doing nothing on the pooled path ($79,468.2M), the package saves **$24,337.1M (30.6%)**.

### Selected package — items (`21_…`)

| Item | Start | Financing | Five-year cash | Coverage exposure ΣV·q | Loss avoided if kept | Net value (removal test) |
|---|---|---|---|---|---|---|
| Fighter squadron Q3:Z12 | 2027 | cash | 3,000 | 32,325 | 13,646.6 | 10,646.6 |
| Drone factory | 2027 | cash | 600 | — | (enables drones) | 4,395.8 incl. drones |
| 55 interceptor drones | 2029 | cash | 1,100 | 37,240 | 6,095.8 | 4,995.8 |
| Tank F10:G11 | 2027 | instalments | 430 | 5,680 | 1,474.2 | 1,044.2 |
| Tank H14:I15 | 2028 | cash | 380 | 5,600 | 1,020.7 | 640.7 |
| Diplomacy | 2028 | annual | 1,000 | — | 1,634.0 | 634.0 |
| Tank Q6:R7 | 2028 | cash | 380 | 5,550 | 722.2 | 342.2 |
| Radar E9:K15 (site H12) | 2029 | cash | 450 | 18,555 | 741.4 | 291.4 |
| Tank W6:X7 | 2028 | cash | 380 | 5,280 | 687.1 | 307.1 |
| Diplomacy | 2030 | annual | 1,000 | — | 1,217.4 | 217.4 |
| Diplomacy | 2031 | annual | 1,000 | — | 1,182.0 | 182.0 |
| Tank M3:N4 | 2028 | instalments | 410 | 3,120 | 626.9 | 216.9 |
| Tank P11:Q12 | 2029 | cash | 360 | 3,725 | 444.1 | 84.1 |
| Tank U6:V7 | 2029 | instalments | 390 | 4,040 | 399.5 | 9.5 |
| **Total** | | | **10,880** | | | |

How to read this table:
- **Net value** = total cost without the item − total cost with it. Every item is positive, so removing any one raises cost.
- The values do not add up to the package total, because the items interact (aerial systems don't stack; tanks act on the protected probability).
- Coverage exposures may overlap between items.
- `23_…` gives the protected q, damage factor and exposure for each of the 333 cells in each year.

### Selected package — by year (`22_…`)

| | 2027 | 2028 | 2029 | 2030 | 2031 | Total |
|---|---|---|---|---|---|---|
| Pooled p | 22.4% | 21.0% | 22.0% | 20.6% | 20.0% | |
| With diplomacy | 22.4% | 17.85% | 22.0% | 17.51% | 17.0% | |
| Exposure, no measures | 74,970 | 74,970 | 74,970 | 74,970 | 74,970 | |
| Exposure, with package | 56,819.5 | 51,872.2 | 39,398.9 | 39,398.9 | 39,398.9 | |
| Expected loss, no measures | 16,793.3 | 15,743.7 | 16,493.4 | 15,443.8 | 14,994.0 | 79,468.2 |
| Expected loss, with package | 12,727.6 | 9,259.2 | 8,667.8 | 6,898.8 | 6,697.8 | **44,251.1** |
| Spend | 2,486.0 | 2,448.5 | 2,448.5 | 1,748.5 | 1,748.5 | **10,880.0** |
| Healthcare redirect needed | 986.0 | 948.5 | 948.5 | 248.5 | 248.5 | 3,380.0 |

**Why diplomacy is missing in 2027 and 2029:** adding $1,000M in those years would break the $2,500M cap ($2,486M and $2,448.5M are already committed). In 2030 and 2031 it pays: once the package has cut exposure to $39,399M, its break-even rises to 16.9%, and p is above that.

## 6. Break-even war probabilities (`20_…`)

A break-even is the constant annual war probability at which a measure's expected loss avoided equals its cost, with **five-year cost divided by five-year avoided exposure**. Diplomacy is a same-year decision, so it is one year's cost over one year's benefit. Each measure is evaluated on its own, from 2027.

| Measure | Purchase | Interest if financed | Operating cost | Five-year cost | Relevant exposure | Annual exposure reduction | Five-year reduction (p = 100%) | Break-even (cash) | Break-even (financed) |
|---|---|---|---|---|---|---|---|---|---|
| AD battery V5:X7 (Capital) | 400 | 40 | 50 × 5 = 250 | 650 | ΣV·q = 10,640 | 0.40 × 10,640 = 4,256 | 21,280 | **3.055%** | 3.242% |
| Fighter Q3:Z12 | 1,500 | 150 | 300 × 5 = 1,500 | 3,000 | 32,325 | 0.50 × 32,325 = 16,162.5 | 80,812.5 | **3.712%** | 3.898% |
| Tank F10:G11 | 300 | 30 | 20 × 5 = 100 | 400 | 5,680 | 0.35 × 5,680 = 1,988 | 9,940 | **4.024%** | 4.326% |
| Western Mountain Pass (2027) | 3,000 | 300 (case) | 0 | 3,300 (case: 3 × 1,100) | X = 74,970 | X × 0.05 / 0.10 / 0.15 / 0.15 / 0.15 | 44,982 | 6.669%, cash assumed | **7.336%** (case financing) |
| Diplomacy (one year) | 1,000/yr | — | — | 1,000 per year | X = 74,970 | 0.15 × 74,970 = 11,245.5 per year | — | **8.892% per year** | — |
| Hardening R4 (top region) | 300 | 30 | 0 | 300 | V·q = 1,840 | 0.5 × 1,840 = 920 | 4,600 | 6.522% | 7.174% |

**Formulas:**
- AD: 650 / 21,280 = 3.055%
- Fighter: 3,000 / 80,812.5 = 3.712%
- Tank: 400 / 9,940 = 4.024%
- WMP: 3,300 / 44,982 = 7.336%
- Diplomacy: 1,000 / 11,245.5 = 8.892%

**Corrections to what I reported before:**
- The WMP break-even of 7.34% uses the case's financed cost of $3,300M; with a $3,000M cash payment (an assumption) it would be 6.67%.
- The hardening figure I reported earlier (10.18%) was an average over 50 regions; the single best region (R4) breaks even at 6.52%.
- Break-evens rise once other measures have already reduced exposure. Diplomacy, for example, needs 11.7% in 2027 and 16.9% from 2029 within the selected package.

## 7. Robustness (`24_…`)

The **best package for a path** is the minimum found by local search on that path; that minimum is the benchmark.

| Forecast (Σp) | Do nothing | Selected package (spend + loss = total) | Best for this path (spend + loss = total) | Selected vs do nothing | Regret of selected | Regret of do nothing |
|---|---|---|---|---|---|---|
| Defence Industry Executive (2.50) | 187,425.0 | 10,880 + 106,507.2 = 117,387.2 | 11,520 + 105,635.5 = 117,155.5 | −70,037.8 | 231.7 | 70,269.5 |
| Intelligence Director (1.11) | 83,216.7 | 10,880 + 41,461.9 = 52,341.9 | 10,900 + 40,525.0 = 51,425.0 | −30,874.8 | 916.9 | 31,791.7 |
| Minister of Finance (0.63) | 47,231.1 | 10,880 + 26,744.3 = 37,624.3 | 6,910 + 29,627.4 = 36,537.4 | −9,606.8 | 1,086.9 | 10,693.7 |
| The General (0.89) | 66,723.3 | 10,880 + 38,975.1 = 49,855.1 | 8,110 + 41,097.0 = 49,207.0 | −16,868.2 | 648.0 | 17,516.3 |
| The Public (0.17) | 12,744.9 | 10,880 + 7,567.1 = 18,447.1 | 650 + 12,021.4 = 12,671.4 | **+5,702.2** | **5,775.7** | 73.5 |
| Pooled mean (1.06) | 79,468.2 | 55,131.1 | 55,131.1 | −24,337.1 | 0 | 24,337.1 |

**Regret** = a package's total cost on a path − the lowest total found for that path.
- The **worst-case regret** of the selected package across the five stakeholder paths is **$5,775.7M (the Public path)**; on every other path it is at most $1,087M.
- Doing nothing has a worst-case regret of **$70,269.5M (Executive path)**.

**What changed from my earlier report:**
- The earlier "best" packages came from one greedy pass. Local search lowered the best-known cost on two paths: Intelligence by $959M and the Executive by $232M (starting from the pooled package).
- The selected package's maximum regret is unchanged ($5.8B). Doing nothing's regret is now $70.3B rather than $70.0B.

## 8. Feasibility checks (`25_feasibility_checks.json`)

- **Drone factory:** 198 legal sites exist, for example R3+S3, one step from the Northern Airstrip.
- **Fighter:** the Capital Airport runway U9–W9 lies in the central 4×4 of Q3:Z12.
- **Rules:** no identical-system overlap; peak year $2,486M is within the cap; no tank covers a mountainous or river region.
- **Radar site H12** is mountainous only through a 4-px contour clip (evidence-based, Low confidence):
  - Moving the radar to H13, a site with clear contour lines, costs +$54.2M.
  - Dropping the radar costs +$291.4M.
  - The result does not depend on the marginal contour.
