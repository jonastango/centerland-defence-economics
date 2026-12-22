# The defence–healthcare trade-off: efficient frontier, shadow prices and pricing an unpriced good

**Question.** The recommended portfolio (the MILP-proven optimum, $51,207.71M) spends $2,490M every year. The defence budget is $1,500M, so $990M a year is taken from healthcare: $4,950M over five years, 99% of the $5,000M available. The case objective (spend + expected war loss) gives healthcare money no value of its own, so the optimiser treats it as free. How much defence value does that healthcare money actually buy, and at what point would a decision-maker who values healthcare stop redirecting it?

**Short answer** (every number is in `results/healthcare_tradeoff/`):

- With **no** healthcare money (H = 0), the best portfolio found costs **$55,382.00M**. With all of it (H = 1000), it costs **$51,207.71M**. So the $4,950M of healthcare money lowers total risk-adjusted cost by **$4,174.29M**. On average each $1 redirected avoids **$1.85** of expected war loss, a net gain of **$0.84** after paying the $1.
- The marginal value never falls below $1 on the grid. On every $100M-a-year segment, one extra $1 of healthcare money avoids between **$1.50 and $2.45** of expected loss (point estimates). Over the last segment (H = 900 → 1000), the "shadow price" is **$1.60 of loss avoided per $1 redirected** (net **$0.60**). In the case objective, then, redirecting is justified right up to the cap. The optimiser stops at $990M a year only because nothing can be added profitably within the last $10M a year. Drones are the cheapest item, but they need the $600M factory.
- If each $1 of healthcare is worth **v** dollars of social value (an extension, not a case rule), the optimal total redirection is **H\*(1) = H\*(1.25) = $4,950M** (proven optimal at v = 1.25), **H\*(1.5) = $3,832M** (gap $2.29M) and **H\*(2) = $1,790M** (proven optimal). So the recommendation holds unless healthcare is valued at somewhere between 1.25 and 1.5 times face value.

Code: `src/analysis/healthcare_tradeoff/`. Tests: `tests/test_healthcare_tradeoff.py`. Reproduce: see §10.

---

## 1. What the case says

The case gives Centerland a $1,500M annual defence budget and adds:

> "The government has also allocated $1 billion per year to build new hospitals and expand healthcare services … If necessary, some or all of this funding could be redirected towards national defence."

The Minister of Finance "prefers to keep additional defence spending to a minimum, particularly given the importance of the planned improvements to healthcare services."

So the annual cash cap is $1,500M + H, where H ∈ [0, 1000] is how much healthcare money we allow ourselves to take. The engine and `run.py` use H = 1000 (cap $2,500M). The case's objective counts spending and expected war loss, but it puts **no number on the hospitals that are not built**. This document measures that trade-off. It does not decide it.

## 2. Opportunity cost

The **opportunity cost** of a choice is the value of the best alternative you give up. Money has no cost "in itself". Its cost is what else it could have done.

- Spending $1 of the *defence budget* on defence has, inside the model, an opportunity cost of $1 (the objective counts every dollar spent). The case gives the defence budget no alternative use.
- Spending $1 of *healthcare money* on defence costs the $1 **plus** the hospitals and services it would have paid for. The case does not price those. In the objective, "spend + loss", the healthcare dollar costs exactly the same as a defence dollar. The objective counts it as spending, but gives the forgone healthcare no extra value.

**Misconception:** "the optimiser treats healthcare money as free." Not quite. It treats it as costing exactly its face value ($1), like any other dollar. What it ignores is the *extra* social value of the healthcare that is lost. Whether that extra value is zero, $0.25 or $1 per dollar is a value judgement the case leaves to the decision-maker. §6 shows how the answer depends on it.

## 3. The efficient frontier

Define, for each healthcare limit H,

$$f(H) = \min_{\text{portfolios } x}\ \big[\text{spend}(x) + \text{expected loss}(x)\big] \quad\text{subject to}\quad \text{cash}_t(x) \le 1500 + H \ \text{ for every year } t,$$

with all the engine's rules (siting, overlap, timing, financing). Plotting f(H) against the healthcare money actually used gives the **efficient frontier**: for each amount of healthcare given up, the lowest total cost achievable. A point *above* the frontier is **inefficient**, because you could get a lower cost with the same healthcare money. A point *below* it is unattainable.

Two properties follow straight from the definition:

1. **f is non-increasing in H.** Raising H only relaxes a constraint. Every portfolio feasible at H is still feasible at H′ > H, so the minimum cannot rise. (A test checks this on the computed frontier.)
2. **f need not be convex or smooth.** Items come in lumps (a fighter squadron costs $1,500M, an AD battery $400M, a drone $20M), so an extra $100M of headroom can unlock a big item or nothing at all. That is why the marginal values in §5 jump about rather than falling smoothly. For an LP, the frontier would be convex and the marginal values would fall steadily ("diminishing returns"). For a MILP that is not guaranteed.

**What counts as "healthcare used".** The healthcare money actually redirected in year t is h_t = max(0, cash_t − 1500), and over five years R = Σ h_t. The cap allows up to 5H, but the optimum may use less (for example 4,950 of 5,000 at H = 1000).

## 4. How the frontier was computed

**Reuse, not rewrite.** The Workstream A builder `analysis.milp.model.build_model(cs, p, G, cap=…)` already takes the annual cap as a parameter (default 2500). This workstream calls it with `cap = 1500 + H`. **No line of `src/analysis/milp/` was changed.** At H = 1000 the recommended portfolio, with its binaries fixed, gives $51,207.71M, equal to `evaluate()` (`test_recommended_reproduced_at_H1000`). The same model at H = 900 rejects that portfolio, because it spends $2,490M a year.

**Solver protocol.** For each H ∈ {0, 100, …, 1000}: tier-2 choice set (every feasible window), the Workstream A valid inequalities (`tighten`, computed under that cap), HiGHS with `threads=1` and a 600 s limit. The warm start is the cheapest of: the recommended portfolio, the greedy benchmark and every solution already found at another H. Each one is first **repaired** to the new cap (drop the item, or switch the cash/instalment choice, with the smallest cost rise per $M of overflow removed) and then improved by a simple local descent.

**Honest outcome.** No tier-2 cap solve reached proven optimality in 600 s. Every one stopped at the time limit, with gaps between the incumbent and the solver's lower bound of $48M–$577M. Three further steps tightened both sides without changing what is proven:

1. **Polishing (better incumbents).** The items used by any solution found (7 AD windows, 1 fighter, 15 tank windows, 4 radars, 4 hardening cells, 55 drone cells) form a small menu. The MILP re-solved on that menu (≤ 300 s each) found cheaper portfolios at 9 of the 11 H values, for example $51,502.45M instead of $51,669.92M at H = 900. These are genuine tier-2-feasible portfolios, checked by the engine. The restricted solve proves nothing about tier 2, so its bound is not used.
2. **Monotone bounds.** Because f is non-increasing, a proven lower bound at H′ is also a lower bound at every H ≤ H′. Each point uses the largest bound to its right.
3. **Valuation bounds (a Lagrangian-type argument).** The valuation MILPs in §6 solved much more easily (two to proven optimality). If B_v is a proven lower bound on min [C + (v − 1)R], then every portfolio feasible at H has R ≤ 5H, so its cost satisfies C ≥ B_v − (v − 1)·5H. This bound cut the H = 1000 gap from $48.45M to **$12.50M**, and slightly helped at H = 800.

Workstream A had already proven the H = 1000 portfolio globally optimal (gap 0, 631 s, `results/milp/tier2_summary.json`). This workstream's own certificate for that point is the weaker $12.50M gap.

## 5. Results: frontier and marginal value

### 5.1 The frontier (`results/healthcare_tradeoff/frontier.csv`)

| H ($M/yr) | Cap | Best total cost | Spend | Expected loss | Healthcare used (5 yr) | Proven lower bound | Gap |
|---|---|---|---|---|---|---|---|
| 0 | 1,500 | $55,382.00M | $7,472M | $47,910.00M | $0M | $55,127.19M | $254.81M (0.46%) |
| 100 | 1,600 | $54,796.62M | $7,922M | $46,874.62M | $422M | $54,517.52M | $279.10M (0.51%) |
| 200 | 1,700 | $54,448.01M | $8,286M | $46,162.01M | $791.5M | $54,091.70M | $356.31M (0.65%) |
| 300 | 1,800 | $53,856.44M | $8,992M | $44,864.44M | $1,492M | $53,499.37M | $357.07M (0.66%) |
| 400 | 1,900 | $53,306.03M | $9,430M | $43,876.03M | $1,930M | $53,158.92M | $147.11M (0.28%) |
| 500 | 2,000 | $52,879.12M | $9,910M | $42,969.12M | $2,410M | $52,805.59M | $73.53M (0.14%) |
| 600 | 2,100 | $52,531.51M | $10,442M | $42,089.51M | $2,942M | $52,369.12M | $162.39M (0.31%) |
| 700 | 2,200 | $52,203.42M | $10,878M | $41,325.42M | $3,378M | $51,997.43M | $206.00M (0.39%) |
| 800 | 2,300 | $51,766.15M | $11,432M | $40,334.15M | $3,932M | $51,571.73M | $194.42M (0.38%) |
| 900 | 2,400 | $51,502.45M | $11,962M | $39,540.45M | $4,462M | $51,413.10M | $89.35M (0.17%) |
| 1000 | 2,500 | **$51,207.71M** | $12,450M | $38,757.71M | **$4,950M** | $51,195.21M | $12.50M (0.02%) |

