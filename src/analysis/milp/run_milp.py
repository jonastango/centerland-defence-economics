"""Workstream A runner: solve the portfolio MILP in tiers, validate against the engine, write results/milp/.

Usage (from the worktree root):
    python3 -I src/analysis/milp/run_milp.py tier1          # greedy's own menu      (~5 min)
    python3 -I src/analysis/milp/run_milp.py tier2          # every feasible window  (time-limited)
    python3 -I src/analysis/milp/run_milp.py agreement      # 50 random portfolios: MILP objective vs evaluate()
    python3 -I src/analysis/milp/run_milp.py tier2_early_drones   # sensitivity: engine-permissive drone timing
    python3 -I src/analysis/milp/run_milp.py lp_bounds      # LP-relaxation bounds with/without strengthening
    python3 -I src/analysis/milp/run_milp.py summary        # combine into comparison + summary JSON
Options: --time-limit SECONDS (default 1200), --n-random N (default 50), --seed S (default 20261222).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "analysis.milp"

import numpy as np
import pandas as pd

from analysis.milp import choice_set as CS
from analysis.milp import decode as DC
from analysis.milp import model as MD
from analysis.milp import solve as SV
from analysis.milp.engine_bridge import CAP, POOLED, REF_TOTAL, RESULTS, E, YEARS, greedy_portfolio, load
from analysis.milp.random_portfolios import random_assignment

TIERS = {"tier1": CS.tier1, "tier2": CS.tier2, "tier2_early_drones": CS.tier2_early_drones}


def _engine_summary(pkg: dict, p, G) -> dict:
    ev = E.evaluate(pkg, p, G)
    return dict(total_cost=ev["total_cost"], total_spend=ev["total_spend"], total_el=ev["total_el"],
                annual_spend=ev["spend"].tolist(), annual_el=ev["el"].tolist())


def _write_solution(name: str, pkg: dict, p, G) -> None:
    pd.DataFrame(DC.describe(pkg)).to_csv(RESULTS / f"{name}_solution.csv", index=False)


def run_tier(tier: str, time_limit: float, tighten: bool = True) -> dict:
    """Build and solve one tier; decode, re-evaluate with the engine and check every rule."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    G, P = load()
    p = P[POOLED]
    greedy_pkg = greedy_portfolio(p, G)
    cs = TIERS[tier](G)
    t0 = time.time()
    m = MD.build_model(cs, p, G, cap=CAP)
    if tighten:
        MD.tighten(m)
    build_s = time.time() - t0
    a_greedy = DC.assignment_from_pkg(greedy_pkg, cs)
    missing = DC.in_model(a_greedy, m)
    greedy_fixed = SV.evaluate_fixed(m, a_greedy) if not missing else None
    warm, warm_name = a_greedy, "greedy"
    prev = RESULTS / "tier1_solution_assignment.json"
    if tier.startswith("tier2") and prev.exists():                     # best known tier-1 optimum as the starting incumbent
        a1 = _load_assignment(prev)
        a1 = DC.assignment_from_pkg(DC.pkg_from_assignment(a1, CS.tier1(G)), cs)
        if SV.evaluate_fixed(m, a1)["objective"] < greedy_fixed["objective"]:
            warm, warm_name = a1, "tier1 optimum"
    res = SV.solve(m, time_limit=time_limit, warm=warm, log_path=RESULTS / f"{tier}_highs.log")
    a = DC.assignment_from_solution(m)
    pkg = DC.pkg_from_assignment(a, cs)
    eng = _engine_summary(pkg, p, G)
    feas = DC.feasibility_report(pkg, p, G, CAP)
    feas["merged_drone_encoding_same_total"] = bool(abs(E.evaluate(DC.merge_drones(pkg), p, G)["total_cost"] - eng["total_cost"]) < 1e-6)
    _write_solution(tier, pkg, p, G)
    _save_assignment(a, RESULTS / f"{tier}_solution_assignment.json")
    out = dict(tier=tier, choice_set=cs.name, tightened=tighten, problem_size=m.stats, build_seconds=build_s, warm_start=warm_name,
               solver=res, milp_objective=res["objective"], engine=eng,
               milp_minus_engine=res["objective"] - eng["total_cost"], feasibility=feas,
               greedy_in_model=not missing, greedy_missing=missing,
               greedy_milp_objective=greedy_fixed["objective"] if greedy_fixed else None,
               greedy_engine_objective=E.evaluate(greedy_pkg, p, G)["total_cost"],
               improvement_vs_reference=REF_TOTAL - eng["total_cost"])
    (RESULTS / f"{tier}_summary.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps({k: out[k] for k in ("tier", "milp_objective", "milp_minus_engine", "improvement_vs_reference")}, default=str))
    print(json.dumps(res, default=str))
    return out


def _save_assignment(a: dict, path: Path) -> None:
    path.write_text(json.dumps(dict(b=sorted([list(k) for k in a["b"]]), fac=a["fac"], wmp=a["wmp"], dip=sorted(a["dip"]))))


def _load_assignment(path: Path) -> dict:
    d = json.loads(path.read_text())
    return dict(b={(k, int(j), int(y), bool(f)) for k, j, y, f in d["b"]}, fac=tuple(d["fac"]) if d["fac"] else None,
                wmp=tuple(d["wmp"]) if d["wmp"] else None, dip=set(d["dip"]))


def run_agreement(n: int, seed: int, tier: str = "tier2") -> pd.DataFrame:
    """MILP objective with all binaries fixed (LP in the continuous variables) versus evaluate(), on n random
    feasible portfolios plus the greedy portfolio."""
    G, P = load()
    p = P[POOLED]
    cs = TIERS[tier](G)
    m = MD.build_model(cs, p, G, cap=CAP)
    MD.tighten(m)                      # check the model exactly as it is solved (with the valid inequalities)
    rng = np.random.default_rng(seed)
    rows = []
    portfolios = [("greedy (recorded portfolio)", DC.assignment_from_pkg(greedy_portfolio(p, G), cs))]
    portfolios += [(f"random {i + 1}", random_assignment(rng, cs, p, G, CAP)) for i in range(n)]
    for name, a in portfolios:
        pkg = DC.pkg_from_assignment(a, cs)
        ev = E.evaluate(pkg, p, G)
        fx = SV.evaluate_fixed(m, a)
        n_drones = sum(1 for k in a["b"] if k[0] == "drone")
        rows.append(dict(portfolio=name, n_decisions=len(a["b"]) + len(a["dip"]) + (a["fac"] is not None) + (a["wmp"] is not None),
                         n_drones=n_drones, diplomacy_years=len(a["dip"]), wmp=a["wmp"] is not None, factory=a["fac"] is not None,
                         engine_total=ev["total_cost"], milp_total=fx["objective"],
                         abs_diff=abs(fx["objective"] - ev["total_cost"]) if fx["objective"] is not None else None,
                         engine_spend=ev["total_spend"], peak_year_spend=float(ev["spend"].max()),
                         max_cash_diff=float(np.max(np.abs(np.array(fx["cash"]) - ev["spend"]))) if fx["cash"] else None,
                         status=fx["status"]))
    df = pd.DataFrame(rows)
    RESULTS.mkdir(parents=True, exist_ok=True)
    df.to_csv(RESULTS / f"agreement_random_portfolios_{tier}.csv", index=False)
    print(df[["portfolio", "engine_total", "milp_total", "abs_diff"]].to_string())
    print("max |MILP - engine| =", df.abs_diff.max())
    return df


def run_summary() -> dict:
    """Combine tier results into results/milp/summary.json and comparison_with_greedy.csv."""
    G, P = load()
    p = P[POOLED]
    tiers = {t: json.loads((RESULTS / f"{t}_summary.json").read_text()) for t in TIERS if (RESULTS / f"{t}_summary.json").exists()}
    pkgs = {}
    for t, sm in tiers.items():                       # recompute everything engine-side from the saved decisions
        cs = TIERS[t](G)
        pkgs[t] = DC.pkg_from_assignment(_load_assignment(RESULTS / f"{t}_solution_assignment.json"), cs)
        sm["choice_set"] = cs.name
        sm["engine"] = _engine_summary(pkgs[t], p, G)
        sm["feasibility"] = DC.feasibility_report(pkgs[t], p, G, CAP)
        sm["milp_minus_engine"] = sm["milp_objective"] - sm["engine"]["total_cost"]
    greedy_pkg = greedy_portfolio(p, G)
    rows = [dict(portfolio="greedy + local search (recorded)", **{k: v for k, v in _engine_summary(greedy_pkg, p, G).items() if k != "annual_el"})]
    for t, s in tiers.items():
        rows.append(dict(portfolio=f"MILP {t} ({s['choice_set']})", **{k: v for k, v in s["engine"].items() if k != "annual_el"},
                         milp_objective=s["milp_objective"], dual_bound=s["solver"]["dual_bound"],
                         gap_abs=s["solver"]["gap_abs"], gap_rel=s["solver"]["gap_rel"], solver_status=s["solver"]["highs_model_status"],
                         solve_seconds=s["solver"]["wall_seconds"], nodes=s["solver"]["nodes"]))
    comp = pd.DataFrame(rows)
    for col in ("total_cost", "total_spend", "total_el"):
        comp[f"{col}_minus_greedy"] = comp[col] - comp.loc[0, col]
    comp["total_cost_change_pct_vs_greedy"] = 100 * comp["total_cost_minus_greedy"] / comp.loc[0, "total_cost"]
    comp["saving_vs_do_nothing"] = E.evaluate({}, p, G)["total_el"] - comp["total_cost"]
    for i, y in enumerate(YEARS):
        comp[f"spend_{y}"] = comp.annual_spend.map(lambda v: round(v[i], 2))
    comp.drop(columns=["annual_spend"]).to_csv(RESULTS / "comparison_with_greedy.csv", index=False)
    # item-level differences, greedy versus best MILP solution
    best = "tier2" if "tier2" in tiers else "tier1"   # main reading; tier2_early_drones is a sensitivity variant
    g = pd.DataFrame(DC.describe(greedy_pkg)).assign(portfolio="greedy")
    b = pd.read_csv(RESULTS / f"{best}_solution.csv").assign(portfolio=f"MILP {best}")
    key = ["kind", "where", "year", "financing"]
    mg = g.merge(b, on=key, how="outer", indicator=True, suffixes=("_g", "_m"))
    mg["in"] = mg["_merge"].map({"left_only": "greedy only", "right_only": f"MILP {best} only", "both": "both"})
    mg[key + ["in"]].sort_values(["in", "kind", "where"]).to_csv(RESULTS / "portfolio_differences.csv", index=False)
    rob = []
    for name, pp in P.items():
        row = dict(forecast=name, do_nothing=round(E.evaluate({}, pp, G)["total_el"], 2),
                   greedy_total=round(E.evaluate(greedy_pkg, pp, G)["total_cost"], 2))
        for t, pk in pkgs.items():
            row[f"milp_{t}_total"] = round(E.evaluate(pk, pp, G)["total_cost"], 2)
        row[f"milp_{best}_minus_greedy"] = round(row[f"milp_{best}_total"] - row["greedy_total"], 2)
        rob.append(row)
    pd.DataFrame(rob).to_csv(RESULTS / "robustness_by_forecast.csv", index=False)
    agree = {}
    for f in RESULTS.glob("agreement_random_portfolios_*.csv"):
        d = pd.read_csv(f)
        agree[f.stem] = dict(n=len(d), max_abs_diff=float(d.abs_diff.max()), all_within_0_01=bool((d.abs_diff < 0.01).all()),
                             max_cash_diff=float(d.max_cash_diff.max()))
    summary = dict(reference_total=REF_TOTAL, tiers={t: dict(problem_size=s["problem_size"], solver=s["solver"],
                   engine_total=s["engine"]["total_cost"], milp_minus_engine=s["milp_minus_engine"], feasibility=s["feasibility"],
                   greedy_milp_objective=s["greedy_milp_objective"], improvement_vs_reference=s["improvement_vs_reference"],
                   warm_start=s["warm_start"], choice_set=s["choice_set"], tightened=s.get("tightened"),
                   engine_annual_spend=s["engine"]["annual_spend"], engine_spend=s["engine"]["total_spend"],
                   engine_expected_loss=s["engine"]["total_el"]) for t, s in tiers.items()},
                   best_tier=best, agreement=agree)
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    print(comp.drop(columns=["annual_spend"]).to_string())
    return summary


def run_lp_bounds() -> dict:
    """LP-relaxation lower bound of each tier before and after the valid-inequality strengthening."""
    import pulp
    G, P = load()
    p = P[POOLED]
    out = {}
    for t, fn in TIERS.items():
        m = MD.build_model(fn(G), p, G, cap=CAP)
        m.prob.solve(pulp.HiGHS(msg=False, mip=False, threads=1))
        before = pulp.value(m.prob.objective)
        MD.tighten(m)
        m.prob.solve(pulp.HiGHS(msg=False, mip=False, threads=1))
        out[t] = dict(lp_bound_plain=before, lp_bound_tightened=pulp.value(m.prob.objective))
    (RESULTS / "lp_relaxation_bounds.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=[*TIERS, "agreement", "summary", "lp_bounds"])
    ap.add_argument("--time-limit", type=float, default=1200.0)
    ap.add_argument("--n-random", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261222)
    ap.add_argument("--agreement-tier", default="tier2")
    ap.add_argument("--no-tighten", action="store_true", help="skip the valid-inequality strengthening")
    a = ap.parse_args()
    if a.what in TIERS:
        run_tier(a.what, a.time_limit, tighten=not a.no_tighten)
    elif a.what == "agreement":
        run_agreement(a.n_random, a.seed, a.agreement_tier)
    elif a.what == "lp_bounds":
        run_lp_bounds()
    else:
        run_summary()


if __name__ == "__main__":
    main()
