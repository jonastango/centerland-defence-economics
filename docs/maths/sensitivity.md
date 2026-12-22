# Workstream D: sensitivity analysis — which inputs drive the recommendation?

**Code:** `src/analysis/sensitivity/` · **Tests:** `tests/test_sensitivity.py` (18 tests) · **Outputs:** `results/sensitivity/`
**Reproduce:** `python3 src/analysis/sensitivity/run_sensitivity.py` (about 4–6 min on 2 shared cores; `--quick` for about 1 min).

Every number below comes from `results/sensitivity/summary.json` or the CSV named next to it.

---

## Refresh for the MILP-optimal portfolio (22 Dec)

**Code:** `src/analysis/sensitivity/run_sensitivity_v2.py` · **Tests:** `tests/test_sensitivity_v2.py` (7 tests) · **Outputs:** `results/sensitivity_v2/` (`summary.json`, `tornado_fixed_portfolio.csv`, `tornado_old_vs_new.csv`, `sobol_*.csv`, `discount_pv_curve.csv`, `breakeven_single_parameter.csv`, PNGs)
**Reproduce:** `python3 src/analysis/sensitivity/run_sensitivity_v2.py` (about 1.5 min on 2 shared cores).

The sections after this one describe the methods and the **old** results for the greedy portfolio. They are kept as history in `results/sensitivity/`.

### What changed and why it matters for sensitivity

The recommendation is now the MILP-proven optimum: six AD batteries, one fighter squadron, seven tank companies, two radars and three hardened regions, all bought in 2027 on instalments. Spend is $12,450M and the total is **$51,207.71M**. It has **no drones, no drone factory, no diplomacy and no WMP**. Sensitivity analysis asks how the result changes when an input changes, so it depends on what is in the portfolio:

- **AD effectiveness and hardening now matter.** For the greedy portfolio they had exactly zero effect, because it contained neither.
- **Drone effectiveness, diplomacy and WMP now have exactly zero effect.** The tornado confirms a swing of $0.00M for all three.

**Wrapper check.** The parameter-exposed wrapper equals the engine's `evaluate()` on the new portfolio to **$0.00M** with both the full re-computed loss loop and the shortcut. The vectorised Sobol model also matches exactly (`summary.json → wrapper_verification`). The tolerance required was $0.01M.

### Headline: old vs new (pooled forecast, portfolio held fixed)

| | Old (greedy) | **New (MILP)** |
|---|---:|---:|
| Saving vs doing nothing | $24,378.95M (30.7%) | **$28,159.79M (35.5%)** |
| Expected loss avoided ÷ spend (benefit–cost ratio) | 3.216 | **3.262** |
| Effectiveness break-even multiplier | 0.277 | **0.275** |
| War-probability break-even scale | 0.311 | **0.307** |
| … as cumulative five-year war probability (case 1.06) | 0.330 | **0.325** |
| Discount rate at which it stops paying | none up to 100% | **none up to 100%** |

### Tornado: each input ±20%, one at a time (`tornado_fixed_portfolio.csv`, `tornado_old_vs_new.csv`)

| Rank | Input | Swing, new ($M) | Swing, old ($M) |
|---|---|---:|---:|
| 1–2 | War probability scale / all region values | 16,244 | 14,152 |
| 3 | Damage probability, very-high zone | 8,086 | 6,716 |
| 4 | Value of industrial regions ($2,300M) | 7,817 | 6,468 |
| 5 | Damage probability, high zone | 7,404 | 6,738 |
| 6 | Fighter effectiveness | 5,341 | 5,659 |
| 7 | All costs | 4,980 | 4,400 |
| **8** | **AD battery effectiveness** | **4,176** | 0 |
| 9 | Capital value | 3,680 | 3,317 |
| 10 | City/reservoir value | 2,456 | 1,764 |
| 11 | Tank effectiveness | 2,401 | 1,856 |
| 12 | Radar bonus | 969 | 608 |
| **14** | **Hardening effectiveness** | **796** | 0 |
| – | Drone effectiveness / diplomacy / WMP | **0** | 2,142 / 1,603 / 0 |

