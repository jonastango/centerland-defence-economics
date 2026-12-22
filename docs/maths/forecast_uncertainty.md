# Workstream B: forecast uncertainty and decision theory

## Refresh after the MILP optimum (22 Dec)

**Why this refresh exists.** Workstream A's MILP proved that the best portfolio on the pooled forecast costs **$51,207.71M** (spend $12,450M, optimality gap 0). That portfolio is now the recommendation (`portfolios.recommended(G)`), and the old greedy portfolio ($54,988.55M) is only a benchmark. The original analysis further down this page used the greedy portfolio as its focus, and it measured every regret against 21 portfolios that greedy search had produced. None of those 21 was a proven optimum for any forecast. This section redoes the analysis properly.

**Code:** `src/analysis/forecast_uncertainty/milp_candidates.py` (per-forecast MILP solves) and `run_forecast_uncertainty_v2.py` (decision analysis; it reuses `fu_decision.py` unchanged). **Outputs:** `results/forecast_uncertainty_v2/`. **Tests:** `tests/test_forecast_uncertainty_v2.py`. The original outputs in `results/forecast_uncertainty/` are kept unchanged as history.
**Reproduce:** `python3 -I src/analysis/forecast_uncertainty/milp_candidates.py` (six solves, up to 10 min each), then `... milp_candidates.py --minimax` (optional, about 10 min), then `python3 -I src/analysis/forecast_uncertainty/run_forecast_uncertainty_v2.py` (about 2 min).

### R1. What was done

