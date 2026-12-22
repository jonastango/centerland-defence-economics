# EWC26 Stages 4–7: independent technical audit

**Date:** 22 December 2026
**Auditor:** Claude (project lead from 22 Dec)
**Audited package:** `chat/EWC26_Stages4_7_Final_Package` (ChatGPT, 21 Dec). The originals are untouched; corrections are in `corrected_outputs/`.
**Source of truth:** `EWC26_Stage3_Atlas_512_v5_USER_ADJUDICATED_PROVISIONAL.csv` (Atlas v5, signed off by the project owner).

## Verdict

**PASS: 34/34 checks.** Every headline figure reproduces from the source files. One documentation error was found and corrected (the factory location), which has no economic effect. Two hard-coded feasibility "passes" were replaced with computed checks, and both pass.

## What was checked

| # | Check | Result |
|---|---|---|
| 1 | The raw v5 atlas has 512 rows and 333 Inside/Partial regions; total value is $168,750M | Pass |
| 2 | Conditional exposure given war is **$74,875M**, recomputed from the raw atlas without using the model engine | Pass |
| 3 | Pooled forecast is 22.4 / 21.0 / 22.0 / 20.6 / 20.0% | Pass |
| 4 | Baseline expected loss = exposure × Σ pooled probability = **$79,367.5M**, recomputed without the engine; the engine agrees | Pass |
| 5 | All five stakeholder baselines match between the engine-free calculation and the engine | Pass |
| 6 | **The portfolio reproduces from source.** A fresh greedy optimiser run on v5 gives the same 13 steps as ChatGPT's saved result (`pooled_cap2500.pkl`) | Pass |
| 7 | Spend **$11,000M**; expected loss **$43,988.5M**; total **$54,988.5M** | Pass |
| 8 | The $2,500M annual cap holds every year (peak $2,486M) | Pass |
| 9 | Healthcare redirection is ≤ $1,000M in every year; total $3,500M | Pass |
| 10 | No payments fall after 2031 | Pass |
| 11 | Engine rule tests: 24/24 | Pass |
| 12 | The robustness table (all five forecasts plus the derived paths) reproduces to $0.1M | Pass |
| 13 | **Local search** from the greedy portfolio (add, drop, swap and retime moves) finds **no improvement**, so the portfolio is a local optimum | Pass |
| 14 | Factory S3:S4: adjacent, non-mountainous, in-country, 1 step from the Northern Airstrip, all **computed** | Pass |
| 15 | Radar centres P5 and H13 are mountainous in v5; H12 correctly not used | Pass |

Full machine-readable results: `audit/audit_checks.json`.

## Findings and corrections

1. **The optimiser result was not reproducible from the package.** ChatGPT's finalise script loads a saved result (`pooled_cap2500.pkl`), and the code that produced it was not included. *Fix:* the optimiser (`code/optimise_stage4.py` with the engine's `greedy`) is now in this package. Rerunning it reproduces the saved result exactly.
2. **The factory location was inconsistent.** The code and the feasibility check used **S3:S4**, but the item list, summary JSON and report text said **T3:T4**. T3 is the Northern Airstrip itself, so T3:T4 is wrong. *Fix:* S3:S4 is used throughout `corrected_outputs/`. Economic effect: $0, because the model applies no value adjustment for the factory site.
3. **Two feasibility checks were hard-coded to pass:** the factory's distance to the airport and the H12 radar replacement. *Fix:* both are now computed from the atlas (checks 14 and 15), and both pass.
4. **Note, not an error:** S4 is the Oil Refinery region (Industrial). The case's factory rule (two adjacent non-mountainous regions within 8 steps of an airstrip) does not exclude it.

## Limits that remain (disclose, don't hide)

- The portfolio is the best found by greedy search plus local search. It is a local optimum, not a proven global optimum.
- The equal-weight pooled forecast is an analytical choice. Under the Public's forecast, the portfolio costs more than doing nothing ($18,536.4M vs $12,728.8M).
- The model is undiscounted. Indirect, political and environmental effects are not monetised.
- Atlas v5 rests on the project owner's sign-off, not independent third-party verification.

## Reproduce

```
cd audit
python3 audit_rerun.py    # baseline + fresh greedy run vs the saved result
python3 audit_checks.py   # 27 checks incl. engine-free recomputation and local search
python3 audit_fix.py      # computed factory/radar feasibility checks (total 34)
```
The scripts were run in a flat working folder: the engine, optimiser and scripts side by side, with `inputs/`, `outputs/` and ChatGPT's outputs in `chatgpt_outputs/`. Making this package run with a single command from its own layout is the first Stage 11 repository task.
