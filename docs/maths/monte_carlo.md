# Workstream C: Monte Carlo risk and tail measures

**Code:** `src/analysis/monte_carlo/` (`simulator.py`, `risk.py`, `run_monte_carlo.py`)
**Tests:** `tests/test_monte_carlo.py` (10 tests)
**Outputs:** `results/monte_carlo/` (`validation.csv`, `risk_measures.csv`, `correlation_sensitivity.csv`, `cvar_comparison.csv`, `mixture_of_stakeholders.csv`, `policies.csv`, `war_years_distribution_pooled.csv`, `total_cost_percentiles_pooled.csv`, `summary.json`, two PNGs)
**Reproduce:** `python3 src/analysis/monte_carlo/run_monte_carlo.py` (1,000,000 paths, seed 20261222; 2.3 min CPU time, 4.6 min wall-clock on the shared 2-core machine)

Every number below is copied from those output files. Money is in $M unless marked $bn.

---

## Refresh for the MILP-optimal portfolio (22 Dec)

**Code:** `src/analysis/monte_carlo/run_monte_carlo_v2.py` (reuses `simulator.py` and `risk.py` unchanged)
**Tests:** `tests/test_monte_carlo_v2.py` (10 tests)
**Outputs:** `results/monte_carlo_v2/` (same files as before plus `hardening_check.json` and `old_vs_new_pooled.csv`)
**Reproduce:** `python3 src/analysis/monte_carlo/run_monte_carlo_v2.py` (**400,000 paths**, seed 20261222; 96 s on the shared 2-core machine)

The sections after this one describe the method and the **old** results, which were computed for the greedy portfolio. They are kept as history (`results/monte_carlo/`). This section gives the new numbers.

### What changed

The recommendation is now the portfolio that the MILP (Workstream A) proved to be the cheapest on the pooled forecast: six AD batteries, one fighter squadron, seven tank companies, two radars and three hardened regions, all bought in 2027 on instalments (spend $12,450M, $2,490M a year). It has **no drone factory and no diplomacy**. Expected total cost is $51,207.71M. The old greedy portfolio ($54,988.55M) is now a benchmark. The policies simulated are: do nothing, the new recommendation (the reference for every comparison), the greedy benchmark, and the three stakeholder greedy portfolios as before (`policies.csv`).

I used 400,000 paths rather than 1,000,000 because the machine was shared with two MILP jobs. That makes the Monte Carlo errors about 1.6 times larger than before (√(10/4) ≈ 1.6). Every comparison below is still many standard errors wide.

### Hardening: does the simulator do exactly what the engine does?

The new portfolio hardens three regions (values $1,600M, $1,600M and $2,300M). The engine (`evaluate()`) uses `V * hard * q` with `hard = 0.5`. It halves the **value lost**, not the probability of damage. The simulator draws "is the region damaged?" with probability `q` and then subtracts `V × damage_factor`, so it should agree. `hardening_check.json` tests this directly:

- the damage probabilities `q` are **identical** with and without the hardening (hardening does not change the chance of being hit);
- a damaged hardened region loses **exactly 0.5 × V** from 2027 onwards, and every other region loses its full V;
- the exact expected loss computed from the simulator's arrays, $38,757.7075M, equals the engine's figure.

The alternative reading (halve the probability, lose the full value) would give the **same mean** and a very slightly larger exact SD ($34,156.40M against $34,129.83M). So this modelling choice barely matters here, but the simulator follows the engine's reading exactly.

### Validation (all six forecasts)

| Forecast | Engine expected loss | Simulated mean | SE | z |
|---|---:|---:|---:|---:|
| Pooled mean | 38,757.71 | 38,804.92 | 53.93 | 0.88 |
| Defence Industry Executive | 91,409.69 | 91,427.23 | 66.12 | 0.27 |
| Intelligence Director | 40,585.90 | 40,603.37 | 52.75 | 0.33 |
| Minister of Finance | 23,035.24 | 23,069.19 | 43.68 | 0.78 |
| The General | 32,541.85 | 32,621.77 | 50.01 | 1.60 |
| The Public | 6,215.86 | 6,223.55 | 23.77 | 0.32 |