**Reading it.** The order at the top barely changes. How likely war is, how likely a region is to be hit, and how much the industrial regions are worth still matter far more than any protection parameter. Every swing is a little larger, because the portfolio now avoids more loss ($40,610M against about $35,379M before), so anything that scales the avoided loss moves the saving more. AD effectiveness jumps from irrelevant to 8th: six batteries protect several high-value city blocks. Hardening enters at 14th. It only touches three regions, so even a 20% change in how well it works moves the saving by less than $0.8bn. The cost swing rises from $4,400M to $4,980M simply because spend rose from $11,000M to $12,450M (±20% of spend).

### Sobol indices (`sobol_main.csv`, `sobol_equal_ranges.csv`)

Same ranges as before: war scale 0.5–2×, everything else ±20%. The varied protection inputs are now AD, fighter, radar, tank and hardening.

- **Main ranges:** the war scale explains almost all the variance (ST = **0.898**; old 0.899). Next come the very-high-zone damage probability (0.028), industrial value (0.026), high-zone probability (0.023), fighter (0.012), **AD (0.0074)**, costs (0.0059). Hardening is 0.0003. In all 180,224 samples the saving stays positive (mean $38,312M, 5th percentile $10,445M).
- **Equal ±20% ranges:** war 0.486, very-high zone 0.122, industrial value 0.114, high zone 0.102, fighter 0.053, costs 0.045, **AD 0.033**, tank 0.011, hardening 0.001. Sum of S1 ≈ 0.99, so the model is almost additive (very few interactions), as before.

### Discounting (`discount_pv_curve.csv`)

| Discount rate | Old saving (PV) | **New saving (PV)** |
|---|---:|---:|
| 0% | 24,379 | **28,160** |
| 3.5% (Green Book) | 22,369 | **26,382** |
| 7% | 20,619 | **24,826** |
| 10% | 19,294 | **23,641** |

The new portfolio pays at every rate, and its saving stays at **35.5% of the do-nothing PV at every rate**. Why? Everything is bought in 2027 on instalments, so spend is a flat $2,490M a year. The protection also works from 2027 onwards, so the loss avoided is spread over the same five years. Discounting shrinks costs and benefits by almost the same factor. (The benefit–cost ratio even rises slightly, 3.262 → 3.277 at 10%. The pooled war probability is a little higher early on (0.224 in 2027, 0.200 in 2031), so the loss avoided is slightly front-loaded while spend is flat, and later amounts are discounted more.) The instalment break-even rates are unchanged (5.0% for a 2027 purchase): above 5% a year, paying in instalments is cheaper in PV than paying cash.

### Break-evens (`summary.json → breakeven_*`)

- **Effectiveness:** every protective effect would have to be scaled down to **27.5%** of its case value before the portfolio stops paying. That means AD 0.110 instead of 0.40, fighter 0.138 instead of 0.50, tank 0.096 instead of 0.35, radar bonus 0.028 instead of 0.10, hardening 0.138 instead of 0.50.
- **War probability:** the portfolio pays as long as the war-probability path is at least **0.307×** the pooled path. That is a cumulative five-year probability of 0.325, or about 6.5% a year on average. The Public's forecast (0.16× pooled) is below this; every other stakeholder's forecast is above it. This agrees with the Monte Carlo refresh, where doing nothing beats the portfolio on the mean only under The Public's forecast.
- **Costs:** all costs would have to rise **3.26-fold** before the portfolio stops paying. No single effectiveness or threat parameter can reach break-even on its own within its feasible range.

### What was not rerun

The **re-optimised** tornado and the discount **re-optimisation** were not rerun. Before, they re-ran the greedy heuristic under perturbed inputs. Greedy is not optimal even at the case values (the MILP beats it by $3.8bn), so a greedy re-run is no longer a fair "best portfolio under these inputs". Finding the optimal portfolio under perturbed parameters needs **MILP re-solves** (Workstream A). Every figure above holds the MILP portfolio fixed, so it answers "how robust is *this* portfolio?" and not "would a different portfolio then be optimal?".

---

## 1. The question

The recommended portfolio (fighter squadron, drone factory and 55 drones, six tank companies, two radars, diplomacy in 2028, 2030 and 2031) costs **$54,988.55M** in total (spend plus expected loss) against **$79,367.5M** for doing nothing on the pooled forecast. That is a saving of **$24,378.95M (30.7%)**.

That figure depends on numbers the case simply gives us: how well each system protects, the damage probability in each threat zone, region values, costs and the war-probability path. None of these is known exactly in reality. Sensitivity analysis asks two questions:

