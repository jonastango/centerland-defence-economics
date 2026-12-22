# Stage 11: technical deepening (agent workstreams)

**Lead:** Claude. **Owner:** Jonas Tang. **Started:** 22 Dec 2026.
**Goal:** make the analysis rigorous: provable optimality, explicit uncertainty, risk measures, sensitivity and full test coverage. There are no presentation or publication outputs until this is finished.

## Ground rules for every workstream (non-negotiable)

1. **Do not modify** `src/model/ewc26_stage4.py`, `src/model/optimise_stage4.py`, anything in `data/`, `run.py`, or anything in `results/` outside your own folder. The engine and data are the audited source of truth.
2. Put new code in `src/analysis/<workstream>/`, tests in `tests/test_<workstream>*.py`, outputs in `results/<workstream>/`, and an explainer in `docs/maths/<workstream>.md`.
3. **Import the engine; never re-implement case rules.** Use `load_grid`, `forecast_paths`, `evaluate`, `candidates`, `greedy` from `src/model/ewc26_stage4.py`. If your method needs its own formulation (for example the MILP), you must prove that it agrees with `evaluate()` to within $0.01M on the audited portfolio and on random portfolios.
4. **Reference figures** (must be reproduced, not changed): exposure given war $74,875M; pooled baseline expected loss $79,367.5M; selected portfolio spend $11,000M, expected loss $43,988.55M, total $54,988.55M; annual spend [2486, 2478.5, 2478.5, 1778.5, 1778.5].
5. **No invented numbers.** Every figure in your docs must come from code in your workstream and appear in your `results/` outputs.
6. **Honesty:** state the assumptions and limits of each method. Mark interpretations as interpretations.
7. Code quality: type hints, docstrings, small functions, deterministic seeds, and runtime ≤ about 10 minutes on 2 CPU cores.
8. The explainer `docs/maths/<workstream>.md` is written for a strong A-level Maths/Further Maths/Physics student with no economics background. Build from first principles, explain what each method is, why it is used here and what the results mean, and point out common misconceptions.
9. Commit on your branch with clear messages. Do not push. Finish with a short report: what you built, the key numerical results, test status, limitations and open questions.

## Workstreams

| ID | Name | Folder |
|---|---|---|
| A | Exact optimisation (MILP) | `src/analysis/milp/` |
| B | Forecast uncertainty and decision theory | `src/analysis/forecast_uncertainty/` |
| C | Monte Carlo risk and tail measures | `src/analysis/monte_carlo/` |
| D | Global sensitivity analysis | `src/analysis/sensitivity/` |
| E | Test suite and continuous integration | `tests/`, `.github/workflows/` |

## Case facts all workstreams rely on (from the case study; already encoded in the engine)

- Expected loss in year t = p_t × d_t × Σ_i V_i × q_i × (residual factors). Here d_t = 0.85 if diplomacy is funded that year, else 1.
- Aerial protection: AD 40%, fighter 50%, drone 30%, +10 percentage points in radar coverage. Only the strongest aerial system counts on a region. Tank: ×0.65, not on mountain or river regions. WMP: 5/10/15% over its first three years. Hardening halves damage on one region.
- Annual cash cap is $2,500M ($1,500M defence budget plus up to $1,000M redirected from healthcare). Instalments carry 10% one-time interest. The model is undiscounted.
