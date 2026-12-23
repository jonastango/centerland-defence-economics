# Centerland: computational economics of a national defence budget

A five-year (2027–2031) defence-investment model for **Centerland**, the fictional country in the final-round case of the **Economics World Cup 2026**. The task: choose the portfolio of protective measures that minimises **total risk-adjusted expected economic cost** (spending plus expected war damage) under a $2,500M annual budget cap.

> **Status (22 Dec 2026): technical analysis complete.** `python run.py` reproduces the headline result from the raw data (19/19 checks), and **251 automated tests** run on every change (GitHub Actions).
>
> This project was **not** submitted to the competition: the submission deadline was missed. It is published as an independent technical case study.

---

## Result in one paragraph

The **proven-optimal portfolio** (mixed-integer linear programming, optimality gap 0) costs **$51,207.7M** over five years: **$12,450M** of spend plus **$38,757.7M** of expected war loss. That is **35.5% below doing nothing** ($79,367.5M) and **6.9% below** the portfolio found by the original greedy heuristic ($54,988.6M). It buys a fighter squadron, six air-defence batteries, seven tank companies, two radar networks and hardening of three high-value regions, all in 2027 and all on instalments. It also has the **lowest worst-case cost (CVaR95)** of every portfolio tested, under every stakeholder forecast. Its weaknesses are stated openly: it is the wrong choice if war is very unlikely (The Public's forecast), and it redirects 99% of the available healthcare money.

## Headline numbers

| Quantity | Value | Where it comes from |
|---|---|---|
| Regions / in-country regions | 512 / 333 | Atlas v5 (`data/atlas/`) |
| Conditional exposure given war (Σ V·h) | $74,875M | Atlas v5, recomputed engine-free in `run.py` |
| Do nothing: 5-year expected loss (pooled forecast) | $79,367.5M | `run.py` |
| **Recommended (MILP optimum): spend + expected loss** | **$12,450M + $38,757.7M = $51,207.7M** | `run.py`, `results/milp/` |
| Greedy benchmark (original method) | $54,988.6M | `run.py` |
| Saving vs doing nothing | **$28,159.8M (35.5%)** | `run.py` |
| Annual spend (cap $2,500M) | $2,490M every year | `results/stage4_7_v5/fiscal_plan.csv` |

## The core model

For each year *t*, stakeholder forecast *s* and region *i*:

```
Expected loss  =  Σ_t  p_war(s,t) · d_t · Σ_i  V_i · h_i · r_i,t
Total cost     =  procurement + financing + operating costs  +  expected loss
```

- `p_war`: annual war probability from five conflicting stakeholder forecasts.
- `V_i`: region value from the case table.
- `h_i`: conditional damage probability for the region's threat zone (10–80%).
- `r_i,t`: residual damage after protection. The strongest aerial system counts (not additive); radar adds 10 points; tanks multiply by 0.65; hardening halves the damage.
- `d_t`: 0.85 in years diplomacy is funded.

War probability and regional damage probability are kept as separate levels throughout.

## Analysis

Each analysis has a plain-English maths explainer in `docs/maths/`.

| Analysis | Question | Key result | Explainer |
|---|---|---|---|
| **Exact optimisation (MILP)** | Is the portfolio the best possible? | The greedy result was only a local optimum. The MILP proves $51,207.7M optimal (gap 0, 10,349 binaries) | [`milp.md`](docs/maths/milp.md) |
| **Forecast uncertainty** | What if we don't know which stakeholder to believe? | Best in about **74.5%** of random stakeholder weightings. Worst-case regret is $6.0bn (if The Public is right). A minimax-regret MILP cuts that to about $5.0bn for $1.2bn more expected cost. Perfect information would be worth about **$1.8bn** | [`forecast_uncertainty.md`](docs/maths/forecast_uncertainty.md) |
| **Monte Carlo risk** | How bad can it get, not just on average? | **CVaR95 $133bn**, against $155bn for the greedy portfolio and $244bn for doing nothing. The portfolio costs more than doing nothing only in worlds where war causes no damage (30%) | [`monte_carlo.md`](docs/maths/monte_carlo.md) |
| **Sensitivity** | Which assumptions drive the answer? | The war forecast explains about **90%** of the variance (Sobol). The result holds at every discount rate, and fails only if war risk falls below 0.31× the pooled forecast, effectiveness falls below 0.28×, or costs rise 3.3× | [`sensitivity.md`](docs/maths/sensitivity.md) |
| **Defence vs healthcare** | Is redirecting healthcare money worth it? | Each $1 redirected avoids **$1.50–$2.45** of expected war loss on every segment. Full redirection stays optimal unless $1 of healthcare is valued above about **$1.25–1.50** | [`healthcare_tradeoff.md`](docs/maths/healthcare_tradeoff.md) |
| **Oil offer** | Should Centerland reopen the refinery for $350M a year? | Spending the oil revenue on defence (cap $2.85bn) lowers the proven optimum to **$50.5bn**, $0.68bn (1.3%) less. We recommend rejecting the offer anyway because of the 83% referendum, with that price made explicit | [`oil_offer.md`](docs/maths/oil_offer.md) |
| **Testing** | Does the code implement the case rules? | 251 tests: case-rule unit tests, data integrity, property-based tests, regression, CI | [`testing.md`](docs/maths/testing.md) |

## Reproduce

```bash
pip install -r requirements.txt
python run.py          # about 15 s: recomputes the headline figures from the atlas, 19 checks
python -m pytest -q    # full test suite (about 3 min)
```

Each analysis has its own runner in `src/analysis/<name>/`. The MILP solves take minutes each; their saved solutions and solver logs are in `results/`.

## Atlas version history (nothing overwritten)

| Version | What changed | Exposure given war |
|---|---|---|
| v2 | First calibrated machine-assisted pass | $74,980M |
| v3 | Owner's shading clarification and 25 field observations reconciled | $74,970M |
| v4 | Independent pixel-level re-verification: 15 corrections, 13 cells flagged unresolved | $74,910M |
| **v5** | **Owner adjudicated all 13 unresolved cells** | **$74,875M** |

## Repository layout

```
run.py                     one-command reproduction of the headline result
data/atlas/                atlas v5 (authoritative), history v3/v4, adjudication evidence
data/model_inputs/         model inputs + original ewc26_model.py (unchanged, SHA-256 3da064f8…)
data/portfolios/           the recommended portfolio (MILP optimum) as plain rows
src/atlas_pipeline/        map → data: grid calibration, boundary, land classification
src/atlas_verification/    independent re-verification (lattice fit, contour differencing, colour unmixing)
src/model/                 expected-loss engine + greedy/local-search optimiser
src/portfolios/            canonical portfolio definitions shared by all analyses
src/analysis/milp/         exact optimisation (PuLP + HiGHS)
src/analysis/forecast_uncertainty/  weight space, regret, minimax regret, EVPI
src/analysis/monte_carlo/  loss-distribution simulation, VaR/CVaR, correlated damage
src/analysis/sensitivity/  tornado, Sobol, discounting, break-evens
src/analysis/healthcare_tradeoff/   efficient frontier, shadow prices
src/analysis/oil_offer/    the oil-revenue budget case
tests/                     251 tests (+ CI in .github/workflows/)
results/                   every output, including superseded results kept for audit
docs/maths/                explainers;  docs/ methodology, audit, AI workflow
```

## Limitations (stated, not hidden)

- "Optimal" means optimal within the modelled choice set, on the pooled (equal-weight) forecast, under the case's rules. Two per-forecast solves and the minimax solve stopped at time limits; their gaps are reported.
- The model is risk-neutral and undiscounted, and damages are independent across regions, as the case specifies. Monte Carlo and sensitivity analysis test what happens when these assumptions change.
- Healthcare money has no price in the case objective. The trade-off analysis shows when that matters.
- Atlas v5 rests on the project owner's adjudication of 13 ambiguous cells, not on third-party verification.

## How this was built

Built with AI assistance (ChatGPT, then Claude as technical lead using parallel coding agents, each on its own Git branch). Every agent result was independently re-verified before merging, and every data judgement call was made by the author. See [`docs/AI_ASSISTED_WORKFLOW.md`](docs/AI_ASSISTED_WORKFLOW.md) for what worked and what failed, including the missed deadline.

## Source material

The case study belongs to the Economics World Cup organisers and is not redistributed. The map-processing scripts expect the two map pages (pp.15 and 18) extracted from the case PDF.

---
*Author: Jonas Tang. Year 13 student (Maths, Further Maths, Physics, Design & Technology).*