1. **Which inputs matter?** If an input changes, how much does the saving change?
2. **Is the conclusion fragile?** How wrong would an input have to be before the portfolio stops beating doing nothing?

The output studied throughout is

$$ S(\theta) \;=\; \underbrace{EL_{\text{do nothing}}(\theta)}_{\text{baseline loss}} \;-\; \big[\text{Spend}(\theta) + EL_{\text{portfolio}}(\theta)\big], $$

where θ is the vector of inputs. Unless stated otherwise, the portfolio is **held fixed** at the recommendation.

## 2. How the model was perturbed without touching the engine

The engine (`src/model/ewc26_stage4.py`) hard-codes the effectiveness values inside `evaluate()`. The engine was not edited. Instead:

* `wrapper.evaluate_params(pkg, p, G, P)` recomputes `evaluate()`'s loss loop step for step, with every case parameter read from a dict `P`. Cash flows are **not** re-implemented. They come from the engine's own `evaluate()` and are only scaled (cost scale) or discounted.
* **Proof of equivalence** (tests `test_wrapper_equals_evaluate_*`): at the default parameters the wrapper equals `evaluate()` with a difference of $0.00M on the recommended portfolio ($54,988.55M) and on do-nothing ($79,367.5M). The same holds on 12 random portfolios that use every measure type (WMP, hardening, AD, drones, runway conversion, financing), each under three forecasts. The tolerance is $0.01M.
* **Re-optimisation:** `greedy()` looks up `evaluate` as a module global. `wrapper.engine_evaluate_patched(P)` swaps it for the wrapper inside a `with` block and always restores it afterwards (tested). This means the engine's own greedy runs under perturbed parameters. Threat and value perturbations are also written into a copy of the grid `G`, so `candidates()` ranks placements with the perturbed values. At default parameters the patched greedy reproduces the recommendation exactly (tested).
* **Fast path for sampling:** with the portfolio fixed, every in-country cell in every year belongs to one of only **233 protection classes**: (year, threat zone, value tier, active aerial systems, radar, tank, hardened). Expected loss is a sum over classes, so 180,000 parameter vectors can be evaluated as array operations in about 10 s (`fast.py`). It matches the wrapper to $0.01M at 25 random parameter vectors (test).

**Parameter convention.** Every protective effect is perturbed as a *reduction*: AD 0.40, fighter 0.50, drone 0.30, radar +0.10, tank 0.35 (that is, ×0.65), hardening 0.50, diplomacy 0.15 (×0.85). "−20%" for the tank therefore means a reduction of 0.28 (factor 0.72), not a factor of 0.52. Probabilities and reductions are clipped to [0, 1]. Value tiers are the case values ($50M mountain … $3,300M capital).

---

## 3. Local sensitivity: the one-at-a-time tornado

### What it is

Start from the case values θ₀, change **one** input by a fixed amount (here ±20%) with all others held at the case values, and record the change in S. A *tornado chart* sorts the inputs by the size of the swing. This is a finite-difference version of the partial derivative ∂S/∂θᵢ at θ₀. The dimensionless form is the **elasticity**

$$ \varepsilon_i = \frac{\Delta S / S_0}{\Delta\theta_i/\theta_{i,0}}, $$

the percentage change in the saving per percentage change in the input.

### Results (`tornado_fixed_portfolio.csv`, `tornado.png`)

| Rank | Input (case value) | Saving at −20% | Saving at +20% | Swing | Elasticity |
|---|---|---|---|---|---|
| 1 | War-probability path (scale) | $17,303M | $31,455M | $14,152M | 1.45 |
| 1= | All region values (scale) | $17,303M | $31,455M | $14,152M | 1.45 |
| 3 | Damage probability, High zone (0.40) | $21,010M | $27,748M | $6,738M | 0.69 |
| 4 | Damage probability, Very High zone (0.80) | $21,021M | $27,737M | $6,716M | 0.69 |
| 5 | Industrial value tier ($2,300M) | $21,145M | $27,613M | $6,468M | 0.66 |
| 6 | Fighter reduction (0.50) | $21,550M | $27,208M | $5,659M | 0.58 |
| 7 | All costs (scale) | $26,579M | $22,179M | $4,400M | −0.45 |
| 8 | Capital value tier ($3,300M) | $22,720M | $26,038M | $3,317M | 0.34 |
| 9 | Drone reduction (0.30) | $23,308M | $25,450M | $2,142M | 0.22 |
| 10 | Tank reduction (0.35) | $23,451M | $25,307M | $1,856M | 0.19 |
| 12 | Diplomacy reduction (0.15) | $23,577M | $25,180M | $1,603M | 0.16 |
| 15 | Radar bonus (0.10) | $24,075M | $24,683M | $608M | 0.06 |