The "best total cost" column is an upper bound (a real portfolio achieves it) and the lower-bound column is proven. So the true frontier lies in a band at most $357M wide, under 0.7% of the cost. The greedy benchmark ($54,988.55M, $3,500M of healthcare) lies well **above** the frontier. Already at H = 100 ($422M of healthcare) the frontier is cheaper ($54,796.62M). With slightly less healthcare money than greedy used (H = 700, $3,378M), it costs $52,203.42M, which is $2,785.13M less. *Interpretation:* the greedy portfolio was inefficient, not merely expensive.

![Frontier](../../results/healthcare_tradeoff/frontier.png)

### 5.2 Marginal value and shadow price

In a linear program, every constraint has a **shadow price** (its dual value): how much the optimum improves if the constraint is relaxed by one unit. A MILP has no exact dual, because of the lumps. So the marginal value is measured as a **finite difference** between neighbouring frontier points:

$$\text{loss avoided per \$1} = -\frac{\Delta(\text{expected loss})}{\Delta R},\qquad \text{net saving per \$1} = -\frac{\Delta(\text{total cost})}{\Delta R}.$$

Wherever the defence budget is fully used ($7,500M at every point except H = 0 and H = 200), extra spend equals extra healthcare, so net saving = loss avoided − 1.

| Segment (H) | Extra healthcare | Loss avoided per $1 | Net saving per $1 | Net saving per $1 of annual cap: range allowed by the gaps |
|---|---|---|---|---|
| 0 → 100 | $422M | 2.45 | 1.39 | 0.66 – 1.73 |
| 100 → 200 | $369.5M | 1.93 | 0.94 | 0.14 – 1.41 |
| 200 → 300 | $700.5M | 1.85 | 0.84 | 0.47 – 1.90 |
| 300 → 400 | $438M | 2.26 | 1.26 | 0.39 – 1.40 |
| 400 → 500 | $480M | 1.89 | 0.89 | 0.56 – 1.00 |
| 500 → 600 | $532M | 1.65 | 0.65 | 0.55 – 1.02 |
| 600 → 700 | $436M | 1.75 | 0.75 | 0.33 – 1.07 |
| 700 → 800 | $554M | 1.79 | 0.79 | 0.46 – 1.26 |
| 800 → 900 | $530M | 1.50 | 0.50 | 0.14 – 0.71 |
| 900 → 1000 | $488M | **1.60** | **0.60** | 0.41 – 0.61 |

(`results/healthcare_tradeoff/marginal_value.csv`, `marginal_value.png`.) The last column uses the proven bounds: the true optimum falls by at least $(LB_a − UB_b)$ and at most $(UB_a − LB_b)$ across a segment, divided by the 5 × $100M of extra cap.

**Shadow price at the current H = 1000.** Exactly at H = 1000 the cap is slack by $10M a year (spend $2,490M), so one more $1 of cap is worth **$0** locally. Over the last $100M-a-year segment, each $1 of healthcare redirected avoided **$1.60** of expected war loss (net $0.60). Measured per $1 of extra annual-cap money, the value is $0.59, and the gaps allow anything from $0.41 to $0.61.

**Where does the marginal value fall below $1?** Nowhere in [0, 1000]. Every segment's point estimate is at least $1.50 avoided per $1, and the proven lower edge of the net saving is positive on every segment. So the true frontier strictly falls everywhere: extra healthcare money always avoids more than the extra dollars spent. At face value (v = 1), therefore, the case objective justifies redirecting all of it, and the $50M left unused is an integer effect, not a sign of saturation. *Interpretation:* "diminishing returns" are visible but mild. The first $100M a year is worth about $2.45 per $1, the last about $1.50–$1.60.