1. **A proven optimum for each forecast.** Workstream A's tier-2 MILP (every window, drones from factory year + 2) was solved again with each stakeholder's forecast in place of the pooled one, and once with the median envelope. The MILP code is unchanged; only the probability path passed to it changes. (The min and max envelopes equal The Public's and the Executive's paths year by year, so they need no separate solve.) Each solve was warm-started from the cheapest portfolio already known for that forecast, run on one thread with a 600 s limit, decoded, re-scored with the engine's `evaluate()` and checked against every placement rule, the $2,500M cap and the no-payments-after-2031 rule.
2. **A bigger candidate set.** The set is: do nothing, the new recommended portfolio, the greedy benchmark, the six MILP optima, Workstream B's 21 greedy candidates, and the tier-2 minimax-regret portfolio from R5. Removing duplicates leaves **27 distinct portfolios**. Two of the duplicates are worth knowing about. The MILP optimum for **The General has exactly the recommended portfolio's costs** (same spend, same exposure every year; one AD battery and one radar sit one cell over, with identical effect), and the optimum for **The Public is a single air-defence battery** (Workstream B's old P06).
3. **The decision analysis was rerun** with the new recommended portfolio as the focus, using the same seeds and the same 200,000 Dirichlet draws per α as the original.

### R2. The solves (`milp_per_forecast_solves.csv`, `milp/*_summary.json`)

| Forecast | Optimum ($M) | Dual bound ($M) | Gap ($M) | Status, time | Recommended costs ($M) | Recommended excess ($M) |
|---|---|---|---|---|---|---|
| Executive | 103,849.69 | 103,849.69 | 0 | proven, 207 s | 103,859.69 | 10.00 |
| Intelligence | 50,308.39 | 50,183.54 | **124.84** (0.25%) | time limit, 601 s | 53,035.90 | 2,727.52 |
| Finance | 35,367.13 | 35,367.13 | 0 | proven, 404 s | 35,485.24 | 118.11 |
| General | 44,991.85 | 44,991.85 | 0 | proven, 126 s | 44,991.85 | **0** |
| Public | 12,655.23 | 12,655.23 | 0 | proven, 5 s | 18,665.86 | 6,010.63 |
| Median of five | 38,309.37 | 38,275.03 | 34.34 (0.09%) | time limit, 601 s | 38,410.35 | 100.98 |

How to read this table:
- **Objective vs bound.** The solver gives two numbers. The objective is the cost of the best portfolio it has actually found. The dual bound is a proven floor: no portfolio in the choice set can be cheaper. When they are equal (gap 0), the portfolio is a proven optimum. Four of the five stakeholder forecasts are proven. For Intelligence, the best portfolio found may still be up to $124.84M above the true optimum. A first 600 s attempt (kept in `milp/attempt1/`) stopped at $50,419.99M with a $236.52M gap. A second 600 s attempt, warm-started from that result, improved the incumbent but could not close the gap.
- **Every solution agrees with the engine.** The largest |MILP − `evaluate()`| difference is about 2 × 10⁻⁹ $M, and every solution passes every feasibility check.
- **The recommended portfolio is almost optimal for three forecasters.** It is exactly optimal for The General (cost-identical to that solve's optimum), $10M from optimal for the Executive (whose optimum swaps the A9/A10 site hardening for a seventh AD battery), and $118M from optimal for Finance. It is far from optimal for Intelligence ($2,728M; that optimum uses diplomacy in 2030–31, a drone factory with 59 drones and staggered purchases) and for The Public ($6,011M; there the best plan is to buy almost nothing).
- **The greedy benchmark is far from optimal for every forecaster except The Public.** On the Executive's forecast it costs $116,933.62M, $13,083.93M more than the optimum.

### R3. What this does to the regret benchmark (the key change)

Regret is cost minus the **best available** cost: R_k(w) = C_k(w) − min_j C_j(w). If the "best available" improves, every regret gets bigger. The original analysis compared each portfolio with the best of 21 greedy portfolios. Here, **at the five stakeholder vertices (the "one forecaster is exactly right" points) the comparison is against the proven tier-2 optimum** (within the Intelligence gap of $124.84M). The benchmark moved a lot:

| Vertex benchmark | Original (best of 21 greedy) | Refresh (MILP optimum) |
|---|---|---|
| Executive | $116,933.62M | **$103,849.69M** |
| Intelligence | $52,079.62M | **$50,308.39M** |
| Finance | $36,470.97M | **$35,367.13M** |
| General | $49,088.48M | **$44,991.85M** |
| Public | $12,655.23M | $12,655.23M (unchanged) |

This makes some results **exact** that were only approximate before:
- **Maximum regret over all weightings.** Regret is convex in w, so its maximum over the simplex is reached at a vertex (section 6 below). Every vertex now has a proven benchmark. So each portfolio's maximum regret is its true maximum regret against the whole tier-2 choice set, not just against the candidates. At Intelligence it may be understated by up to $124.84M.
- **Expected regret ranking.** By linearity, E[R_k] = (pooled cost of k) − (a constant shared by all portfolios). The recommended portfolio has the lowest pooled cost of *any* tier-2 portfolio, so it has the lowest expected regret of any tier-2 portfolio, under every symmetric Dirichlet prior. Before, this was only guaranteed within the 21.
- **EVPI with the discrete prior.** Both terms in the formula now use proven optima (section R6).

Some results remain **approximate**. Inside the simplex (blended weightings) the best portfolio is still only the best of the 27. Interior regrets and the Dirichlet EVPI are therefore **lower bounds**, and P(best) is an **upper bound** on the chance of being truly optimal.

### R4. Probability best and regret under Dirichlet weights (`focus_regret_by_alpha.csv`, `weight_space_shares.csv`)

| Weight prior | P(recommended best), new | old (greedy focus) | Mean regret, new | old | 95th-pct regret, new | old |
|---|---|---|---|---|---|---|
| Dirichlet(1) | **74.5%** (±0.1%) | 47.0% | **$92.3M** | $248.9M | **$538.3M** | $1,180.6M |
| Dirichlet(0.5) | 61.1% | 43.1% | $252.9M | $421.0M | $1,560.7M | $1,971.8M |
| Dirichlet(2) | 86.0% | 50.6% | $26.6M | $136.5M | $197.7M | $682.4M |
| Dirichlet(5) | 96.5% | 55.8% | $2.9M | $51.8M | $0.0M | $311.6M |

The median regret of the recommended portfolio is $0 under every prior, because it is the best of the set in more than half of all weightings. It beats doing nothing in 99.91% of uniform weightings (98.87% for α = 0.5).

**The runners-up are now MILP optima, not greedy variants.** Under uniform weights they are the median optimum (12.1%), the Finance optimum (6.4%), the Intelligence optimum (3.7%) and the Executive optimum (1.6%). Old greedy candidates are best in only about 1.7% of weightings in total. The greedy benchmark is never best: its mean regret is $3,872.1M under uniform weights.

**Why P(best) jumped from 47% to 74%.** Two effects combine. The real one is that the focus portfolio is now genuinely better: it is the proven pooled optimum, so a large region around the centre of the simplex belongs to it. The other is a caution: the set still holds proven optima only at the vertices and the median, not for blended weightings. A dedicated MILP solve at an interior weighting could find a portfolio that beats the recommended one there. **Read 74.5% as an upper bound** on the share of weightings where the recommended portfolio is truly optimal.

### R5. Minimax regret (`minimax_regret_ranking.csv`, `minimax_regret_milp_summary.json`)

| Portfolio | Max regret | Worst case | Pooled cost | Spend |
|---|---|---|---|---|
| **MILP minimax-regret (tier 2)** | **$4,961.75M** | The Public | $52,415.87M | $10,970M |
| MILP optimum on Median | $5,273.96M | The Public | $51,704.15M | $11,298M |
| **Recommended** | **$6,010.63M** (3rd of 27) | The Public | $51,207.71M | $12,450M |
| MILP optimum on Executive | $6,037.91M | The Public | $51,220.75M | $12,480M |
| Greedy benchmark | $13,083.93M | Executive | $54,988.55M | $11,000M |
| Old minimax choice (v1 P20) | $16,757.75M | Executive | $55,434.44M | $8,530M |
| Do nothing | $83,337.81M | Executive | $79,367.50M | 0 |

The recommended portfolio's regrets by vertex are: Executive $10.00M, Intelligence $2,727.52M, Finance $118.11M, General $0, **Public $6,010.63M**. Its only large exposure is the scenario "The Public is right and almost nothing was needed".

**A true minimax-regret search, not just the best of a list.** Because regret's maximum sits at the five vertices and the vertex optima are known, "minimise the worst regret" can be written as one more MILP. The decision variables are Workstream A's, and the objective becomes: minimise t subject to (cost under forecast s) − OPT_s ≤ t for each stakeholder s. This search used the whole tier-2 choice set. Within 600 s it found the portfolio in the first row: max regret $4,961.75M, with a dual bound of $4,439.65M. The solve stopped at the time limit (gap $522.10M), so **the true minimax regret over tier 2 lies between $4,439.65M and $4,961.75M**. This portfolio is the recommended one with five AD batteries instead of six, six tank companies, one radar shifted (D9:J15, bought for cash) and no P11 hardening. It gives up $1,208M of pooled expected cost to cut the worst-case regret by about $1,049M. Its worst regrets are roughly balanced between The Public ($4,961.75M) and the Executive ($4,870.00M). That balance is what minimax regret aims for.

*Footnote (mixed strategies).* The LP over mixtures of the 27 candidates reaches $4,849.31M with 25.7% recommended and 74.3% Finance optimum. You cannot buy a fraction of a portfolio, so this only shows that the pure tier-2 minimax portfolio is within about $112M of what any lottery over the listed portfolios could achieve.

**Why minimax regret got *worse* (from $3,707M to $4,962M), and why that is the honest number.** The old minimax choice P20 looked good because its regrets were measured against weak greedy alternatives. Against the proven Executive optimum, P20's regret is $16,757.75M, not $3,674M. With a stronger benchmark everyone's regret rises. The old $3,707M was flattering, not achievable.

### R6. Value of information (`value_of_information_by_accuracy.csv`)

**EVPI (equal prior over "which stakeholder is right") = $1,773.25M** (old: $1,542.96M). Without information the best choice is the recommended portfolio, with expected cost $51,207.71M (its pooled cost, by linearity). With perfect information you would pick each stakeholder's MILP optimum, with expected cost $49,434.46M. Both terms are now tier-2 optima, so this EVPI is exact over the whole choice set up to the Intelligence gap. Using the dual bound instead of the incumbent gives an upper limit of $1,798.22M. EVPI went **up** because perfect information now leads to better portfolios than the greedy ones counted before.

| Signal accuracy q | 0.2–0.4 | 0.5 | 0.6 | 0.7 | 0.8 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|---|
| Value ($M), new | 0.00 | 0.84 | 102.21 | 291.44 | 678.12 | 1,138.37 | 1,773.25 |
| Value ($M), old | 0.00–65.31 | — | 310.88 | — | 742.46 | 1,061.86 | 1,542.96 |

A signal now has to be **better than 50% accurate** before it changes the decision at all. Below that, the posterior still points to the recommended portfolio. This is a lower bound for q < 1, because after a signal the best choice is still restricted to the 27 candidates.

**Blended-truth framing** (learn the exact w ~ Dirichlet(α) before choosing): $119.1M (±26.4) for α = 1, $220.5M for α = 0.5, $26.4M for α = 2, $7.1M for α = 5 (old: $279.9M, $383.4M, $135.1M, $54.7M). These fell because the no-information choice is now much better. They are lower bounds, since the interior benchmark is only the best of 27.

### R7. Break-evens (`breakeven_weights.csv`, `scaling_envelope.csv`)

The recommended portfolio's saving over doing nothing, by stakeholder: Executive +$83,327.81M, Intelligence +$30,075.35M, Finance +$11,686.01M, General +$21,646.90M, **Public −$5,937.11M**.

| Weight placed against the Public on | Minimum weight h | Public may have up to |
|---|---|---|
| Executive only | 6.65% | 93.35% |
| Intelligence only | 16.49% | 83.51% |
| General only | 21.52% | 78.48% |
| Finance only | 33.69% | 66.31% |
| The other four equally | 13.93% | 86.07% |

So the recommended portfolio beats doing nothing unless the Public gets more than about **66–93%** of the weight (old: 62–92%).

**Pooled scaling factor λ** (multiply the pooled path by λ):
- It **stops beating doing nothing below λ = 0.3066**, a mean annual war probability of 6.50% against the pooled 21.2% (old greedy portfolio: λ = 0.3109). The forecasts would have to be about 3.3 times too high.
- It is **the best portfolio in the set for λ ∈ [0.6988, 1.7689]**, i.e. mean annual war probability 14.8%–37.5%. Below 0.6988 the median optimum, the Finance optimum and then progressively leaner portfolios take over, down to the single AD battery for λ ∈ [0.1441, 0.1908] and doing nothing below 0.1441. Above 1.7689 the Executive optimum takes over. (Old: the greedy portfolio was best only for λ ≥ 0.9723.) Only λ = 1 is a proven optimum. At other λ the set was not optimised for that scaled path, so this range is an upper bound on where the recommended portfolio is truly optimal.

### R8. What changed, in one paragraph

The new recommended portfolio is better on the pooled forecast by $3,780.84M, and close to optimal for three of the five forecasters. It is therefore best in a much larger share of weightings (74.5% vs 47.0% under uniform weights) and its typical regret is less than half the old one ($92M mean vs $249M). The headline robustness numbers got **harsher**, not softer, where they are measured against proven optima. Worst-case regret is now $6,010.63M for the recommended portfolio and $4,961.75M for the best minimax portfolio found (old: $5,881M and $3,707M), and EVPI is $1,773M (old: $1,543M). That is because the benchmark is honest now, not because the decision got worse. The one real weakness is unchanged: if The Public is right, any substantial portfolio is money wasted. The choice between the recommended portfolio (lowest expected cost and expected regret) and the minimax portfolio (lowest worst-case regret, $1,208M dearer on the pooled forecast) is a choice of decision criterion, not of maths.

### R9. Limitations of the refresh

1. **Intelligence vertex not closed.** After two 600 s attempts the gap is $124.84M. Regrets at that vertex may be understated by up to that amount, and EVPI may be up to $24.97M higher (≤ $1,798.22M).
2. **The minimax-regret MILP hit its time limit.** The true tier-2 minimax regret is in [$4,439.65M, $4,961.75M].
3. **Interior weightings are not optimised.** P(best) is an upper bound; interior regrets, EVSI (q < 1) and the Dirichlet EVPI are lower bounds.
4. **"Optimal" means optimal within tier 2.** That is every window, with drones from factory year + 2, as in Workstream A. The engine-permissive drone timing (tier2_early_drones) was not used.
5. **The Public's solve used a 20 s limit** (it was the smoke test). It proved optimality in 5 s, so this changes nothing.
6. Everything else in section 9 below (risk-neutral, undiscounted, linear pools only, Dirichlet as a modelling choice) still applies.

---

## Original analysis (Workstream B, 22 Dec, greedy portfolio as focus; kept as history)

The text below is the original Workstream B write-up. Its "recommended portfolio" is the old greedy portfolio ($54,988.55M), and its regrets are measured against 21 greedy-generated portfolios. The refresh above supersedes its numbers.

**Question.** The case gives five stakeholder forecasts of the annual war probability, and they disagree by an order of magnitude. The recommended portfolio was chosen using the equal-weight average of the five. How much does that choice matter, and how would the decision look under other reasonable ways of handling the disagreement?

**Code:** `src/analysis/forecast_uncertainty/`. **Outputs:** `results/forecast_uncertainty/`. **Tests:** `tests/test_forecast_uncertainty.py`.
**Reproduce:** `python3 src/analysis/forecast_uncertainty/run_forecast_uncertainty.py` (about 10 s from the cached candidate set) or add `--rebuild` to re-run all 45 greedy searches (about 7 min on 2 shared cores).

Every number in this document is in `results/forecast_uncertainty/summary.json` or one of the CSVs next to it.

---

## 1. Expected value from first principles

A **random variable** is a quantity whose value depends on chance. Its **expected value** is the probability-weighted average of its possible values: E[X] = Σ x · P(X = x). In physics terms, this is the centre of mass of the probability distribution.

In year t, either a war happens (probability p_t) or it does not. If it does, the expected damage across the country is Σ_i V_i · h_i · q_i,t: region value × damage probability given war × residual factor after protection. Call this *exposure_t*. If diplomacy is funded that year, the war probability is multiplied by d_t = 0.85. So the expected war damage in year t is

  E[damage_t] = p_t · d_t · exposure_t.

The model is **risk-neutral**: it ranks portfolios by spend plus expected damage, with no extra penalty for a bad tail. (Workstream C covers tail risk.)

**Common misconception.** "Expected loss" is not the loss you should *expect to see*. In any one year, the realised loss is either zero (no war) or a large number. The expected value is the long-run average over many hypothetical repetitions.

## 2. The key fact: total cost is linear in the forecast

For a fixed portfolio, exposure_t, d_t and spend do not depend on the forecast. Write L_t = d_t · exposure_t and S = total spend. Then

  **C(p) = S + Σ_t p_t · L_t = S + L · p.**

C is an **affine** function of the probability vector p: a constant plus a linear part. A portfolio is therefore just a point (S, L) in six numbers. Two consequences make the whole analysis exact and fast:

1. **Mixing forecasts mixes costs.** If the forecast is a weighted pool p(w) = Σ_s w_s p_s with weights w_s ≥ 0 and Σ w_s = 1, then
   C(p(w)) = S + L · Σ_s w_s p_s = Σ_s w_s (S + L · p_s) = Σ_s w_s C(p_s).
   The cost under any pooled forecast is the same weighted average of the five stakeholder costs. (The Σ w_s = 1 condition is what lets S move inside the sum.) So for each portfolio we need only five numbers, V[k, s] = C_k(p_s). The cost at any weighting is the matrix product V·w.
2. **The engine never needs to be re-run.** (S, L) are read off `evaluate()` once: with p = (1, 1, 1, 1, 1), `evaluate` returns el_t = d_t · exposure_t = L_t.

**Verification** (`verification_affine_vs_evaluate.csv`). Every candidate was rebuilt from its stored measures and re-scored with `evaluate()` on 21 paths: the nine named paths, eight random weightings and four random paths off the simplex. Across all 441 comparisons, the largest difference between `evaluate()` and S + L·p is **2.9 × 10⁻¹¹ $M**, far inside the $0.01M tolerance. The recommended portfolio reproduces its audited figures: spend $11,000M, pooled total **$54,988.55M**. The tests also check the two-point identity f(a·p + (1−a)·q) = a·f(p) + (1−a)·f(q) directly on `evaluate()`.

## 3. Why pooling forecasts is a judgement

The "pooled mean" is w = (1/5, …, 1/5). Nothing in the case says the five forecasters are equally reliable. The Public's forecasts are 2–5% a year, the Defence Industry Executive's 40–60%, and the Executive has a commercial interest in a high number. Any weighting expresses a judgement about whom to trust. A **linear opinion pool** (a weighted average of probabilities) is one standard way to combine forecasts, but the weights are an input, not something the data delivers.

One fact here deserves care (it is an interpretation of the maths, not an extra assumption). Because cost is linear in w, a risk-neutral decision-maker who is *uncertain* about the weights, with any probability distribution over w, should minimise E[C_k(w)] = C_k(E[w]). For every symmetric belief, E[w] is (1/5, …, 1/5). So equal weighting is exactly what you get if you treat the five forecasters symmetrically. The real judgement is the **symmetry** (treating them as equally credible), not the act of averaging. Uncertainty about the weights does not change the expected-cost choice; it changes how *exposed* that choice is, which is what regret measures.

## 4. The candidate set

We can only compare portfolios we have. The set (`candidate_portfolios.csv`) contains:

- do nothing;
- the recommended portfolio, `greedy(pooled, G, cap=2500)`;
- greedy-optimal portfolios for each of the five stakeholders and for the median, min and max envelopes;
- greedy portfolios for 36 seeded weight vectors (24 drawn from Dirichlet(1), 12 from Dirichlet(0.5), to reach the corners).

Portfolios with identical (S, L) are merged. That leaves 45 greedy runs and **21 distinct portfolios**. All 21 respect the $2,500M annual cap.

**Finding: greedy is myopic.** Under the Executive's forecast, greedy on that forecast gives $122,724.33M, but the recommended portfolio does better ($116,933.62M) and is the best in the set. Greedy adds one measure at a time and can lock in an early choice that a later combination would beat. That is why the set includes portfolios generated from many forecasts, not only "the optimum for each stakeholder". It also means every regret below is measured **against the best portfolio in this set, not against a proven optimum** (Workstream A's MILP addresses optimality).

## 5. The Dirichlet distribution: a probability distribution over weightings

To ask "in how much of weighting space is portfolio k best?", we need a way to choose w at random on the **simplex** {w : w_s ≥ 0, Σ w_s = 1}. For five stakeholders, this is a 4-dimensional triangle-like region. Its five corners are the points "stakeholder s is entirely right".

The **Dirichlet(α, …, α)** distribution is the standard distribution on the simplex. Its density is proportional to Π_s w_s^(α−1).

- α = 1: uniform. Every weighting is equally likely.
- α < 1 (here 0.5): mass pushed towards the corners and edges. "Probably one or two forecasters are right."
- α > 1 (here 2, 5): mass concentrated near the centre (1/5, …, 1/5). "The truth is probably a blend."

Every symmetric Dirichlet has mean (1/5, …, 1/5). A draw can be generated by taking independent Gamma(α) variables and dividing by their sum.

Because the best portfolio at w is the minimiser of the 21 affine functions V_k · w, the simplex splits into convex polyhedral regions, one per portfolio that is ever best. We estimate the size of each region (its probability under the Dirichlet) by Monte Carlo with 200,000 seeded draws per α. Binomial standard errors are reported (≈0.001 for the main shares).

### Results (`weight_space_shares.csv`, `recommended_regret_by_alpha.csv`)

| Weight prior | P(recommended is best in set) | Mean regret | Median regret | 95th-pct regret | P(beats do nothing) |
|---|---|---|---|---|---|
| Dirichlet(1), uniform | **47.0%** (±0.1%) | **$248.9M** | $12.3M | **$1,180.6M** | 99.87% |
| Dirichlet(0.5) | 43.1% | $421.0M | $55.2M | $1,971.8M | 98.62% |
| Dirichlet(2) | 50.6% | $136.5M | $0.0M | $682.4M | 99.998% |
| Dirichlet(5) | 55.8% | $51.8M | $0.0M | $311.6M | 100.0% |

Under every prior tested, the recommended portfolio is the most-often-best of the 21. It is never a majority winner by a wide margin, though. Under uniform weights the runners-up are P15 (11.0%), P07 (10.4%), P12 (7.0%) and P16 (5.6%). These are all variants of the same core (fighter squadron, drone factory + 55 drones, the main tank companies, two radars) that differ in diplomacy years, a couple of tank companies and site hardening. The pooled optimum is **flat**: P12 (the recommended portfolio without the L3:M4 tank company) costs $54,999.66M on the pooled forecast, only $11.11M more.

**Expected regret ranks portfolios exactly as pooled cost does.** E[R_k(w)] = E[C_k(w)] − E[min_j C_j(w)] = C_k(1/5,…,1/5) − (a constant the same for every k), by linearity and because every symmetric Dirichlet has mean (1/5,…,1/5). So under every α the recommended portfolio has the lowest mean regret, and P12 is exactly $11.1M behind it each time (its pooled-cost gap). Mean regret therefore adds nothing beyond the pooled ranking. P(best), the regret percentiles and the worst case do carry new information.

How to read these numbers: the typical regret (median $12M, mean $249M under uniform weights) is small compared with the ~$55,000M total. The core of the portfolio is robust to the weighting. The details (whether to fund diplomacy in 2030–31 and two extra tank companies) are what the weighting decides.

## 6. Regret and minimax regret

The **regret** of portfolio k at weighting w is how much worse it is than the best available choice there:

  R_k(w) = C_k(w) − min_j C_j(w) ≥ 0.

Regret measures "how much would I wish I had chosen differently, once I knew the truth". It differs from cost: a portfolio can have a high cost in a bad world and still zero regret if nothing would have done better.

**Minimax regret** picks the portfolio whose *worst-case* regret is smallest. It suits a decision-maker who cannot or will not assign probabilities to the forecasters. It is a different criterion from expected cost, not a better one.

**Why the worst case is always at a corner (exact).** R_k(w) = V_k·w − min_j V_j·w. The first term is linear. A minimum of linear functions is concave, so minus it is convex. Hence R_k is **convex** in w. A convex function on a polytope reaches its maximum at a vertex (any interior point is a weighted average of vertices, and convexity bounds the function there by the same weighted average of vertex values). The vertices of the simplex are the five "one stakeholder is right" points. So:

  max over the whole simplex of R_k(w) = max over the five stakeholders of R_k(p_s).

Minimax over the five forecasts and minimax over all weightings give **the same answer**. The run confirms that no sampled weighting (800,000 draws) exceeds the vertex maximum.

### Results (`minimax_regret_ranking.csv`)

| Portfolio | Max regret | Worst case | Pooled cost |
|---|---|---|---|
| **P20 (minimax-regret)** | **$3,706.99M** | The Public | $55,434.44M |
| P13 | $4,098.61M | Executive | $55,626.70M |
| P05 | $4,362.77M | Executive | $55,560.85M |
| Recommended | **$5,881.15M** (8th of 21) | The Public | $54,988.55M |
| Do nothing | $70,253.88M | Executive | $79,367.50M |

P20 is the recommended portfolio **without diplomacy in 2030 and 2031 and without the P11:Q12 and L3:M4 tank companies, plus hardening of P11**. Its spend is $8,530M instead of $11,000M. It gives up $445.89M of expected cost on the pooled forecast to cut the worst-case regret by $2,174M. The trade-off is that cheaper portfolios hurt less if the Public is right but more if the Executive is right, and P20 balances those two (regret $3,707M vs Public, $3,674M vs Executive).

**Mixed strategies.** A linear programme over probability mixtures of portfolios (minimise t subject to Σ_k x_k V[k,s] − min_j V[j,s] ≤ t for every s, Σ x_k = 1, x ≥ 0) reaches $3,696.80M with 96.7% P20 and 3.3% P05. Real portfolios cannot be mixed (you cannot buy 96.7% of a tank company with certainty). Randomising between them is not sensible for a government, so this only shows that pure P20 is within $10.19M of the best any mixture could do. **The pure answer is the one to use.**

## 7. Value of information

Suppose the uncertainty is "which one stakeholder is right", with equal prior probability 1/5 each. The **expected value of perfect information (EVPI)** is how much lower the expected cost would be if we learned the truth *before* choosing:

  EVPI = min_k Σ_s π_s V[k,s] − Σ_s π_s min_k V[k,s].

The first term is the best expected cost when choosing now. By linearity, this is the best cost at the pooled forecast, and that portfolio is the recommended one ($54,988.55M). The second term chooses the best portfolio *after* learning s ($53,445.58M). EVPI is never negative, because choosing after seeing the answer cannot do worse. It also equals the expected regret of the best no-information choice.

**EVPI = $1,542.96M.** This is an upper bound on what *any* forecast-improving intelligence could be worth for this decision, within this candidate set. An intelligence programme costing more than that cannot pay for itself through this decision alone.

**Imperfect intelligence** (`value_of_information_by_accuracy.csv`). Model a signal that names the true stakeholder with probability q, and each of the others with probability (1−q)/4. After the signal, update by Bayes' rule and choose the best portfolio. Then average over signals:

| Accuracy q | 0.2 (noise) | 0.4 | 0.6 | 0.8 | 0.9 | 1.0 |
|---|---|---|---|---|---|---|
| Value ($M) | 0.00 | 65.31 | 310.88 | 742.46 | 1,061.86 | 1,542.96 |

Value rises convexly: a mediocre signal is worth little, because it rarely changes the decision. Only at about q = 0.8 does a signal reach roughly half the EVPI (48%).

**A different framing gives a much smaller number.** If the truth is a *blend* w ~ Dirichlet(α) and we could learn w exactly, the EVPI is $279.9M (±31.0) for α = 1, $383.4M for α = 0.5, $135.1M for α = 2 and $54.7M for α = 5. The answer depends strongly on how the uncertainty is modelled. That is itself a finding.

## 8. Break-even analysis (`breakeven_weights.csv`, `scaling_envelope.csv`)

The recommended portfolio's saving over doing nothing, by stakeholder: Executive +$70,253.88M, Intelligence +$31,026.49M, Finance +$9,575.74M, General +$16,846.27M, **Public −$5,807.63M**. The saving is affine in w too, so the set of weightings where the portfolio pays off is a half-space intersected with the simplex. Only the Public's corner lies outside it.

**Minimum weight on the "high-risk" side** (weight h on the other side, 1 − h on the Public):

| Weight placed against the Public on | Minimum h | i.e. the Public may have up to |
|---|---|---|
| Executive only | 7.64% | 92.36% |
| Intelligence only | 15.77% | 84.23% |
| General only | 25.64% | 74.36% |
| Finance only (least favourable) | 37.75% | 62.25% |
| The other four equally | 15.39% | 84.61% |

So the portfolio beats doing nothing **unless the Public is given more than 62–92% of the total weight**, with the exact threshold depending on who holds the rest. If the five are split into {Executive, Intelligence} and {Finance, General, Public} with equal weights inside each group, the low group alone already favours the portfolio (+$6,871.46M on average), so no minimum weight on the high group is needed.

**Scaling break-even.** Multiply the whole pooled path by λ. Cost is S + λ·(L·p̄), so the portfolio beats doing nothing iff λ ≥ S / (L_DN·p̄ − L_rec·p̄) = **0.3109**. That corresponds to a mean annual war probability of **6.59%**, against the pooled 21.2%. The pooled forecast would have to be about 3.2 times too high before the portfolio stopped being worth more than nothing.

A stricter question is when the *recommended* portfolio stops being the best in the set. The exact lower envelope of the 21 lines S_k + λ·a_k shows that it is best only for **λ ≥ 0.9723** (mean annual probability ≥ 20.6%). Below that, progressively leaner variants take over (P12, P07, P08, …), down to the single AD battery P06 for λ ∈ [0.144, 0.191] and doing nothing for λ < 0.144. The portfolio is clearly better than nothing over a wide range, but its exact *composition* is tuned to the pooled level.

## 9. Limitations (read before quoting any number)

1. **Regret is relative to a finite, heuristic candidate set.** All regrets, P(best), minimax and EVPI are computed against the best of 21 greedy-generated portfolios, not against true optima. A better portfolio outside the set would raise the measured regrets and could change the minimax choice. Workstream A (MILP) would supply true per-forecast optima.
2. **Region shares are Monte Carlo estimates** (200,000 draws, standard errors given). All the other quantities (minimax, EVPI with a discrete prior, break-evens, the scaling envelope) are exact given the set.
3. **The weights model only covers linear pools of the five forecasts.** The median envelope, for example, is not a weighted average year by year. True probabilities outside the convex hull of the five paths (for example above 60% in 2027) are not covered, except by the scaling analysis.
4. **Risk-neutral, undiscounted, as in the audited engine.** Regret and expected cost ignore how bad the tail is. Workstream C covers this.
5. **The value-of-information figures assume** that one of the five stakeholders is exactly right (discrete case) or that the truth is a Dirichlet blend, and that a symmetric noisy signal exists. They are upper-bound style reference points, not a costed intelligence proposal.
6. **Dirichlet priors are a modelling choice.** α was varied over {0.5, 1, 2, 5}. The headline conclusions (recommended portfolio most-often-best, small typical regret, Public the only adverse corner) held across that range. P(recommended is best) itself ranges from 43% to 56%.

## 10. Summary for a decision-maker

- The recommended portfolio is the single most robust choice in the set by *frequency of being best* (47% of uniformly random weightings; 43–56% across priors). It also has the lowest expected regret ($249M under uniform weights), which is guaranteed because it is the best in the set on the pooled forecast (section 5).
- It is **not** the minimax-regret choice. That is P20, a leaner version ($2,470M less spend, no 2030–31 diplomacy, two fewer tank companies), which caps the worst-case regret at $3,707M instead of $5,881M.
- It beats doing nothing in 99.87% of uniform weightings. It fails only if the Public's view gets more than roughly 62–92% of the weight, or if all forecasts are about 3.2 times too high.
- Perfect knowledge of which forecaster is right would be worth at most $1,543M to this decision (equal prior); a blended-truth framing puts it near $280M.