AD battery, hardening and WMP have **zero** effect on the fixed portfolio because it contains none of them.

**Why the war scale and the value scale have an elasticity of 1.45, not 1.** Both multiply *every* loss by the same factor k, so S(k) = k·(B − L) − Spend. Here B − L = $79,367.5M − $43,988.55M = $35,379M is the loss avoided. A 1% rise in k raises S by $354M, which is 1.45% of S₀ = $24,379M. Costs do not scale with k, which makes the saving *more* than proportionally sensitive (gearing). The two inputs have identical effects, so only one of them (the war scale) is used in the global analysis.

**Why High and Very High zones dominate the threat inputs.** The fighter's 10×10 coverage and the drones sit on the capital, industrial and city regions, which lie mostly in High (0.40) and Very High (0.80) zones. Very Low, Low and Medium zones change the saving by less than $350M because little protected value sits there.

### Re-optimised tornado (`tornado_reoptimised.csv`)

For the top four drivers (value scale skipped as a duplicate of the war scale) plus the most influential effectiveness input (fighter), the engine's `greedy(..., cap=2500)` was re-run at −20% and +20%:

| Input | Side | Saving, portfolio fixed | Saving, greedy re-optimised | Re-opt − fixed |
|---|---|---|---|---|
| War scale | 0.8 | $17,303M | $17,440M | +$137M |
| War scale | 1.2 | $31,455M | $28,466M | **−$2,989M** |
| High-zone damage prob. | 0.32 | $21,010M | $21,086M | +$76M |
| High-zone damage prob. | 0.48 | $27,748M | $25,333M | **−$2,415M** |
| Very-High-zone damage prob. | 0.64 | $21,021M | $21,157M | +$136M |
| Very-High-zone damage prob. | 0.96 | $27,737M | $24,600M | **−$3,136M** |
| Industrial value tier | 0.8 | $21,145M | $21,257M | +$113M |
| Industrial value tier | 1.2 | $27,613M | $27,615M | +$1M |
| Fighter reduction | 0.40 | $21,550M | $19,030M | **−$2,519M** |
| Fighter reduction | 0.60 | $27,208M | $27,370M | +$161M |

Two lessons:

1. **Re-optimising gains little** (+$1M to +$161M where it helps). The recommendation sits close to the best that greedy can find across this range, so it is *robust in composition*.
2. **Greedy can do worse than the old portfolio.** In four cases greedy picks the Western Mountain Pass early (it becomes the best single step when threats are higher). Its $1,100M a year then crowds the tanks and radars out under the $2,500M cap, and the result is $2.4–3.1bn *worse* than simply keeping the recommended portfolio. This is the classic weakness of greedy algorithms: a locally best first step can block a better combination. The column `best_known_saving_M` therefore reports max(fixed, re-optimised). It also strongly supports Workstream A (exact MILP): a provable optimum would remove this artefact.

---

## 4. Why one-at-a-time misses interactions

OAT measures ∂S/∂θᵢ at one point. That is a complete description only if S is **additive**, i.e. S(θ) = f₁(θ₁) + f₂(θ₂) + …. In this model it is not:

$$ EL_{\text{portfolio}} = \sum_t p_t\,k_{\text{war}}\,d_t \sum_i V_i\,q_{z(i)}\,(1-a_i)(1-\tau_i)\cdots $$

is a **product** of inputs. The effect of the fighter's effectiveness on the saving is proportional to the war scale and to the damage probabilities: ∂S/∂a_fighter = k_war × (value it protects × q). If war is twice as likely, better fighters are worth twice as much. OAT holds k_war at 1 and so never sees this. Further, `max()` over aerial systems makes S non-smooth (a drone under the fighter's umbrella adds nothing until the fighter's reduction falls below the drone's).

OAT also uses an arbitrary, equal ±20% for every input, although we may be far less sure of the war path than of a tank's reduction. A global method fixes both problems: it varies **all inputs at once over plausible ranges** and splits the resulting uncertainty in S among them.

## 5. Global sensitivity: Sobol indices as variance decomposition

### From first principles