**Misconception:** "a shadow price of $1.60 means the next $1 will save $1.60." It is an average over a $100M-a-year step of a lumpy function. The next single dollar may save nothing (it buys no item), and the next $400M may save much more than 400 × $1.60.

## 6. Pricing an unpriced good: H\*(v)  *(extension, not a case rule)*

When a good has no market price (here, the hospitals not built), a standard technique is to **make the value explicit as a parameter** and show how the decision depends on it. Suppose each $1 of healthcare spending is worth **v** dollars of social value (v ≥ 1: at least its cost). Redirecting $1 then costs v dollars: the $1 already counted in spend, plus (v − 1) of lost extra value. The objective becomes

$$\min\ \text{spend} + \text{expected loss} + (v-1)\sum_t h_t,\qquad h_t \ge \text{cash}_t - 1500,\ h_t \ge 0,\ \text{cash}_t \le 2500.$$

This is still an exact MILP. Because v − 1 ≥ 0 and h_t appears only in the minimised objective, the solver pushes each h_t down to max(0, cash_t − 1500), which is exactly the healthcare used (`test_valuation_term_exact` checks this against the engine on two portfolios). It is solved directly, with no grid, so the years may be uneven.

| v (value of $1 of healthcare) | H\*(v): healthcare redirected, 5 yr (avg/yr) | by year 2027–2031 | Total cost (case objective) | Valued objective | Proven bound | Status |
|---|---|---|---|---|---|---|
| 1.00 (case) | **$4,950M** ($990M) | 990 every year | $51,207.71M | $51,207.71M | $51,195.21M | gap $12.50M (Workstream A: 0) |
| 1.25 | **$4,950M** ($990M) | 990 every year | $51,207.71M | $52,445.21M | $52,445.21M | **optimal**, 241 s |
| 1.50 | **$3,832M** ($766.4M) | 934, 534, 988, 688, 688 | $51,658.03M | $53,574.03M | $53,571.73M | gap $2.29M, 601 s |
| 2.00 | **$1,790M** ($358M) | 934, 34, 754, 34, 34 | $53,058.93M | $54,848.93M | $54,848.93M | **optimal**, 459 s |

(`results/healthcare_tradeoff/valuation_h_star.csv`.) How to read it:

- **Up to v = 1.25 the recommendation does not change.** This is proven: no portfolio gives a lower "spend + loss + 0.25 × healthcare" than the recommended one. Valuing healthcare 25% above face value is not enough to justify giving any of it back.
- **Between v = 1.25 and 1.5 the answer starts to change.** This matches §5.2, where the last segments of the frontier are worth about $1.50–$1.60 per $1. At v = 1.5 it is optimal to hand back $1,118M over five years for $450M more total cost. At v = 2, $3,160M is handed back for $1,851M more.
- **Uneven years.** At v = 1.5 and 2 the redirected money is concentrated in 2027 and 2029, the years when the fighter, ADs and tanks are bought (2027) and the drone purchase falls due (2029). A uniform annual cap cannot do this. That is why the v = 1.5 and v = 2 points sit *below* the uniform-cap frontier in the figure. They are not contradictions: the frontier answers "best cost with at most H every year", while H\*(v) answers "best trade-off with any yearly split".
- Restricted to the uniform-cap grid, the same rule would give H = 1000 for v ≤ 1.5 and H = 100 ($422M) for v = 2 (`frontier_grid_H`). That is a cruder answer, because uniform caps waste flexibility.

