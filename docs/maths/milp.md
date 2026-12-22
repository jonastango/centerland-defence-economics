# Workstream A: exact optimisation with a mixed-integer linear program (MILP)

**Question:** is the recommended portfolio ($54,988.55M total five-year risk-adjusted cost, found by greedy search plus local search) the best one possible, or can we do better? If we do better, how do we *know* there is nothing better still?

**Short answer:** within the model's own rules, the greedy portfolio is **not** optimal. A MILP solved with HiGHS finds a portfolio costing **$51,207.71M**, which is **$3,780.84M cheaper**. The solver also **proves** that no portfolio in the full choice set (every feasible window of every system) costs less: the optimality gap is **0**. Every number below comes from `results/milp/`.

Code: `src/analysis/milp/`. Tests: `tests/test_milp.py`. Reproduce: see the end of this document.

---

## 1. The problem in one paragraph

We choose which protective measures to buy (AD batteries, a fighter squadron, tank companies, radars, site hardening, a drone factory and drones, the Western Mountain Pass, diplomacy), where to place them on the 32 × 16 grid, in which year, and whether to pay cash or by instalments. The aim is to minimise

$$\text{total cost} = \underbrace{\sum_t \text{cash}_t}_{\text{spend}} + \underbrace{\sum_t p_t\, d_t\, w_t \sum_i V_i\, q_i\, (\text{residual factor})_{i,t}}_{\text{expected loss}}$$

subject to cash in each year being at most $2,500M. Here $p_t$ is the pooled war probability, $d_t = 0.85$ in years with diplomacy (otherwise 1), $w_t$ is the WMP factor, and the residual factor of a region combines the strongest aerial system (not a product of them), the tank, and hardening. The audited engine function `evaluate()` computes this exactly for any given portfolio. The difficulty is choosing the portfolio, because there are astronomically many possible ones.

## 2. What is a MILP?

A **linear program (LP)** minimises a linear function $c^\top x$ subject to linear constraints $Ax \le b$, where $x$ is a vector of real numbers. The feasible region is a convex polyhedron and the optimum lies at a vertex. LPs with tens of thousands of variables are solved in seconds (simplex or interior-point methods).

A **mixed-integer linear program** adds the condition that some variables must be integers, here **binaries** in $\{0, 1\}$, meaning "buy this, or don't". This one condition makes the problem much harder: the feasible set is no longer convex, and in the worst case the time grows exponentially.

**Branch and bound** is how solvers handle this:

1. **Relax**: drop the integrality condition, so that $x_j \in [0,1]$, and solve the LP. Because the relaxation allows *more* solutions, its optimum is a **lower bound** on the true optimum. Buying "0.4 of a radar" is not allowed in reality, but it gives a valid floor.
2. **Branch**: pick a fractional variable, say $x_j = 0.4$, and split into two sub-problems, one with $x_j = 0$ and one with $x_j = 1$. Every real solution is in one of them.
3. **Bound**: every integer solution found is an **upper bound** (the *incumbent*). Any sub-problem whose LP bound is already worse than the incumbent can be discarded without exploring it, because nothing inside it can beat what we already have.
4. **Cuts and heuristics** tighten the LP and find good incumbents early.

At any moment the solver holds an incumbent $z^{\text{inc}}$ (a real, feasible portfolio) and a global lower bound $z^{\text{LB}}$ (the smallest LP bound over all unexplored sub-problems). The **optimality gap** is

$$\text{gap} = z^{\text{inc}} - z^{\text{LB}} \quad\text{(or relative: } (z^{\text{inc}} - z^{\text{LB}})/z^{\text{inc}}\text{)}.$$

## 3. What the gap certifies (and what it does not)

- **It certifies:** no feasible portfolio *in the modelled choice set* can cost less than $z^{\text{LB}}$. A gap of 0 means the incumbent is **globally optimal** for that model. A gap of $3.58M means the true optimum lies within $3.58M below the incumbent. This is a mathematical proof, not a statistical statement. Its only caveat is floating-point arithmetic inside the solver (HiGHS works to tolerances of roughly $10^{-6}$ to $10^{-9}$; the incumbents were re-checked exactly with the engine).
- **It does not certify:** that the model is right. Optimality is relative to (a) the choice set (which placements, years and financings are allowed), (b) the pooled forecast, and (c) the engine's rules and the atlas. A different forecast gives a different optimum (see §8).
- **Misconception:** "greedy found a local optimum, so it is probably close to the global one." A local optimum only means that no *single* move (add, drop, swap or retime one item) helps. Here the global optimum differs from greedy in almost every line (§7).

