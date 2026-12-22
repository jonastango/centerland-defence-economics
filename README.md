# Centerland: computational economics of a national defence budget

A five-year (2027–2031) defence-investment model for **Centerland**, the fictional country in the final-round case of the **Economics World Cup 2026**. The objective is to choose the portfolio of protective measures that minimises **total risk-adjusted expected economic cost** (spending plus expected war damage) under a $2,500M annual budget cap.

> **Status (22 Dec 2026): analysis complete and independently audited.** The full analysis reproduces from the atlas with one command (`python run.py`): 18/18 checks pass. Earlier v3-based results are kept in `results/stage4_v3_superseded/` as an audit trail only.
>
> This project was **not** submitted to the competition: the submission deadline was missed. It is published as an independent technical case study.

---

## What is in here

| Stage | What it does | Status |
|---|---|---|
| 1–2 | Case extraction: 25 stakeholder war forecasts, 10 procurement items, every case rule | Complete |
| 3 | **512-region Regional Atlas** built from the case maps by image analysis, independently re-verified, then adjudicated by the project owner | **Complete: v5 authoritative** |
| 4 | Expected-loss engine, budget-constrained optimiser, break-evens, five-forecast robustness and regret | **Complete on v5, audited** |
| 5–7 | Strategy decision, portfolio justification, fiscal plan | **Complete on v5, audited** |
| 8 | Independent technical audit: 34/34 checks, 3 issues found and fixed | **Complete** |

## The core model

For each year *t*, stakeholder forecast *s* and region *i*:

```
Expected loss  =  Σ_t  p_war(s,t) · d_t · Σ_i  V_i · h_i · q_i,t
Total cost     =  procurement + financing + operating costs  +  expected loss
```

- `p_war`: annual war probability, from five separate stakeholder forecasts that are never silently averaged.
- `V_i`: region value from the case table (Capital $3,300M … Mountain $50M; River $0).
- `h_i`: conditional damage probability for the region's threat zone (Very Low 10% … Very High 80%).
- `q_i,t`: residual damage factor after protective measures (stacking and timing rules from the case).
- `d_t`: diplomacy factor (×0.85 in years it is funded).

Annual war probability and regional damage probability are kept as two separate levels throughout, as the case requires.

## Headline numbers (atlas v5)

| Quantity | Value | Source |
|---|---|---|
| Regions in grid | 512 (32 × 16) | case maps |
| In-country regions (Inside or Partial) | 333 | atlas v5 |
| Total economic value | **$168,750M** | atlas v5 |
| Conditional exposure given war (Σ V·h) | **$74,875M** | atlas v5 |
| Baseline 5-year expected loss (do nothing, pooled forecast) | **$79,367.5M** | `run.py` |
| Selected portfolio: spend + expected loss | **$11,000M + $43,988.5M = $54,988.5M** | `run.py` |
| Saving vs doing nothing | **$24,379.0M (30.7%)** | `run.py` |
| Peak annual spend (cap $2,500M) | $2,486M | `run.py` |

## Atlas version history (nothing overwritten)

| Version | What changed | Exposure given war |
|---|---|---|
| v2 | First calibrated machine-assisted pass | $74,980M |
| v3 | Owner's shading clarification and 25 field observations reconciled | $74,970M |
| v4 | Independent pixel-level re-verification: 15 corrections, 13 cells flagged unresolved | $74,910M |
| **v5** | **Owner adjudicated all 13 unresolved cells** (see `data/atlas/adjudication/`) | **$74,875M** |

## Reproduce everything

```bash
pip install -r requirements.txt
python run.py          # about 10 s; recomputes every headline figure from the atlas and runs 18 checks
python -m pytest       # same, as a test
```

Outputs go to `results/stage4_7_v5/`: summary, optimiser steps, robustness by forecast, fiscal plan, and checks.

## The recommended portfolio (2027–2031)

Fighter squadron, drone factory plus 55 interceptor drones, six tank companies, two radar networks and diplomacy in 2028, 2030 and 2031. Found by greedy search under the $2,500M annual cap, then confirmed as a local optimum by local search (no add, drop, swap or retiming move improves it). It is **not** a proven global optimum. Under the most optimistic forecast (The Public), it costs more than doing nothing. That trade-off is shown in `results/stage4_7_v5/robustness_by_forecast.csv`.

## Repository layout

```
data/case_inputs/        forecasts, procurement catalogue, case-rule audit
data/atlas/              atlas_v5_512.csv (authoritative) + model input
data/atlas/history/      v3, v4 (preserved unchanged)
data/atlas/adjudication/ decision register, change logs, verification tables, unresolved-cell evidence
src/atlas_pipeline/      map calibration, boundary, feature and land classification (Stage 3)
src/atlas_verification/  independent re-verification: lattice fit, cross-map contour differencing, colour unmixing
src/model/               expected-loss engine and optimiser (v5)
src/model_v3_superseded/ the original Stage 4 scripts on atlas v3 (history; paths not maintained)
data/model_inputs/       model inputs + original ewc26_model.py (unchanged, SHA-256 3da064f8…)
run.py                   one-command reproduction
tests/                   engine tests, Stage 3 and Stage 4 validators
results/stage4_7_v5/     outputs of run.py
results/stage4_7_chatgpt_original/  the 21 Dec package as delivered (unchanged)
results/stage4_7_audit_corrections/ corrected files from the audit (factory site)
docs/                    methodology, verification, AI-assisted workflow
```

## Methods worth looking at

- **Map-to-data extraction:** detected the grid lines, fitted a regular lattice (worst residual 0.54 px), and classified every cell against the legend palette.
- **Contours by cross-map differencing:** contour lines appear on one map but not the other, so subtracting the maps isolates them, with a depth-from-edge test to reject edge noise.
- **Colour unmixing:** a translucent elevation overlay hides land type, so each pixel was solved as base colour + α·shade to recover Forest vs Rural underneath.
- **Optimisation:** greedy construction plus local search under an annual cash cap, including special instalment financing for the Western Mountain Pass.
- **Robustness:** every candidate portfolio is scored against all five stakeholder forecasts, and the reported metric is worst-case regret, not a single average.

## Data integrity rules followed

- No original dataset is overwritten. Each version is kept and every change is logged with evidence.
- The original model's verified-only gate is kept byte-identical.
- Provisional results are labelled as provisional.
- Ambiguous cells were flagged as unresolved, never guessed, until the owner decided them.

## How this was built

The project was built with AI assistance: ChatGPT and Claude, including parallel coding agents. Human judgement was required at every data decision. See [`docs/AI_ASSISTED_WORKFLOW.md`](docs/AI_ASSISTED_WORKFLOW.md) for what worked, what failed and what was checked by hand.

## Source material

The case study belongs to the Economics World Cup organisers and is not redistributed here. The map-processing scripts expect the two map pages (pp.15 and 18) extracted from the case PDF.

---
*Author: Jonas Tang. Year 13 student (Maths, Further Maths, Physics, Design & Technology).*