Treat the inputs as independent random variables θ₁…θ_k (here uniform on stated ranges), so the saving Y = S(θ) is random too. Its variance Var(Y) measures how uncertain the conclusion is. Ask: *if I learned θᵢ exactly, how much of that variance would disappear on average?*

* Fix θᵢ = x. The average output is E[Y | θᵢ = x]. How much that average moves as x varies is Var_{θᵢ}(E[Y | θᵢ]): the variance explained by θᵢ **alone**.
* **First-order index:** S₁,ᵢ = Var(E[Y|θᵢ]) / Var(Y). If Y were additive, the S₁ values would sum to 1.
* **Total-order index:** S_T,ᵢ = E[Var(Y | θ₋ᵢ)] / Var(Y), the share of variance that remains when *everything except* θᵢ is known. It includes θᵢ's interactions with every other input.
* S_T,ᵢ − S₁,ᵢ is the part of θᵢ's influence that comes only through interactions. Σ S₁ < 1 signals interactions. An input with S_T ≈ 0 can be fixed at any value in its range without changing the conclusion.

This rests on the **Hoeffding–Sobol decomposition**: any square-integrable function of independent inputs can be written uniquely as Y = f₀ + Σ fᵢ(θᵢ) + Σ fᵢⱼ(θᵢ,θⱼ) + … with orthogonal terms. Variance then splits exactly as Var(Y) = Σ Vᵢ + Σ Vᵢⱼ + …, in the same way that Pythagoras splits the squared length of a vector into perpendicular components.

**Estimation.** SALib's Saltelli scheme draws two N×k quasi-random (scrambled Sobol') matrices A and B and builds k hybrids A_B⁽ⁱ⁾ (A with column i taken from B). That needs N(k+2) model runs. S₁ uses the Saltelli (2010) estimator, S_T uses Jansen's estimator, and the 95% confidence intervals come from 1,000 bootstrap resamples. Here N = 8,192 and k = 20, giving 180,224 runs.

### Ranges used (independent uniform; `summary.json → sobol.main.stats.ranges`)

| Inputs | Range |
|---|---|
| Fighter, drone, radar, tank, diplomacy reductions | case value ±20% |
| Damage probability by zone (5) | case value ±20% (Very High: 0.64–0.96) |
| Value tiers (8) | case value ±20% |
| All costs (scale) | 0.8–1.2 |
| War-probability path (scale) | **0.5–2.0×** |

Excluded: AD, hardening and WMP (no effect on the fixed portfolio), and the global value scale (exactly confounded with the war scale; the eight tiers cover it).

### Results (`sobol_main.csv`, `sobol.png`)

| Input | S₁ (95% CI) | S_T (95% CI) |
|---|---|---|
| War-probability scale (0.5–2×) | 0.889 ± 0.024 | 0.899 ± 0.022 |
| Damage prob., High zone | 0.023 ± 0.005 | 0.025 ± 0.001 |
| Damage prob., Very High zone | 0.022 ± 0.005 | 0.025 ± 0.001 |
| Industrial value tier | 0.021 ± 0.005 | 0.023 ± 0.001 |
| Fighter reduction | 0.016 ± 0.004 | 0.018 ± 0.001 |
| Capital value tier | 0.005 ± 0.002 | 0.006 ± 0.000 |
| All costs | 0.006 ± 0.002 | 0.006 ± 0.000 |
| Drone reduction | 0.003 ± 0.002 | 0.003 ± 0.000 |
| everything else | < 0.002 each | < 0.002 each |

ΣS₁ = 0.990 and ΣS_T = 1.012, so interactions account for about 1–2% of the variance. The model is *nearly* additive over these ranges. The interactions that do exist are the products described in Section 4 (for example war × threat probability). Over these ranges the saving has mean $33,224M, standard deviation $16,261M and a 5th–95th percentile range of $8,932M–$60,270M. **One** of the 180,224 samples had a negative saving. This is a spread under *assumed* uniform ranges, not a probability forecast.

**Convergence** (`sobol_convergence.csv`): at N = 512, 2,048 and 8,192, the indices are stable to the third decimal (for example war S_T = 0.899, 0.900, 0.899) and the confidence intervals halve as N quadruples (∝ 1/√N), as expected.

### Sobol indices depend on the ranges you choose