## 4. Why greedy can be suboptimal

Greedy adds, at each step, the single item with the largest immediate fall in cost. It never revisits early choices. Two features of this problem defeat it.

1. **Budget coupling (a knapsack effect).** The cap is shared. A toy example: with a budget of 10, item A costs 6 and saves 7, while items B and C cost 5 each and save 5 each. Greedy takes A first (largest saving), and then neither B nor C fits: total saving 7. The optimum is B + C: total saving 10. In our problem, the first greedy step buys the fighter **for cash in 2027** ($1,500M + $300M operating cost = $1,800M of the $2,500M cap). The MILP buys the same fighter **by instalments** ($1,500M × 1.10 / 5 = $330M a year + $300M operating cost), which leaves room for many other systems to start protecting in 2027 too. *Interpretation:* instalments cost 10% extra but buy protection for all five years, and greedy, judging one item at a time, does not see that benefit.
2. **Moves that only pay off together.** Switching the fighter to instalments *alone* costs $150M more and saves nothing, so local search rejects it. It only pays when, at the same moment, the freed 2027 cash is spent on several AD batteries and tanks. Local search tests one change at a time, so it cannot find this multi-step improvement. A MILP considers all combinations at once, implicitly through the bounds.

## 5. The formulation

### 5.1 Decisions (all binary)

| Variable | Meaning |
|---|---|
| $b_{k,j,y,f}$ | item $j$ of kind $k$ (AD, fighter, tank, radar, hardening, drone) bought in year $y$ with financing $f$ (cash or instalments) |
| $\text{fac}_{y,f}$ | drone factory bought in $y \in \{2027, 2028, 2029\}$, at most one |
| $\text{wmp}_{s,f}$ | WMP started in $s \in \{2027, 2028, 2029\}$, either 3 × $1,100M or cash, at most one |
| $\text{dip}_t$ | diplomacy funded in year $t$ |

Cash per year for each binary comes from the engine's own `catalogue_cash` and `wmp_payments`, so instalment fees and operating costs are exactly the engine's. The cap is $\sum (\text{cash coefficient}) \times (\text{binary}) \le 2500$ for each year.

**Siting rules** (all taken from engine helpers, never re-written): AD 3 × 3 with its centre in-country; fighter 10 × 10 with the Capital Airport runway in its central 4 × 4 (`fighter_capital_ok`, 8 windows); tanks 2 × 2 with no mountain or river cell; radar 7 × 7 centred on a mountainous cell; drones and hardening on single cells.

**Identical protection does not stack** (`identical_overlap`): for every grid cell and every kind, $\sum_{j \ni \text{cell}} \sum_{y,f} b_{k,j,y,f} \le 1$.

**Drones:** a drone bought in year $y$ needs a factory bought in a year $\le y - 2$ (main reading, tier 2). In tier 1, exactly as in `add_best_drones`, drones are bought in the factory's year + 2 for cash. A drone protects in year $t$ only if it has been bought and the factory is operational: $D_{i,t} \le \sum_{y \le t} b_{\text{drone},i,y,f}$ and $D_{i,t} \le \sum_{y+2 \le t} \text{fac}_y$.

### 5.2 Linearising the `max()` of aerial systems: protection states

For each in-country cell $i$ with $V_i q_i > 0$ and each year $t$, list the possible **protection states**

$$\sigma = (e, \text{tank}, \text{hard}),\qquad e \in \{0, 0.3, 0.4, 0.5, 0.6\},\ \text{tank} \in \{0,1\},\ \text{hard} \in \{0,1\}.$$

The aerial levels are: drone 0.3; AD 0.4, or drone with radar 0.4; fighter 0.5, or AD with radar 0.5; fighter with radar 0.6. Each state has a **constant** residual exposure

$$c_{i\sigma} = V_i q_i (1-e)\,(0.65)^{\text{tank}}\,(0.5)^{\text{hard}}.$$

Weights $x_{i,t,\sigma} \ge 0$ with $\sum_\sigma x_{i,t,\sigma} = 1$ choose the state, and the cell's exposure is $\sum_\sigma c_{i\sigma} x_{i,t,\sigma}$, which is **linear**. The placements limit which states are allowed:

$$\sum_{\sigma: e \ge 0.3} x \le D + A + F,\quad \sum_{\sigma: e\ge 0.4} x \le A + F + DR,\quad \sum_{\sigma: e \ge 0.5} x \le F + AR,\quad \sum_{\sigma: e = 0.6} x \le FR,$$
$$\sum_{\sigma:\text{tank}} x \le T,\qquad \sum_{\sigma:\text{hard}} x \le H,$$

where $A, F, T, H, R$ are the sums of active (already bought) binaries that cover the cell. "With radar" terms are products of two 0/1 quantities, written as $DR \le D,\ DR \le R$ (and similarly $AR$, $FR$).

**Why this is exact.** We are *minimising*, and $c_{i\sigma}$ falls as protection rises. With the placements fixed at 0/1, each constraint either forces some states to weight 0 or does nothing. So the optimum puts all the weight on the single best allowed state. That state has the strongest aerial level available (the engine's `np.maximum`), then the tank factor (only on non-mountain, non-river cells), then hardening. The max has become a choice of the best allowed state, which a minimiser makes automatically. The product terms only need upper bounds ($DR \le D$, $DR \le R$) because the minimiser always pushes $DR$ as high as allowed.

**Misconception:** "aerial systems multiply, like tank × hardening." They do not. Only the strongest counts (case p.29). A fighter (50%) plus an overlapping AD (40%) gives 50%, not $1 - 0.5 \times 0.6 = 70\%$. `test_aerial_max_not_product` checks that the MILP reproduces this.

### 5.3 WMP factor: one of four options multiplying a whole year

The WMP factor $w_t$ depends on the start year ($s \in$ {none, 2027, 2028, 2029}). Write $u_s = 1$ for the chosen option. Split the year's exposure into four non-negative parts:

$$E_t = \sum_s E_{t,s},\qquad E_{t,s} \le U u_s,\qquad Y_t = \sum_s w(t,s)\, E_{t,s},$$

with $U = \sum_i V_i q_i = \$74{,}875\text{M}$ (the largest exposure possible). If $u_s = 1$, only $E_{t,s}$ can be non-zero, so $Y_t = w(t,s) E_t$ exactly.

### 5.4 Diplomacy: product of a binary and a continuous variable (McCormick)

The year's loss is $p_t\, (0.85\,\text{dip}_t + 1 - \text{dip}_t)\, Y_t = p_t (Y_t - 0.15\, Z_t)$ with $Z_t = \text{dip}_t \cdot Y_t$. The product of a binary $\delta$ and a bounded continuous $Y \in [L, U]$ is linearised exactly by the **McCormick inequalities**:

$$Z \le U\delta,\qquad Z \le Y - L(1-\delta),\qquad Z \ge L\delta,\qquad Z \ge Y - U(1-\delta).$$

Check: if $\delta = 0$, the first and fourth give $0 \le Z \le 0$, so $Z = 0$. If $\delta = 1$, the second and fourth give $Y \le Z \le Y$, so $Z = Y$. With $\delta$ binary the linearisation is exact. It is only "loose" when $\delta$ is fractional, in the LP relaxation (`test_diplomacy_mccormick_exact`).

### 5.5 Strengthening (valid inequalities)

With $L = 0$, the LP relaxation can "buy half a year of diplomacy" ($\delta = 0.51$) and still claim the full 15% saving, because $Z \le U\delta$ barely binds when $U$ is large. We compute valid lower bounds $L_t$ = the smallest $E_t$ (and $Y_t$) over the **LP relaxation**. The relaxation contains every real portfolio, so no real portfolio can do better than $L_t$. We then add $Z_t \le Y_t - L_t(1 - \text{dip}_t)$ and $E_{t,s} \ge L_t u_s$. These remove no real (integer) portfolio, only fractional ones, and they raise the LP bound (`results/milp/lp_relaxation_bounds.json`):

| Choice set | LP bound, plain | LP bound, strengthened | Optimum |
|---|---|---|---|
| Tier 1 | $48,766.96M | $50,811.97M | $52,064.55M |
| Tier 2 | $48,058.59M | $50,001.81M | $51,207.71M |

On tier 1 this cut solve time from 228.7 s and 6,452 nodes (`results/milp/untightened/tier1_summary.json`) to 73.2 s and 1,798 nodes, with the same optimum. An unstrengthened tier-2 run was stopped after 234 s with its root gap still at 7.07% (`results/milp/untightened/tier2_highs_killed_partial.log`). The strengthened tier-2 model was then solved to optimality.

## 6. Validation: the MILP agrees with `evaluate()`

The MILP is a re-formulation, so it must be shown to compute the same number as the audited engine.

- **Greedy portfolio:** encoded into each tier's binaries (it is feasible in both tiers), all binaries fixed, the remaining LP solved. MILP objective = **$54,988.55M** in both tiers, equal to `evaluate()` to about $10^{-11}$, with identical annual cash.
- **50 random feasible portfolios + greedy** on the tier-2 model with strengthening (`results/milp/agreement_random_portfolios_tier2.csv`). They mix diplomacy, WMP, factories, up to 55 drones, all kinds and both financings, with engine totals from $54,988.55M to $82,829M. All 51 are LP-optimal. **Largest |MILP − engine| = $2.9 × 10⁻¹¹M**, and largest difference in annual cash = $9.1 × 10⁻¹³M.
- **Every MILP solution** is decoded into an engine `pkg` and re-evaluated. Differences: tier 1 $5 × 10⁻¹¹M, tier 2 $3 × 10⁻¹¹M. Each solution was checked against every engine rule (`feasibility` in `results/milp/summary.json`): no identical overlap, cap in every year, no payments after 2031, fighter covers Capital Airport, tanks avoid mountain and river cells, radars centred on mountains, AD centres in-country, drones only with an operational factory, factory and WMP years in range. It was also re-evaluated a second way, with drones merged into one entry as `optimise_stage4.build` does: same total.
- **pytest** (`tests/test_milp.py`, 16 tests): agreement on greedy and random portfolios in tier 1, tier 1 strengthened, tier 2 and the early-drone variant; McCormick exactness; max-not-product; the cap makes an over-budget portfolio infeasible; overlapping tanks are rejected; saved solutions are feasible, keep the cap and match their reported objective.

## 7. Results

### 7.1 Tiers

| Tier | Choice set | Binaries / continuous / constraints | Objective (engine) | Lower bound | Gap | Time (1 thread) |
|---|---|---|---|---|---|---|
| — | greedy + local search (recorded) | — | **$54,988.55M** | — | — | — |
| 1 | exactly the greedy's menu (`candidates()`: top-25 AD, top-4 fighter, top-22 tank, top-6 radar, top-45 hardening, drones on top-80 cells at factory + 2, cash) | 1,277 / 7,395 / 6,990 | **$52,064.55M** | $52,064.55M | **0** | 73.2 s |
| 2 | **all** feasible windows: 310 AD, 8 fighter, 172 tank, 52 radar, hardening and drones on all 307 cells with value; drones in any year ≥ factory + 2, cash or instalments | 10,349 / 24,185 / 20,483 | **$51,207.71M** | $51,207.71M | **0** | 631.3 s |
| 2′ (sensitivity) | as tier 2, but drones may be *bought* before the factory is operational (the engine allows it; protection still starts at factory + 2) | 11,577 / 24,185 / 18,948 | $51,142.40M | $51,138.82M | $3.58M (0.007%) | 1,200 s (time limit) |

**Main result:** tier 2 is solved to proven optimality. Within the model, the cheapest portfolio costs **$51,207.71M** = spend $12,450M + expected loss $38,757.71M. That is **$3,780.84M (6.9%) below the recorded portfolio**, and $28,159.79M below doing nothing ($24,378.95M for greedy). Even restricted to the greedy's own menu (tier 1), the optimum is $2,924.00M cheaper. So most of the improvement comes from *combining* the same candidates better, not from new sites.

Tier 2′ is reported for transparency only. It is $65M cheaper than tier 2, but only because it buys 16 drones in 2027–2028, before the factory can produce any. The engine does not forbid this, but a sensible reading of the case does (the brief says drones are available from factory + 2). *Interpretation:* this is an engine permissiveness, not a recommendation.

### 7.2 The optimal portfolio (tier 2) versus greedy

`results/milp/tier2_solution.csv`, `results/milp/portfolio_differences.csv`:

| | Greedy (recorded) | MILP tier 2 (optimal) |
|---|---|---|
| Fighter Q3:Z12 | 2027 cash | 2027 instalments |
| AD batteries | none | 6 (E10:G12, G14:I16, L2:N4, M8:O10, J8:L10, AA2:AC4), all 2027 instalments |
| Tank companies | 6 (2027–2029, mixed) | 7, all 2027 instalments (F10:G11 is the only line identical in both) |
| Radars | M2:S8 2028, E10:K16 2029, cash | the same two sites, both 2027 instalments |
| Hardening | none | A9, A10, P11 (2027 instalments) |
| Drone factory + drones | factory 2027 + 55 drones | none |
| Diplomacy | 2028, 2030, 2031 | none |
| Annual spend ($M) | 2486, 2478.5, 2478.5, 1778.5, 1778.5 | 2490 in every year |

*Interpretation:* the optimum front-loads protection. Everything is ordered in 2027 and paid by instalments, so it protects for all five years, and the cap is used almost fully every year. Diplomacy (a one-year 15% cut for $1,000M of that year's cap) and the factory (no protection until 2029) lose out to physical systems that protect from day one.

### 7.3 Robustness across forecasts (not optimised for)

The MILP optimises the **pooled** forecast only. Re-evaluating with the engine (`results/milp/robustness_by_forecast.csv`):

| Forecast | Greedy total | MILP tier 2 total | MILP − greedy |
|---|---|---|---|
| Defence Industry Executive | $116,933.62M | $103,859.69M | −$13,073.93M |
| Intelligence Director | $52,084.76M | $53,035.90M | **+$951.14M** |
| Minister of Finance | $37,595.51M | $35,485.24M | −$2,110.27M |
| The General | $49,792.48M | $44,991.85M | −$4,800.63M |
| The Public | $18,536.38M | $18,665.86M | **+$129.48M** |
| Pooled mean | $54,988.55M | $51,207.71M | −$3,780.84M |

The MILP portfolio is better under three of the five stakeholder forecasts and worse under two (by up to $951M). Under The Public, both portfolios cost more than doing nothing ($12,728.75M). *Interpretation:* "optimal" here means optimal for the pooled forecast. Choosing between portfolios across forecasts is a decision-theory question (Workstream B), not something this proof settles.

## 8. Assumptions and limitations

1. **Choice set.** Tier 2 contains every placement allowed by the engine's siting rules. Hardening and drones on cells with $V q = 0$ are left out: they cost money and cannot reduce loss, so they cannot be in an optimal portfolio. **Runways** (which the engine supports but the greedy menu never used) and factory years 2030–2031 (drones would never become active) are not modelled. WMP cash ($3,000M in one year) is modelled but always breaks the cap.
2. **Engine rules taken as given.** The MILP is proven equal to `evaluate()`, so it inherits every engine convention, for example the strict reading that two units of the same system may not overlap at all, the AD "centre in-country" siting rule, and the undiscounted objective.
3. **Single forecast.** Optimal for the pooled mean of the five forecasts. Other forecasts have other optima (§7.3).
4. **Numerical certificate.** The bound is HiGHS's dual bound with relative gap tolerance $10^{-9}$ and absolute $0.005M. The incumbents are independently exact (engine re-evaluation), while the lower bound relies on the solver's floating-point LP solves.
5. **Restated constants.** Effectiveness (0.40/0.50/0.30, +0.10 radar), tank 0.65, hardening 0.5, diplomacy 0.85 and item prices are local variables inside `evaluate()`, so the MILP restates them. The agreement tests are what guarantee they match.

### Open question (for the project lead)

- In `evaluate()`, a runway's converted region is set to $1,200M **unconditionally**. For a region worth more (for example a $3,300M Capital cell) this *lowers* its value, which seems to conflict with the case's "highest value wins" rule (p.16). Runways are outside this MILP's choice set, so the results above are unaffected. If runways were ever added to an optimiser, this engine behaviour should be checked first.

## 9. Reproduce

```bash
python3 -I src/analysis/milp/run_milp.py tier1                       # ~1-4 min
python3 -I src/analysis/milp/run_milp.py tier2 --time-limit 1200      # ~10 min (warm-started from tier 1)
python3 -I src/analysis/milp/run_milp.py tier2_early_drones --time-limit 1200   # sensitivity, hits time limit
python3 -I src/analysis/milp/run_milp.py agreement --n-random 50      # ~2 min
python3 -I src/analysis/milp/run_milp.py lp_bounds                    # ~1.5 min
python3 -I src/analysis/milp/run_milp.py summary
python3 -m pytest tests/test_milp.py -q                               # ~1 min
```

All solves use HiGHS through PuLP with `threads=1` and `random_seed=0`. Times were measured on a shared 2-core machine and will vary.