(Recommended portfolio, loss only; spend is not random.) Across all 36 policy-forecast pairs, the largest |z| is 1.82. Every engine value lies inside the simulation's 99% confidence interval (`validation.csv`). The simulated SDs agree with the exact analytic SDs to within 0.2%.

### The new risk table (pooled forecast, independent damage, total cost = spend + loss)

| Measure ($M) | Old recommendation (greedy), 1M paths | **New recommendation (MILP)**, 400k paths | Change |
|---|---:|---:|---:|
| Spend | 11,000 | 12,450 | +1,450 |
| Mean total cost | 55,074.85 | **51,254.92** | −3,820 |
| Standard deviation | 41,244 | **34,106** | −7,138 |
| P(zero war years) | 0.340 | 0.304 | −0.037 |
| VaR90 / CVaR90 | 111,700 / 137,071 | **95,550 / 118,382** | −16,150 / −18,688 |
| VaR95 / CVaR95 | 130,600 / 154,886 | **115,700 / 133,216** | −14,900 / −21,670 |
| VaR99 / CVaR99 | 167,550 / 186,449 | **142,500 / 159,380** | −25,050 / −27,069 |
| P(costs more than doing nothing, ex post) | 0.313 | **0.303** | −0.010 |

(Do nothing: mean 79,482, CVaR95 243,336, CVaR99 295,257. The rerun greedy benchmark reproduces the old greedy row to within Monte Carlo error: mean 55,044.13, CVaR95 154,753. Source: `old_vs_new_pooled.csv`.)

**What this means.**