The war scale dominates partly because its range (0.5–2×, a factor of 4) is far wider than the ±20% given to everything else. That width is deliberate: the five stakeholder forecasts span 0.16× to 2.36× the pooled path. A second run gives **every** input ±20% (war 0.8–1.2×, `sobol_equal_ranges.csv`). The war scale's S_T falls to 0.489, and the ranking of the rest matches the tornado: High zone 0.112, Very High zone 0.112, industrial tier 0.104, fighter 0.079, costs 0.047, capital tier 0.027. The honest summary: **per unit of relative uncertainty, threat-zone probabilities, industrial and capital values and fighter effectiveness are the next drivers after the war path. Given how widely forecasters actually disagree, the war path dominates everything.**

---

## 6. Discounting and present value

### First principles

$1 today is worth more than $1 in five years: it could be invested, people prefer consumption sooner, and the future is uncertain. A **discount rate** r converts a flow X_t in year t to its **present value**

$$ PV = \sum_t \frac{X_t}{(1+r)^t}. $$

At r = 3.5%, $1 in 2031 (t = 4) is worth 1/1.035⁴ = $0.87 today. The UK Treasury's *Green Book* uses 3.5% for public projects. 7% is a common high-rate check.

### Why the case ignores it, and how it was added here

The case states costs and losses year by year and adds them up undiscounted. Over five years at modest rates the effect is second-order, and it keeps the competition arithmetic simple. Adding discounting is **an interpretation**, not a case rule. The same factor (1+r)⁻ᵗ, with t = 0 for 2027, was applied to *both* cash costs and expected losses in each year. Losses are linear in p_t, so discounting losses is the same as discounting the probability path. The annual cash cap still applies to **nominal** cash, because that is the budget rule.

### Results (`discount_pv_curve.csv`, `discounting.png`)

| Rate | PV do-nothing | PV portfolio total | PV saving | Saving / do-nothing |
|---|---|---|---|---|
| 0% | $79,367.5M | $54,988.5M | **$24,379.0M** | 30.7% |
| 3.5% | $74,302.9M | $51,933.7M | **$22,369.3M** | 30.1% |
| 7% | $69,870.0M | $49,250.5M | **$20,619.5M** | 29.5% |
| 10% | $66,496.5M | $47,202.1M | **$19,294.4M** | 29.0% |

**The portfolio beats doing nothing at every rate from 0% to 10%.** No break-even discount rate exists even up to 100%. The saving shrinks because the portfolio's benefits are spread over later years, while about $2,486M of its spending falls in 2027. The relative saving barely changes (30.7% → 29.0%).

### Does the ranking of measures change? (`discount_reoptimised_*.csv`)

* **3.5%:** greedy picks the *same 13 measures with the same years and financing*. Only the order changes: the 2031 diplomacy and the P11:Q12 tank swap places (steps 10 and 11). The recommendation is unchanged.
* **7%:** the portfolio changes. Greedy switches almost everything to **instalments**, brings purchases forward to 2027, adds diplomacy in 2027 and an AD battery (E10:G12), and drops the second radar and two tanks (12 measures). The reason is a computable threshold (`summary.json → instalment_breakeven_rates`). Instalments cost 10% extra but spread payments to 2031. For a 2027 purchase (5 payments), instalments become PV-cheaper than cash above **r = 5.0%**. For a 2028 purchase (4 payments) the threshold is **6.7%**, and for 2029 it is **10.4%**.

**An important by-product.** Scored on the case's own *undiscounted* objective by the unmodified engine, the 7% portfolio costs **$53,395.6M** in total, against $54,988.5M for the recommendation. That is $1,592.9M lower (saving $25,971.9M). Its peak annual spend is $2,460M, nothing is paid after 2031, and it does not break the identical-protection rule. Spreading payments lets more protection start in 2027, which is worth more than the 10% instalment fee. The undiscounted greedy never finds this, because one step at a time instalments look like pure extra cost. Combined with Section 3, this shows that **the recommended portfolio is a greedy/local optimum, not a global one**. Workstream A's exact optimiser should confirm this. Siting rules that `run.py` checks outside the engine (radar, factory) were not re-checked for the AD battery placement. It comes from the engine's own candidate list.

---

## 7. Structural break-evens (`summary.json → breakeven_*`, `breakeven_single_parameter.csv`)

S is continuous and monotone in each input studied here, so the value where S = 0 can be found by bracketing plus Brent's method (`scipy.optimize.brentq`).

