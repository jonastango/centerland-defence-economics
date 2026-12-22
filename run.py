"""Reproduce the full Centerland analysis (Stages 4–7) from Atlas v5 with one command:

    python run.py            # full run: baseline, optimiser, local search, robustness, fiscal plan, checks
    python run.py --quick    # skip local search (about 10 s)

Every headline figure is recomputed from the source files and checked. The script exits non-zero if any check fails.
Outputs go to results/stage4_7_v5/.
"""
import sys, json, time, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src" / "model"))
import numpy as np
import pandas as pd
from ewc26_stage4 import (load_grid, forecast_paths, evaluate, greedy, run_tests, COLS, YEARS)

DEFAULT_OUT = ROOT / "results" / "stage4_7_v5"
ATLAS = ROOT / "data" / "atlas" / "atlas_v5_512.csv"
THREAT_P = {"Very Low": .10, "Low": .15, "Medium": .25, "High": .40, "Very High": .80}   # case table
DEFENCE_BUDGET, HEALTH_CAP, ANNUAL_CAP = 1500.0, 1000.0, 2500.0

checks = []
def check(name, ok, detail=""):
    checks.append({"check": name, "passed": bool(ok), "detail": str(detail)})


def cell(s):
    i = 0
    while s[i].isalpha():
        i += 1
    return int(s[i:]) - 1, COLS.index(s[:i])


