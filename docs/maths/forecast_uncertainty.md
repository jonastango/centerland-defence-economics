# Workstream B: forecast uncertainty and decision theory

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