* **Effectiveness:** scale every protective effect (aerial, radar, tank, hardening, diplomacy, WMP) by one multiplier m. The portfolio stops beating doing nothing at **m = 0.277**. Every system would need to deliver under 28% of its case effectiveness: the fighter 0.139 instead of 0.50, drones 0.083, tanks 0.097, diplomacy 0.042. At m = 0 the saving is −$11,000M (the spend, wasted). The saving rises strictly with m (tested).
* **No single effectiveness input can flip the result on its own.** Even with the fighter at zero effectiveness the saving is still $10,232M. The same holds for every threat probability across [0, 1] and every value tier across 0–10× its case value.
* **War probability:** S(k) = k(B − L) − Spend, so k* = Spend/(B − L) = 11,000 / 35,379 = **0.311** (numeric and analytic agree to 1e-8). That is a cumulative five-year war probability of 0.330 (mean annual 6.6%) instead of the pooled 1.06 (21.2%). As scale-equivalents of the pooled path, the forecasts are: Defence Industry Executive 2.36, Intelligence Director 1.05, The General 0.84, Minister of Finance 0.59 and **The Public 0.16**. Only The Public is below 0.311, which matches the existing robustness finding that the portfolio loses money under The Public's forecast. (The scale-equivalent uses the five-year total of each path. Because the yearly shape differs, it is a close guide, not an exact re-evaluation.)
* **Costs:** all costs would need to rise **3.22×** before the portfolio stopped paying. This number equals the benefit–cost ratio (B − L)/Spend = 3.216.
* **Value scale:** 0.311, identical to the war scale for the reason given in Section 3.

---

## 8. Common misconceptions

1. **"The biggest tornado bar is the most important input."** Only for the ±20% that was assumed. If one input is known to ±5% and another to ±100%, equal-width bars mislead. Section 5 shows the ranking changes when ranges change.
2. **"OAT is fine because the model is simple."** Products of inputs create interactions. Here they are small (1–2% of variance), but you only know that *after* running a global method.
3. **"S₁ values should add to 1."** Only for additive models. The gap ΣS_T − ΣS₁ measures interaction.
4. **"A Sobol index is a probability, or the share of the *saving* caused by the input."** It is a share of the **variance** of the output, under *chosen* input distributions. Change the distributions and the indices change.
5. **"Sensitivity analysis says how likely the portfolio is to fail."** It does not. The spread of S under uniform ranges is an exploration, not a forecast. Probabilities need justified input distributions (Workstream C).
6. **"Re-optimising always helps."** For an exact optimiser it would never hurt. A greedy heuristic can do worse than the old answer (Section 3).
7. **"Discounting makes long-lived protection worse."** Here it lowers costs *and* benefits. The saving falls only modestly, and the ratio of benefits to costs barely moves.
8. **"Value scale and war scale are separate risks."** In this model they enter only as a product, so they are indistinguishable. Treating them as independent inputs double-counts one effect.

## 9. Limitations

* **Ranges are assumptions.** ±20% is a convention, not evidence. The war range 0.5–2× is motivated by the spread of forecasters but is still a choice. Inputs are treated as independent uniforms. In reality, for example, threat levels and war probability are probably correlated.
* **The fixed-portfolio saving understates flexibility.** A real planner would re-optimise. That was done only for five inputs (10 greedy runs), and greedy itself is not optimal.
* **Global scales only for war and costs.** The war path is scaled as a whole, so its *shape* over time is not varied (Workstream B studies the forecasts). Costs are scaled together, not item by item.
* **Placement is not perturbed.** The class structure (which regions each system covers) is fixed. Perturbing V and Q re-ranks candidates only in the re-optimised runs.
* **Discounting is an interpretation.** The same rate is used for costs and losses, with the start-of-year convention (t = 0 in 2027). The cap is on nominal cash. Healthcare opportunity cost and the oil contract are not modelled (as in the engine).
* **Clipping.** Probabilities are clipped at 1. This never binds in the ranges used here (maximum pooled annual probability 0.224 × 2 = 0.448).

## 10. Open questions for other workstreams

* **A (MILP):** confirm whether the global optimum beats $54,988.55M. A cap-feasible engine-scored portfolio at $53,395.6M exists (Section 6), and greedy's WMP crowding (Section 3) shows the heuristic's weakness.
* **B/C:** replace the uniform war scale with the forecast distribution, and propagate the threat-probability and effectiveness uncertainty jointly with it.