- The mean falls by $3.8bn, which matches the engine's improvement ($54,988.55M → $51,207.71M). The tail falls much more: CVaR95 drops by **$21.7bn** and CVaR99 by **$27.1bn**. The new portfolio is cheaper on average *and* much safer in a bad five years.
- Why? *(Interpretation.)* The old portfolio spent $3,000M on diplomacy, which lowers the **chance** of war in three years but does nothing to the damage once war comes. The new portfolio spends everything on protection that lowers the **damage given war** in every year (AD batteries over the cities, hardening on high-value regions). This is visible in the table. The new portfolio has *fewer* war-free paths (30.4% against 34.0%, because without diplomacy the war probability is the forecast's), but much smaller losses on the paths where war happens. The SD falls from $41.2bn to $34.1bn.
- **"Costs more than doing nothing" now means exactly "no war happened".** P = 0.303, essentially the do-nothing probability of zero damage (0.3037), and the share that costs more *despite* war damage under do nothing is 0.000 (it was 0.010 for the greedy portfolio). Whenever a war actually happens, the new portfolio comes out ahead.
- Expected saving against doing nothing is $28,227M (median $25,400M).

### Correlated damage (sensitivity, not case-given; `correlation_sensitivity.csv`)

| ρ | New: analytic SD | New: CVaR95 | New: CVaR99 | Greedy benchmark: CVaR95 |
|---|---:|---:|---:|---:|
| 0 (case) | 34,130 | 133,216 | 159,380 | 154,753 |
| 0.2 | 39,988 | 156,412 | 198,153 | 176,796 |
| 0.5 | 48,493 | 188,007 | 247,402 | 205,537 |

As before, correlation leaves the mean unchanged (z-scores ≤ 0.88) and makes the tail fatter. The new recommendation keeps its CVaR95 lead over the greedy benchmark at every ρ (about $20bn at ρ = 0.2 and $17.5bn at ρ = 0.5).

### Is the MILP optimum (best on the mean) also best on CVaR95?

**Among the six policies simulated, yes, and clearly.** (`cvar_comparison.csv`)

- **Pooled forecast:** rank 1 on both mean and CVaR95. With common random numbers, the greedy benchmark's CVaR95 is **$21,537M ± 133M** (paired batch SE) higher than the recommendation's. Its mean is $3,789M ± 25M higher.
- **Every stakeholder forecast:** the recommendation has the lowest CVaR95 under all five, even where it is *not* the cheapest on the mean. Under the Intelligence Director's forecast the greedy benchmark is $945M ± 24M cheaper on the mean but $11,953M more expensive on CVaR95. Under The Public's very low forecast, doing nothing (and the Public's own small portfolio) are cheaper on the mean, but the recommendation still has the smallest CVaR95.
- **Correlated damage (ρ = 0.2, 0.5) and the "one stakeholder is right" mixture:** rank 1 on CVaR95 in every case (mixture CVaR95 $159,492M against $184,971M for the greedy benchmark).

**Caution.** Optimising the mean and optimising the tail are **different objectives**. The MILP minimised expected cost and nothing else. That it also wins on CVaR95 here is a finding about *these six portfolios*, not a theorem. A portfolio built specifically to minimise CVaR95 (for example a scenario-based MILP using the Rockafellar–Uryasev linearisation of CVaR) could have an even smaller tail at a slightly higher mean. That was not run here; it is an open question for Workstream A.

### Limitations of the refresh

- 400,000 paths instead of 1,000,000 (standard errors are in every table).
- Only six policies are compared. "CVaR-best" means best among these, not best over all feasible portfolios.
- Same model assumptions as below: independent war years, independent damages given war (ρ = 0 in the case), undiscounted, and the five forecasts treated as given.

---

## 1. Why do this at all?

The main analysis picks the portfolio that minimises **expected** total cost: spend plus expected war damage. Expected value is the right yardstick if you could repeat the five years many times and only cared about the average. Centerland lives through 2027–2031 **once**. A finance minister also wants to know:

- How likely is it that nothing happens and the money looks wasted?
- How bad is a bad outcome, say the worst 1 in 20?
- Does the recommended portfolio make the bad outcomes less bad, or just shift the average?

Monte Carlo answers these by simulating the five years a million times under the case's own probability rules and looking at the whole spread of outcomes, not only the average.

## 2. The probability model, from first principles

### 2.1 Bernoulli trials

A **Bernoulli random variable** $B \sim \text{Bernoulli}(p)$ is 1 with probability $p$ and 0 otherwise. Its mean is $E[B] = p$ and its variance is $\text{Var}(B) = p(1-p)$. A coin flip is the standard example. A sequence of independent Bernoulli trials is a **Bernoulli process**.

The case uses two levels of Bernoulli trials, kept separate exactly as the engine does:

1. **War in year t.** $W_t \sim \text{Bernoulli}(p_t d_t)$, independent across the five years (case p.12). $p_t$ is the forecast's war probability. $d_t = 0.85$ in a year when the policy funds diplomacy and $d_t = 1$ otherwise. This is applied exactly as the engine applies it: diplomacy scales **that year's** war probability by 0.85 (engine line `pt = p[i] * (0.85 if y in dip else 1.0)`).
2. **Damage to region i, given war.** $D_{i,t} \sim \text{Bernoulli}(q_{i,t})$, where $q_{i,t}$ is the region's **residual** damage probability after protection (threat-zone probability × aerial × tank × WMP factors). The simulator takes $q_{i,t}$ straight from `evaluate(pkg, p, G, detail=True)["grids"][t]["q"]`; no case rule is re-implemented.

If a region is damaged it loses $a_{i,t} = V_{i,t} \cdot h_{i,t}$: its value times the damage factor ($h = 0.5$ if hardened, else 1).

**Hardening: amount or probability?** The engine computes $V \cdot h \cdot q$, which has the same *mean* whether hardening halves the probability or the amount. The case's worked example (p.27: "$2,300M damage → $1,150M") halves the **amount**, so that is what the simulator does. Halving the probability would give the same mean but a different spread. The recommended portfolio contains no hardening, so none of its figures depend on this choice. (The Greedy-for-The-General alternative has one hardened region.)

Five-year loss and total cost:

$$L = \sum_{t=1}^{5} W_t \sum_i a_{i,t} D_{i,t}, \qquad \text{Total cost} = \text{Spend} + L .$$

Spend is fixed once the portfolio is chosen; only $L$ is random. The model is undiscounted, like the engine.

### 2.2 The expectation matches the engine exactly

By linearity of expectation and independence of $W_t$ and $D_{i,t}$:

$$E[L] = \sum_t p_t d_t \sum_i a_{i,t} q_{i,t} = \sum_t p_t d_t \sum_i V_i h_i q_{i,t},$$

which is exactly the engine's `total_el`. `policy_arrays()` asserts this year by year (to $10^{-6}$) before any simulation is run.

### 2.3 The exact variance (used to check the simulation)

Write $S_t = \sum_i a_{i,t} D_{i,t}$ (damage if war happens) and $w_t = p_t d_t$. With independent regions, $E[S_t] = \sum a q$ and $\text{Var}(S_t) = \sum a^2 q(1-q)$. The year's loss is $L_t = W_t S_t$, so

$$\text{Var}(L_t) = w_t\,E[S_t^2] - w_t^2\,E[S_t]^2,$$

and because years are independent, $\text{Var}(L) = \sum_t \text{Var}(L_t)$. Similarly $P(\text{no war in five years}) = \prod_t (1 - w_t)$, and the number of war years has a Poisson-binomial distribution (`war_years_distribution_pooled.csv`).

### 2.4 How the simulator works

For each of $N$ simulated five-year paths and each year:

1. draw $U \sim \text{Uniform}(0,1)$: war happens if $U < w_t$;
2. only on war paths, draw one standard normal $E_i$ per region: region $i$ is damaged if $E_i < \Phi^{-1}(q_{i,t})$. Since $P(E_i < \Phi^{-1}(q)) = q$, this is a Bernoulli($q$) draw. Writing it with normals lets the correlated variant in section 6 use the same code;
3. add up $a_{i,t}$ over damaged regions (a matrix-vector product).

The simulation is vectorised with NumPy and processed in chunks of 50,000 paths to control memory. Each chunk gets its own child seed from `numpy.random.SeedSequence(seed).spawn`, so results are reproducible for a fixed seed, path count and chunk size.

**Common random numbers.** All policies are simulated on the **same** draws: the same $U$ decides war and the same $E_i$ decides damage. Protection only lowers $q$ and diplomacy only lowers $w$, so on every path the portfolio's damaged regions are a subset of do-nothing's. (A test checks loss(portfolio) ≤ loss(do nothing) on every path.) This does not change any single policy's distribution. It matters for comparisons on the same path ("in this simulated world, did the portfolio cost more than doing nothing?"), and it is an **interpretation**: the same war and the same strikes, with defences that can only help.

## 3. The law of large numbers and the standard error

**Law of large numbers.** If $X_1, \dots, X_N$ are independent draws with mean $\mu$, the sample mean $\bar X_N = \frac1N \sum X_k$ converges to $\mu$ as $N \to \infty$. This is why simulating many paths recovers the expected loss.

**How close is close?** $\text{Var}(\bar X_N) = \sigma^2/N$, so the **standard error** is

$$\text{SE} = \frac{\sigma}{\sqrt N} \approx \frac{s}{\sqrt N}$$

with $s$ the sample standard deviation. By the central limit theorem, $\bar X_N$ is approximately normal, so $\bar X_N \pm 2.576\,\text{SE}$ is a 99% confidence interval for $\mu$. The error shrinks like $1/\sqrt N$: four times as many paths halve the error. Losses here have a standard deviation of about $69,000M, so 1,000,000 paths give an SE of about $69M on a mean of about $79,000M (0.09%).

### 3.1 Validation results (ρ = 0, 1,000,000 paths)

| Forecast | Policy | Analytic $E[L]$ | MC mean | SE | 99% CI | z |
|---|---|---|---|---|---|---|
| Pooled | Do nothing | 79,367.50 | 79,494.28 | 68.88 | [79,316.85, 79,671.72] | 1.84 |
| Pooled | Recommended | 43,988.55 | 44,074.85 | 41.24 | [43,968.61, 44,181.09] | 2.09 |
| Defence Industry Exec. | Do nothing | 187,187.50 | 187,291.04 | 83.75 | [187,075.31, 187,506.76] | 1.24 |
| Defence Industry Exec. | Recommended | 105,933.62 | 105,975.32 | 51.36 | [105,843.03, 106,107.60] | 0.81 |
| Intelligence Director | Do nothing | 83,111.25 | 83,176.76 | 67.30 | [83,003.40, 83,350.13] | 0.97 |
| Intelligence Director | Recommended | 41,084.76 | 41,108.03 | 37.26 | [41,012.05, 41,204.00] | 0.63 |
| Minister of Finance | Do nothing | 47,171.25 | 47,239.86 | 55.89 | [47,095.88, 47,383.83] | 1.23 |
| Minister of Finance | Recommended | 26,595.51 | 26,658.07 | 33.71 | [26,571.23, 26,744.90] | 1.86 |
| The General | Do nothing | 66,638.75 | 66,789.83 | 63.93 | [66,625.15, 66,954.50] | 2.36 |
| The General | Recommended | 38,792.48 | 38,857.84 | 39.50 | [38,756.10, 38,959.59] | 1.65 |
| The Public | Do nothing | 12,728.75 | 12,723.94 | 30.44 | [12,645.54, 12,802.35] | −0.16 |
| The Public | Recommended | 7,536.38 | 7,532.40 | 19.12 | [7,483.13, 7,581.66] | −0.21 |

All 30 rows (5 policies × 6 forecasts, in `validation.csv`) fall inside their 99% CI and within 4 SE; the largest |z| is 2.36. The exact standard deviation also matches: pooled do nothing 68,915.97 analytic vs 68,883.97 simulated; recommended 41,238.30 vs 41,244.46. $P(\text{zero war years})$ is 0.30373 analytic vs 0.30268 simulated zero-loss paths for do nothing. The simulated figure is slightly lower because zero loss needs zero war years, and the difference is within sampling error.

**Caveat on reading the z-scores.** Because of common random numbers, every row uses the same draws, so the 30 z-scores are strongly correlated. They are effectively one test per forecast, not 30 independent tests. That is why all pooled rows sit near +2: that particular set of draws came out slightly high. The independent check is the test suite, which uses fresh seeds and passes the 4-SE test on three forecasts.

## 4. Why the mean is not enough

### 4.1 The distribution of the five-year total cost (pooled forecast, ρ = 0)

| $M | Do nothing | Recommended portfolio |
|---|---|---|
| Spend (fixed) | 0 | 11,000 |
| Mean total cost | 79,494 | 55,075 |
| Standard deviation | 68,884 | 41,244 |
| P(zero war years) | 0.3037 | 0.3404 |
| Median (50th percentile) | 74,500 | 52,350 |
| VaR 90% / CVaR 90% | 161,650 / 212,562 | 111,700 / 137,071 |
| VaR 95% / CVaR 95% | 217,000 / 243,527 | 130,600 / 154,886 |
| VaR 99% / CVaR 99% | 251,600 / 296,084 | 167,550 / 186,449 |
| Worst simulated path | 422,500 | 276,550 |
| P(portfolio costs more than doing nothing, same path) | – | 0.3128 |
| Mean / median saving vs do nothing | – | 24,419 / 19,400 |
| 5th / 95th percentile saving | – | −11,000 / 91,650 |

(Simulated means; the exact means are 79,367.5 and 54,988.55. CVaR standard errors from batch means are 150–600 and are listed in `risk_measures.csv`.)

![Loss distribution](../../results/monte_carlo/loss_distribution_pooled.png)

The distribution is nothing like a bell curve. It is a **mixture**: a spike at "no war at all" (about 30%), then a hump for one war year (about 41%), a smaller hump for two (about 22%), and so on (`war_years_distribution_pooled.csv`). Each hump is roughly one war year's damage wide: about $75bn for do nothing. The mean ($79bn) sits in a valley where few outcomes actually fall.

### 4.2 Value at Risk and Conditional Value at Risk

- **VaR$_\alpha$** (Value at Risk) is the $\alpha$-quantile: the cost that is not exceeded with probability $\alpha$. "With 95% probability, the five years cost no more than $130.6bn under the portfolio."
- **CVaR$_\alpha$** (Conditional VaR, also called expected shortfall) is the **average cost in the worst $1-\alpha$ of outcomes**. "In the worst 5% of worlds, the portfolio costs $154.9bn on average."

Computed as $\text{CVaR}_\alpha = \text{VaR}_\alpha + \frac{1}{1-\alpha}E[(X-\text{VaR}_\alpha)^+]$ (Rockafellar–Uryasev), which is correct even when the distribution has atoms, such as the 30% chance of exactly zero loss. By construction CVaR ≥ VaR (tested).

**Why prefer CVaR?** VaR only says where the tail *starts*. It is blind to how bad things get beyond that point: two policies with the same VaR can have very different worst cases. VaR can also penalise diversification (it is not *subadditive*). CVaR looks at the whole tail, is subadditive (a *coherent* risk measure), and can be optimised directly.

### 4.3 The portfolio cuts the tail more than it cuts the mean

The portfolio lowers the mean by $24.4bn (31%), but CVaR95 by $88.6bn (from $243.5bn to $154.9bn, 36%) and CVaR99 by $109.6bn (37%). Protection reduces damage *in every war year*, so the more war years a path has, the more it saves. The bad tail is made of multi-war paths, so that is where the portfolio does most.

### 4.4 "Costs more than doing nothing" 31% of the time, yet saves $24bn on average

On 31.28% of simulated paths, the portfolio's total cost (spend + damage) is higher than doing nothing's damage on the same path. That splits into:

- **30.27%: no damage at all under do nothing**, which almost always means no war in any of the five years. Then the $11bn is pure cost with nothing to show for it.
- **1.01%: war happened, but the damage avoided was less than $11bn.** For example, a single war year early on, before the drones are operational (2029), where the protected regions happened not to be hit.

Both facts hold at once because the saving is **highly skewed**. You lose a known, capped $11bn with probability about 0.31. You gain a lot otherwise: the median saving is $19.4bn and the 95th percentile is $91.7bn. A mean is a probability-weighted sum, so a 69% chance of large gains outweighs a 31% chance of a moderate, bounded loss. Insurance has exactly this shape: most years you pay the premium and "lose", and that is the product working as intended. **Being "wrong ex post" most of the time does not make a decision wrong ex ante.** Judge the decision by the information available when it was made.

Under the most optimistic forecast (The Public), the portfolio costs more than doing nothing on 84.6% of paths, and its expected total cost (18,532) is higher than do nothing's (12,724). Yet its CVaR95 is lower (78,168 vs 98,892). Even here, the portfolio buys tail protection at the price of a worse average.

## 5. The independence assumption

The case states that annual war probabilities are independent year by year, and gives each region a separate conditional damage probability. The engine (and expected loss) only needs the marginal probabilities: **expected value is linear, so dependence never changes the mean.** Dependence does change the **spread**:

$$\text{Var}\Big(\sum_i a_i D_i\Big) = \sum_i a_i^2\,q_i(1-q_i) + \sum_{i\ne j} a_i a_j\,\text{Cov}(D_i, D_j).$$

With 333 regions there are 55,278 pairs of regions (110,556 ordered terms in the double sum). Independence sets them all to zero. Even a small positive correlation, multiplied over that many pairs, can dominate the variance. Positive correlation is plausible in a real war: an intense war damages many regions together, and a short or contained one damages few.

## 6. Sensitivity: correlated damage (an interpretation, not case-given)

**Model.** Given war in year t, region i is damaged if $Z_i < \Phi^{-1}(q_{i,t})$ with

$$Z_i = \sqrt{\rho}\,M + \sqrt{1-\rho}\,E_i,$$

where $M$ is a common "war intensity" shock for that year and $E_i$ is region-specific, all independent standard normals. Each $Z_i$ is still $N(0,1)$, so **every region keeps its marginal probability $q_{i,t}$ exactly**. Any two $Z$'s have correlation $\rho$. This is a one-factor **Gaussian copula**. $\rho = 0$ is the case's independence assumption. The exact variance is computed with the bivariate normal CDF: $\text{Cov}(D_i,D_j) = \Phi_2(z_i, z_j; \rho) - q_i q_j$. Regions with equal $q$ are grouped, so only a few hundred $\Phi_2$ evaluations are needed.

**Results (pooled forecast, total cost, $M; `correlation_sensitivity.csv`, `risk_measures.csv`):**

| Policy | ρ | Exact mean loss | MC mean loss (SE) | Exact SD | MC SD | VaR95 | CVaR95 | CVaR99 |
|---|---|---|---|---|---|---|---|---|
| Do nothing | 0 | 79,367.50 | 79,494.28 (68.88) | 68,915.97 | 68,883.97 | 217,000 | 243,527 | 296,084 |
| Do nothing | 0.2 | 79,367.50 | 79,486.32 (73.40) | 73,434.81 | 73,396.58 | 215,900 | 259,793 | 323,268 |
| Do nothing | 0.5 | 79,367.50 | 79,475.45 (79.88) | 79,925.81 | 79,881.19 | 233,650 | 283,225 | 358,205 |
| Recommended | 0 | 43,988.55 | 44,074.85 (41.24) | 41,238.30 | 41,244.46 | 130,600 | 154,886 | 186,449 |
| Recommended | 0.2 | 43,988.55 | 44,079.97 (46.71) | 46,694.52 | 46,711.78 | 145,750 | 176,774 | 222,933 |
| Recommended | 0.5 | 43,988.55 | 44,074.38 (54.61) | 54,585.69 | 54,606.51 | 164,400 | 205,497 | 268,515 |

![Correlation tails](../../results/monte_carlo/correlation_tails_pooled.png)

- **The mean does not change** (exact mean identical; simulated means agree within 2 SE).
- **The tails widen.** The portfolio's SD rises 32% from ρ = 0 to ρ = 0.5, its CVaR95 by $50.6bn and its CVaR99 by $82.1bn. The exceedance plot shows the log-scale tail moving right as ρ grows.
- VaR95 for do nothing barely moves at ρ = 0.2 (217,000 → 215,900) while its CVaR95 rises by $16bn. This is a concrete case of VaR missing a change in the tail that CVaR picks up.
- Under ρ = 0.5 the portfolio's CVaR95 advantage over do nothing is still $77.7bn, and the probability that it costs more ex post rises only from 0.313 to 0.339.

### 6.1 A second dependence: "one stakeholder is right"

The pooled forecast simulates each year independently with the *average* probability. A different reading is that one of the five stakeholders is right for all five years (each with probability 1/5). That reading makes war years positively correlated, since a high-risk world stays high-risk. Its distribution is the equal-weight mixture of the five stakeholder distributions (`mixture_of_stakeholders.csv`, built from the same 1M-path runs). The mean is essentially the same: 55,026 vs 55,075 for the portfolio. The difference is of the order of the MC error, and the exact means are equal because expected loss is linear in $p$. But the portfolio's CVaR95 rises from 154,886 to 184,982, and do nothing's from 243,527 to 297,246. The probability that the portfolio costs more ex post rises from 0.313 to 0.411, because the Public and Finance-Minister worlds often see no war at all. This is an interpretation; Workstream B covers forecast uncertainty properly.

## 7. A risk-averse lens: is the recommended portfolio still preferred under CVaR?

Five policies, all at the $2,500M annual cap: do nothing, the recommended portfolio (greedy on the pooled forecast) and the greedy portfolios built for three stakeholder forecasts (`policies.csv`):

| Policy | Spend | Contents |
|---|---|---|
| Recommended (pooled greedy) | 11,000 | fighter, factory + 55 drones, 6 tanks, 2 radars, diplomacy 2028/30/31 |
| Greedy for Defence Industry Executive | 12,020 | fighter, factory + 55 drones, 1 tank, 2 radars, WMP, diplomacy 2028/30/31 |
| Greedy for The General | 8,170 | fighter, factory + 55 drones, 3 tanks, 2 radars, 1 hardening, diplomacy 2028 |
| Greedy for The Public | 650 | 1 AD battery |

**Pooled forecast, ρ = 0** (`cvar_comparison.csv`; differences are paired, with batch-means SE):

| Policy | Mean total | CVaR95 | Mean − recommended | CVaR95 − recommended (SE) |
|---|---|---|---|---|
| Recommended | 55,075 | 154,886 | 0 | 0 |
| Greedy for The General | 55,648 | 158,697 | +573 | +3,811 (47) |
| Greedy for Defence Industry Exec. | 57,982 | 161,976 | +2,907 | +7,090 (29) |
| Greedy for The Public | 75,624 | 230,473 | +20,549 | +75,587 (107) |
| Do nothing | 79,494 | 243,527 | +24,419 | +88,641 (111) |

**Yes.** On the pooled forecast, the recommended portfolio ranks first on both the mean and CVaR95, and its CVaR lead over the runner-up (+$3.8bn) is larger than its mean lead (+$0.6bn). It stays first on CVaR95 under the Defence Industry Executive, Intelligence Director, Minister of Finance and The General forecasts, including the last two, where the General's cheaper greedy portfolio has a slightly lower *mean* (by $977M and $662M). The only exception is The Public's forecast, where the General's portfolio beats it on CVaR95 by $1,938M (SE 20). Under that forecast, do nothing has the second-lowest mean but the *worst* CVaR95. The pattern holds across the table: a risk-averse objective favours protecting more, never less.

Limits of this comparison: only five candidate portfolios were scored. A portfolio built to minimise CVaR directly (for example with the Rockafellar–Uryasev linear programme over simulated scenarios) might do better. That was not attempted here.

## 8. Common misconceptions

1. **"Expected loss is what will happen."** It almost never is. Under do nothing, the mean ($79bn) falls between the one-war hump and the two-war hump. About 30% of worlds see zero damage. About 11% cost more than twice the exact mean ($158.7bn falls between the 88.5th and 89th percentiles in `total_cost_percentiles_pooled.csv`). The expected value is a long-run average over many hypothetical repeats.
2. **"If no war happens, the spending was a mistake."** Ex post regret (31% of paths) is not ex ante error. The decision is made before the outcome is known.
3. **"Simulation is more accurate than the formula."** For the mean it is the reverse: the formula is exact and the simulation has error ±SE. Monte Carlo is useful here for things the formula does not give easily (quantiles, CVaR, path-wise comparisons), and as an independent check of the engine.
4. **"Correlation changes the expected loss."** It does not (linearity of expectation). It changes the spread and the tails.
5. **"VaR95 is the worst case."** VaR95 is exceeded 5% of the time, by an average of $24bn for the portfolio (CVaR95 − VaR95 = 154,886 − 130,600).
6. **"30 tests passed independently."** With common random numbers the validation rows share draws. See the caveat in section 3.1.
7. **"Probabilities are like frequencies we have observed."** The war probabilities are stakeholder *forecasts*. Simulating them treats them as known. Uncertainty about which forecast is right is a separate layer (section 6.1, Workstream B).

## 9. Limitations

- **Case assumptions are taken as given:** independent war years, independent regional damage, damage destroys a region's full (or half, if hardened) value, no partial damage, no repair or recovery, no discounting, no damage beyond the region (supply chains, casualties, refugees).
- **The correlated-damage and mixture variants are interpretations**, not case rules. ρ ∈ {0.2, 0.5} are illustrative values, not estimates.
- **The ex-post comparison depends on the monotone coupling** (common random numbers). The marginal distributions, means, VaR and CVaR do not.
- **Hardening is modelled as halving the loss amount**, following the case's worked example. This affects only the General-greedy alternative's spread, not any mean.
- **Monte Carlo error:** about 0.1% on means. CVaR99 rests on the worst 10,000 paths, with batch-means SE of $300–700M. Quantiles are lumpy (multiples of $50M) because region values are discrete.
- **Spend is deterministic.** There is no cost overrun, delivery delay or budget risk.
- **Only five portfolios were compared** under CVaR. The recommended portfolio is a greedy/local optimum for the *mean*, not a CVaR optimum.