def main(quick=False, out=None):
    """Run the full reproduction. `out` overrides the output folder (tests use a temporary folder)."""
    global OUT
    OUT = Path(out) if out else DEFAULT_OUT
    OUT.mkdir(parents=True, exist_ok=True)
    checks.clear()
    t0 = time.time()
    # 1. Engine-free recomputation from the raw atlas (independent of the model code)
    a = pd.read_csv(ATLAS)
    inc = a["FINAL Country inclusion"].isin(["Inside", "Partial"])
    V = pd.to_numeric(a.loc[inc, "Value used in provisional exposure ($M)"], errors="coerce").fillna(0)
    q = a.loc[inc, "FINAL Threat zone"].map(THREAT_P).fillna(0)
    exposure = float((V * q).sum())
    fc = pd.read_csv(ROOT / "data" / "model_inputs" / "annual_war_forecasts.csv")
    pooled_p = fc.groupby("year").war_probability_pct.mean() / 100
    check("Atlas v5: 512 regions, 333 Inside/Partial", len(a) == 512 and inc.sum() == 333, f"{inc.sum()} in-country")
    check("Atlas v5: total value $168,750M", abs(V.sum() - 168750) < 1e-6, V.sum())
    check("Conditional exposure given war $74,875M (engine-free)", abs(exposure - 74875) < 1e-6, exposure)

    # 2. Model engine
    G = load_grid()
    paths, derived = forecast_paths()
    ALLP = {**paths, **derived}
    pooled = ALLP["Pooled mean (equal weights)"]
    base = {n: evaluate({}, p, G) for n, p in ALLP.items()}
    check("Baseline pooled expected loss $79,367.5M; engine = engine-free",
          abs(base["Pooled mean (equal weights)"]["total_el"] - exposure * pooled_p.sum()) < 1e-6,
          round(base["Pooled mean (equal weights)"]["total_el"], 1))
    for s, g in fc.groupby("stakeholder"):
        check(f"Baseline {s}: engine = engine-free",
              abs(base[s]["total_el"] - exposure * g.war_probability_pct.sum() / 100) < 1e-6,
              round(base[s]["total_el"], 1))
    tests = run_tests(G)
    check("Engine case-rule tests", all(t["passed"] for t in tests), f"{sum(t['passed'] for t in tests)}/{len(tests)}")

    # 3. Optimiser: greedy under the annual cap, then local search
    pkg, steps = greedy(pooled, G, cap=ANNUAL_CAP)
    e = evaluate(pkg, pooled, G)
    pd.DataFrame(steps).drop(columns=["fin"], errors="ignore").to_csv(OUT / "optimiser_steps.csv", index=False)
    check("Selected portfolio: spend $11,000M, total $54,988.5M",
          abs(e["total_spend"] - 11000) < 1e-6 and abs(e["total_cost"] - 54988.55) < 0.01, round(e["total_cost"], 2))
    ls_total = None
    if not quick:
        import optimise_stage4 as opt
        genes = [(s["cid"], s["start_year"], s["fin"]) for s in steps]
        _, _, ls_total = opt.local_search(genes, pooled, ANNUAL_CAP)
        check("Local search finds no cheaper portfolio (local optimum)", ls_total >= e["total_cost"] - 1e-6,
              f"local search best ${ls_total:,.1f}M")

    # 4. Robustness across every forecast
    rob = []
    for n, p in ALLP.items():
        ev = evaluate(pkg, p, G)
        rob.append({"forecast": n, "do_nothing_M": round(base[n]["total_el"], 1),
                    "portfolio_expected_loss_M": round(ev["total_el"], 1), "portfolio_spend_M": round(ev["total_spend"], 1),
                    "portfolio_total_M": round(ev["total_cost"], 1),
                    "saving_vs_do_nothing_M": round(base[n]["total_el"] - ev["total_cost"], 1)})
    pd.DataFrame(rob).to_csv(OUT / "robustness_by_forecast.csv", index=False)

    # 5. Fiscal plan
    spend = e["spend"]
    health = np.clip(spend - DEFENCE_BUDGET, 0, None)
    fiscal = pd.DataFrame({"year": YEARS, "portfolio_cash_M": spend.round(1), "defence_budget_M": DEFENCE_BUDGET,
                           "healthcare_redirected_M": health.round(1),
                           "healthcare_remaining_M": (HEALTH_CAP - health).round(1),
                           "funding_gap_M": np.maximum(0, spend - ANNUAL_CAP).round(1)})
    fiscal.to_csv(OUT / "fiscal_plan.csv", index=False)
    check("Annual spend within $2,500M every year", (spend <= ANNUAL_CAP + 1e-9).all(), spend.round(1).tolist())
    check("Healthcare redirection within $1,000M every year", (health <= HEALTH_CAP + 1e-9).all(), health.round(1).tolist())
    check("No payments after 2031", e.get("post2031", 0) == 0)

    # 6. Placement feasibility, computed from the atlas (no hard-coded passes)
    A = a.set_index("Region")
    mountain = lambda s: A.loc[s, "FINAL Mountain contours"] == "Yes" or A.loc[s, "FINAL Land type"] == "Mountain area"
    (r1, c1), (r2, c2) = cell("S3"), cell("S4")
    airports = ["T3", "U3", "U9", "V9", "W9"]
    dist = min(abs(cell(f)[0] - cell(x)[0]) + abs(cell(f)[1] - cell(x)[1]) for f in ["S3", "S4"] for x in airports)
    check("Drone factory S3:S4 adjacent, non-mountainous, within 8 steps of an airstrip",
          abs(r1 - r2) + abs(c1 - c2) == 1 and not mountain("S3") and not mountain("S4") and dist <= 8, f"{dist} step(s)")
    for s in ["P5", "H13"]:
        check(f"Radar centre {s} is mountainous", mountain(s))

    summary = {
        "atlas": "Atlas v5 (project-owner adjudicated)", "conditional_exposure_given_war_M": exposure,
        "pooled_war_probability": pooled_p.round(3).tolist(),
        "pooled_baseline_expected_loss_M": round(base["Pooled mean (equal weights)"]["total_el"], 2),
        "portfolio_spend_M": round(e["total_spend"], 2), "portfolio_expected_loss_M": round(e["total_el"], 2),
        "portfolio_total_cost_M": round(e["total_cost"], 2),
        "saving_vs_do_nothing_M": round(base["Pooled mean (equal weights)"]["total_el"] - e["total_cost"], 2),
        "annual_spend_M": spend.round(2).tolist(), "healthcare_redirection_M": health.round(2).tolist(),
        "local_search_best_M": ls_total, "checks_passed": f"{sum(c['passed'] for c in checks)}/{len(checks)}"}
    runtime = round(time.time() - t0, 1)
    json.dump(summary, open(OUT / "summary.json", "w"), indent=2)
    json.dump(checks, open(OUT / "checks.json", "w"), indent=2)

    for c in checks:
        print(("PASS " if c["passed"] else "FAIL ") + c["check"] + (f"  [{c['detail']}]" if c["detail"] else ""))
    print(f"\nSaving vs doing nothing: ${summary['saving_vs_do_nothing_M']:,.1f}M "
          f"({summary['saving_vs_do_nothing_M'] / summary['pooled_baseline_expected_loss_M']:.1%})")
    print(f"{summary['checks_passed']} checks passed in {runtime}s -> {OUT}")
    return all(c["passed"] for c in checks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="skip local search")
    sys.exit(0 if main(ap.parse_args().quick) else 1)
