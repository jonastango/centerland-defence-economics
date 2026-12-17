"""Budget-constrained benchmark portfolios (PROVISIONAL). Usage: python3 -I run_stage4_constrained.py"""
import sys, pathlib, json, time; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from ewc26_stage4 import *
G = load_grid(); paths, derived = forecast_paths(); ALLP = {**paths, **derived}
RUNS = [(n, 2500.0) for n in list(paths) + ["Pooled mean (equal weights)"]] + [("Pooled mean (equal weights)", 1500.0), ("Pooled mean (equal weights)", 1850.0)]
CAPLAB = {2500.0: "cap $2,500M/yr (budget + full healthcare redirect)", 1500.0: "cap $1,500M/yr (defence budget only)", 1850.0: "cap $1,850M/yr (budget + oil revenue)"}
PORT = {}; steps = []; t0 = time.time()
for name, cap in RUNS:
    pkg, ch = greedy(ALLP[name], G, cap=cap); key = f"{name} | {CAPLAB[cap]}"; PORT[key] = (pkg, cap)
    for c in ch: steps.append({"designed on path": name, "budget cap": CAPLAB[cap], **c})
    print(key, len(ch), round(time.time() - t0, 1), flush=True)
pd.DataFrame(steps).to_csv(OUT / "15_budget_constrained_portfolios_PROVISIONAL.csv", index=False)
rows = []; fis = []
for key, (pkg, cap) in {"Do nothing": ({}, None), **PORT}.items():
    for ename, p in ALLP.items():
        e = evaluate(pkg, p, G)
        rows.append({"portfolio": key, "evaluated on path": ename, "spend $M": round(e["total_spend"], 1), "expected loss $M": round(e["total_el"], 1), "total risk-adjusted cost $M": round(e["total_cost"], 1)})
    e = evaluate(pkg, ALLP["Pooled mean (equal weights)"], G)
    for i, y in enumerate(YEARS):
        s = e["spend"][i]
        fis.append({"portfolio": key, "year": y, "spend $M": round(s, 1), "within $1,500M budget $M": round(min(s, 1500), 1), "healthcare redirect needed (no oil) $M": round(min(1000, max(0, s - 1500)), 1),
                    "healthcare redirect needed (with oil) $M": round(min(1000, max(0, s - 1850)), 1), "unused budget $M": round(max(0, 1500 - s), 1), "post-2031 payments $M": e["post2031"] if i == 4 else 0})
R = pd.DataFrame(rows)
R["regret $M"] = R["total risk-adjusted cost $M"] - R.groupby("evaluated on path")["total risk-adjusted cost $M"].transform("min")
R.to_csv(OUT / "16_budget_constrained_robustness_PROVISIONAL.csv", index=False)
pd.DataFrame(fis).to_csv(OUT / "17_budget_constrained_fiscal_PROVISIONAL.csv", index=False)
mr = R[R["evaluated on path"].isin(list(paths))].groupby("portfolio")["regret $M"].agg(["max", "mean"]).round(1).sort_values("max")
mr.to_csv(OUT / "16b_constrained_regret_summary_PROVISIONAL.csv")
print(mr.to_string()); print("runtime", round(time.time() - t0, 1))