*Interpretation:* the defensible statement for a decision-maker is conditional. "If you value healthcare at no more than 1.25 times its cost, take all of it. At 1.5 times, take about $3.8bn. At 2 times, about $1.8bn." The model cannot say which v is right. That is a political and ethical judgement (health outcomes per dollar, equity, the Minister's stated priority).

## 7. How the portfolio changes as money tightens

`results/healthcare_tradeoff/composition_matrix.csv` lists every item at every point (blank = not bought). Main patterns:

- **Kept at every level, even H = 0:** the fighter squadron Q3:Z12 (2027, instalments), AD battery E10:G12 and tank companies F10:G11 and H14:I15. These are the highest-value protection per dollar.
- **The big switch is between H = 900 and H = 1000.** At every H ≤ 900 the best portfolio uses the **drone factory (2027) plus about 41 drones (bought 2029, instalments)**. Only at H = 1000 does it drop factory and drones for **four more AD batteries** (M8:O10, J8:L10, AA2:AC4, G14:I16) and hardening. *Interpretation:* drones are the "budget" aerial protection (30% at $20M each, but nothing until 2029). With the full $2,500M a year, the optimiser can afford ADs that protect from 2027.
- **Radars** come in as money allows: none at H = 0, M2:S8 from H = 100, the second radar E10:K16 from H = 400.
- **Tanks and hardening** fill the remaining headroom: 3–8 tank companies and 0–3 hardened cells, varying with how the lumps fit.
- **Never bought at any H or v:** the Western Mountain Pass and diplomacy.
- Counts by kind for each H are in `frontier.csv` (`n_fighter`, `n_ad`, …). At H = 0: 1 fighter, 1 AD, 5 tanks, 0 radars, factory + 41 drones. At H = 1000: 1 fighter, 6 AD, 7 tanks, 2 radars, 3 hardening.

Because the lower H points have small gaps but are not proven optimal, other portfolios of almost the same cost may exist. Item-level details at a single H should be read as "a best-known portfolio", not "the unique optimum".

## 8. Validation

- **Engine agreement.** Every one of the 30 saved solves (11 tier-2 frontier, 3 tier-2 valuation, 2 tier-1, 14 polish) was decoded into an engine package and re-evaluated with `evaluate()`. The largest |MILP objective − engine| is **$2.3 × 10⁻⁹M** (`summary.json`), against a required $0.01M. The tests re-do this from the saved decisions.
- **Feasibility.** For each point: no identical overlap (`identical_overlap`), `portfolios.placement_problems` empty, every annual cash ≤ 1500 + H, no payments after 2031, and every rule of `decode.feasibility_report` (fighter runway, tank terrain, radar on mountain, AD centre, drone/factory timing, WMP and factory years).
- **Frontier properties.** The best costs and the proven bounds are both non-increasing in H, healthcare used ≤ 5H, and the H = 1000 row reproduces $51,207.71M.
- **pytest:** `tests/test_healthcare_tradeoff.py` (40 tests, about 50 s), and the full suite still passes.

## 9. Limitations and open questions

1. **Not every point is proven optimal.** Gaps run up to $357M (0.66%) at H = 200–300. The marginal values in §5.2 are differences of upper bounds, so a single segment's slope is uncertain (see the range column), although the qualitative conclusions (always > $1 at face value, mildly diminishing) hold across the ranges. Longer runs, or more valuation solves (which bound the frontier from below), would narrow the band.
2. **Runtime.** All the solves together took about 3 hours of single-thread time (10,922 s), far above the ≤ 10-minute guideline. All solutions are cached in `results/healthcare_tradeoff/points*/`, and `run_tradeoff.py summary` rebuilds every output from them in about a minute.
3. **Uniform annual cap.** The frontier uses the same H in every year, as the case's "$1 billion per year" suggests. If healthcare money could be moved between years, the frontier would be lower (§6 shows this).
4. **Single forecast.** Pooled mean only. Under a more pessimistic forecast the marginal value of defence money rises, and under The Public's forecast it falls.
5. **v is a constant.** Treating every healthcare dollar as worth the same v ignores that the first hospital is probably worth more than the last, and that health benefits have their own timing and uncertainty. The model is undiscounted, like the engine.
6. **Healthcare redirection only.** "Additional funding beyond this amount" (the case says it would be "considerably more difficult") is not modelled.
7. **The v threshold is bracketed, not pinned down.** The recommendation changes somewhere between v = 1.25 and v = 1.5. A bisection on v would locate it.

## 10. Reproduce

```bash
# frontier (tier 2; ~11 min per point; can be split across processes, results are cached per point)
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py frontier --Hs 1000 900 800 700 600 500 400 300 200 100 0 --time-limit 600
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py valuation --vs 1.25 1.5 2.0 --time-limit 600
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py frontier --tier tier1 --Hs 1000 900 --time-limit 600   # companion
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py freeze_polish        # restricted menu from the solutions found
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py frontier --tier polish --time-limit 300
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py valuation --tier polish --vs 1.25 1.5 2.0 --time-limit 300
python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py summary              # CSVs, summary.json, PNGs (~1 min)
python3 -m pytest tests/test_healthcare_tradeoff.py -q
```

All solves use HiGHS through PuLP with `threads=1` and `random_seed=0`. Times were measured on a shared 2-core machine and will vary. With a different machine or time limit, the incumbents and bounds (not the method) may differ slightly.
