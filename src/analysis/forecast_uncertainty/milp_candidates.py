"""Per-forecast MILP optima for the forecast-uncertainty refresh (22 Dec, after the MILP optimum).

For each war-probability path (the five stakeholder forecasts, plus the median envelope) this module solves
Workstream A's tier-2 MILP *unchanged* (``analysis.milp.model.build_model`` + ``tighten`` + ``solve``) with that
path in place of the pooled one. Nothing in the MILP's logic is re-written here; only the path ``p`` passed to
``build_model`` differs.

Each solve:
  * is warm-started from the cheapest *known* portfolio on that path (engine-evaluated), chosen among the new
    recommended portfolio, the greedy benchmark, Workstream B's 21 greedy candidates, Workstream A's saved
    tier-1 / tier-2 solutions and the per-forecast optima already found in this run;
  * runs HiGHS with threads=1 and a time limit (default 600 s);
  * records objective, dual bound, absolute / relative gap, status, nodes and wall time honestly;
  * is decoded to an engine package, re-evaluated with ``evaluate()`` (must agree to $0.01M) and checked for
    feasibility (``identical_overlap``, ``portfolios.placement_problems``, the $2,500M cap, no post-2031 payments
    and Workstream A's full ``feasibility_report``).

The low envelope (min) equals The Public's path year by year and the high envelope (max) equals the Executive's,
so those two are not solved separately: they are recorded as aliases.

Usage (from the worktree root):
    python3 -I src/analysis/forecast_uncertainty/milp_candidates.py                      # all paths, 600 s each
    python3 -I src/analysis/forecast_uncertainty/milp_candidates.py --forecast "The Public" --time-limit 300
    python3 -I src/analysis/forecast_uncertainty/milp_candidates.py --force             # re-solve existing ones
    python3 -I src/analysis/forecast_uncertainty/milp_candidates.py --minimax           # tier-2 minimax regret
Outputs: results/forecast_uncertainty_v2/milp/<slug>_{summary.json,assignment.json,solution.csv,highs.log}.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
for _p in (str(HERE), str(SRC)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np            # noqa: E402
import pandas as pd           # noqa: E402

from analysis.milp import choice_set as CS     # noqa: E402
from analysis.milp import decode as DC         # noqa: E402
from analysis.milp import model as MD          # noqa: E402
from analysis.milp import solve as SV          # noqa: E402
from analysis.milp.engine_bridge import CAP, E, RESULTS as MILP_RESULTS  # noqa: E402
from fu_engine import ROOT, STAKEHOLDERS, CostFunction, all_paths, rebuild_pkg  # noqa: E402
import portfolios as PF       # noqa: E402

OUT = ROOT / "results" / "forecast_uncertainty_v2"
MILP_OUT = OUT / "milp"
V1_CACHE = ROOT / "results" / "forecast_uncertainty" / "candidate_portfolios.json"
DEFAULT_FORECASTS = ["Minister of Finance", "The General", "Median of five", "Intelligence Director",
                     "Defence Industry Executive", "The Public"]
ALIASES = {"Low envelope (min)": "The Public", "High envelope (max)": "Defence Industry Executive"}
TOL = 0.01   # $M agreement required between MILP objective and evaluate()


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


# ------------------------------------------------------------------------------------------ assignments I/O
def save_assignment(a: dict, path: Path) -> None:
    path.write_text(json.dumps(dict(b=sorted([list(k) for k in a["b"]]), fac=a["fac"], wmp=a["wmp"],
                                    dip=sorted(a["dip"]))))


def load_assignment(path: Path) -> dict:
    d = json.loads(path.read_text())
    return dict(b={(k, int(j), int(y), bool(f)) for k, j, y, f in d["b"]},
                fac=tuple(d["fac"]) if d["fac"] else None, wmp=tuple(d["wmp"]) if d["wmp"] else None,
                dip=set(d["dip"]))


# ------------------------------------------------------------------------------------------ known portfolios
def known_portfolios(G: dict, cs2: CS.ChoiceSet) -> list[tuple[str, dict]]:
    """Every portfolio already known (engine packages), used only to choose warm starts."""
    out: list[tuple[str, dict]] = [("Recommended (MILP optimum, pooled)", PF.recommended(G)),
                                   ("Greedy benchmark", PF.greedy_benchmark(G))]
    if V1_CACHE.exists():
        for d in json.load(open(V1_CACHE)):
            cf = CostFunction.from_dict(d)
            if cf.genes or cf.drones:
                out.append((f"v1 {cf.name}", rebuild_pkg(cf, G)))
    for tier, fn in (("tier1", CS.tier1), ("tier2", CS.tier2)):
        f = MILP_RESULTS / f"{tier}_solution_assignment.json"
        if f.exists():
            out.append((f"Workstream A {tier}", DC.pkg_from_assignment(load_assignment(f), fn(G))))
    for f in sorted(MILP_OUT.glob("*_assignment.json")):
        out.append((f"MILP optimum {f.stem.replace('_assignment', '')}", DC.pkg_from_assignment(load_assignment(f), cs2)))
    return out


def best_warm_start(m: MD.MilpModel, cs: CS.ChoiceSet, p: np.ndarray, G: dict,
                    known: list[tuple[str, dict]]) -> tuple[str, dict, float, list[dict]]:
    """Cheapest known portfolio on path p that the model can represent; its MILP objective must match evaluate()."""
    rows = []
    for name, pkg in known:
        total = E.evaluate(pkg, p, G)["total_cost"]
        try:
            a = DC.assignment_from_pkg(pkg, cs)
            ok = not DC.in_model(a, m)
        except (KeyError, ValueError):
            a, ok = None, False
        rows.append(dict(portfolio=name, engine_total=total, representable=ok, a=a))
    rows.sort(key=lambda r: r["engine_total"])
    for r in rows:
        if r["representable"]:
            fx = SV.evaluate_fixed(m, r["a"])
            if fx["objective"] is not None and abs(fx["objective"] - r["engine_total"]) < TOL:
                return r["portfolio"], r["a"], r["engine_total"], [{k: v for k, v in x.items() if k != "a"} for x in rows]
    raise RuntimeError("no representable warm start found")


# ------------------------------------------------------------------------------------------ feasibility
def feasibility(pkg: dict, p: np.ndarray, G: dict) -> dict:
    """Engine rules + the canonical placement rules from src/portfolios."""
    rep = DC.feasibility_report(pkg, p, G, CAP)
    rows = pd.DataFrame(DC.describe(pkg))
    placed = rows[rows.kind.isin(["ad", "fighter", "tank", "radar", "hardening"])] if len(rows) else rows
    probs = PF.placement_problems(placed, G) if len(placed) else []
    ev = E.evaluate(pkg, p, G)
    rep.update(placement_problems=probs, placement_ok=not probs,
               identical_overlap_free=not E.identical_overlap(pkg),
               annual_spend=[round(float(x), 4) for x in ev["spend"]],
               post2031=float(ev.get("post2031", 0)))
    rep["all_ok"] = all(v for k, v in rep.items() if isinstance(v, bool))
    return rep


# ------------------------------------------------------------------------------------------ one solve
def solve_forecast(name: str, G: dict, time_limit: float = 600.0, force: bool = False, log=print) -> dict:
    """Solve the tier-2 MILP for one named path; write and return its summary."""
    MILP_OUT.mkdir(parents=True, exist_ok=True)
    s = slug(name)
    summ_path = MILP_OUT / f"{s}_summary.json"
    if summ_path.exists() and not force:
        log(f"[{name}] already solved -> {summ_path.name} (use --force to re-solve)")
        return json.loads(summ_path.read_text())
    p = np.asarray(all_paths()[name], float)
    cs = CS.tier2(G)
    t0 = time.time()
    m = MD.build_model(cs, p, G, cap=CAP)
    MD.tighten(m)
    build_s = time.time() - t0
    warm_name, warm_a, warm_total, warm_table = best_warm_start(m, cs, p, G, known_portfolios(G, cs))
    log(f"[{name}] built in {build_s:.0f}s; warm start = {warm_name} (${warm_total:,.2f}M); solving <= {time_limit:.0f}s")
    res = SV.solve(m, time_limit=time_limit, warm=warm_a, log_path=MILP_OUT / f"{s}_highs.log")
    a = DC.assignment_from_solution(m)
    pkg = DC.pkg_from_assignment(a, cs)
    ev = E.evaluate(pkg, p, G)
    feas = feasibility(pkg, p, G)
    save_assignment(a, MILP_OUT / f"{s}_assignment.json")
    pd.DataFrame(DC.describe(pkg)).to_csv(MILP_OUT / f"{s}_solution.csv", index=False)
    rec_total = E.evaluate(PF.recommended(G), p, G)["total_cost"]
    out = dict(forecast=name, path=p.tolist(), choice_set=cs.name, time_limit_s=time_limit, threads=1,
               build_and_tighten_seconds=round(build_s, 1), problem_size={k: v for k, v in m.stats.items()
                                                                          if k not in ("L_E", "L_Y")},
               warm_start=warm_name, warm_start_total_M=warm_total,
               solver=res, objective_M=res["objective"], dual_bound_M=res["dual_bound"],
               gap_abs_M=res["gap_abs"], gap_rel=res["gap_rel"], status=res["highs_model_status"],
               proven_optimal=bool(res["gap_abs"] <= 0.01 + 1e-9),
               engine_total_M=ev["total_cost"], engine_spend_M=ev["total_spend"], engine_el_M=ev["total_el"],
               milp_minus_engine_M=res["objective"] - ev["total_cost"],
               agrees_with_engine=bool(abs(res["objective"] - ev["total_cost"]) < TOL),
               feasibility=feas, recommended_total_on_this_path_M=rec_total,
               recommended_excess_over_optimum_M=rec_total - ev["total_cost"],
               warm_start_candidates=warm_table[:8])
    summ_path.write_text(json.dumps(out, indent=2, default=str))
    log(f"[{name}] obj ${res['objective']:,.2f}M bound ${res['dual_bound']:,.2f}M gap ${res['gap_abs']:,.2f}M "
        f"({res['highs_model_status']}, {res['wall_seconds']:.0f}s); engine diff {out['milp_minus_engine_M']:.2e}; "
        f"feasible={feas['all_ok']}")
    return out


def solve_minimax_regret(G: dict, time_limit: float = 600.0, force: bool = False, log=print) -> dict:
    """Minimax-regret portfolio over the WHOLE tier-2 choice set (not just the candidate list).

    Uses Workstream A's model unchanged as the description of feasible portfolios and their exposures, and only
    replaces the objective: minimise t subject to, for every stakeholder s,
        sum_t cash_t + sum_t p_s,t (Y_t - 0.15 Z_t) - OPT_s <= t,
    where OPT_s is the per-forecast MILP incumbent found above. Y_t and Z_t (exposure after WMP, and its
    diplomacy part) do not depend on p, so one model serves all five forecasts. The state variables are only
    pushed towards the best protection state when that helps; the decoded portfolio's regret is therefore
    re-computed with evaluate(), and that engine figure is what is reported. If an OPT_s is not proven optimal,
    the regret at s is measured against the incumbent (a lower bound on the true regret)."""
    import pulp
    summ_path = OUT / "minimax_regret_milp_summary.json"
    if summ_path.exists() and not force:
        return json.loads(summ_path.read_text())
    paths = all_paths()
    sols = load_solutions(G)
    opt = {s: sols[s][0]["objective_M"] for s in STAKEHOLDERS}
    cs = CS.tier2(G)
    t0 = time.time()
    m = MD.build_model(cs, paths["Pooled mean (equal weights)"], G, cap=CAP)
    MD.tighten(m)
    t = m.prob.add_variable("max_regret", 0)
    spend = pulp.lpSum(m.cash.values())
    for s in STAKEHOLDERS:
        ps = paths[s]
        m.prob += (spend + pulp.lpSum(float(ps[i]) * (m.Y[y] - (1 - MD.DIP_FACTOR) * m.Z[y]) for i, y in enumerate(m.Y))
                   - opt[s] <= t), f"regret_{slug(s)}"
    m.prob.setObjective(pulp.lpSum([t]))
    build_s = time.time() - t0
    # warm start: the candidate with the smallest engine max regret among the known portfolios
    best = None
    for name, pkg in known_portfolios(G, cs) + [(f"MILP optimum {s}", sols[s][1]) for s in STAKEHOLDERS]:
        r = max(E.evaluate(pkg, paths[s], G)["total_cost"] - opt[s] for s in STAKEHOLDERS)
        try:
            a = DC.assignment_from_pkg(pkg, cs)
        except (KeyError, ValueError):
            continue
        if not DC.in_model(a, m) and (best is None or r < best[0]):
            best = (r, name, a)
    log(f"[minimax] built in {build_s:.0f}s; warm start = {best[1]} (max regret ${best[0]:,.2f}M)")
    res = SV.solve(m, time_limit=time_limit, warm=best[2], log_path=OUT / "minimax_regret_milp_highs.log")
    a = DC.assignment_from_solution(m)
    pkg = DC.pkg_from_assignment(a, cs)
    reg = {s: E.evaluate(pkg, paths[s], G)["total_cost"] - opt[s] for s in STAKEHOLDERS}
    save_assignment(a, OUT / "minimax_regret_milp_assignment.json")
    pd.DataFrame(DC.describe(pkg)).to_csv(OUT / "minimax_regret_milp_solution.csv", index=False)
    out = dict(objective_M=res["objective"], dual_bound_M=res["dual_bound"], gap_abs_M=res["gap_abs"],
               status=res["highs_model_status"], solve_seconds=res["wall_seconds"], nodes=res["nodes"],
               time_limit_s=time_limit, build_seconds=round(build_s, 1), warm_start=best[1],
               warm_start_max_regret_M=best[0], engine_regret_by_stakeholder_M=reg,
               engine_max_regret_M=max(reg.values()), opt_used_M=opt,
               engine_pooled_total_M=E.evaluate(pkg, paths["Pooled mean (equal weights)"], G)["total_cost"],
               engine_spend_M=E.evaluate(pkg, paths["The Public"], G)["total_spend"],
               feasibility=feasibility(pkg, paths["Pooled mean (equal weights)"], G))
    summ_path.write_text(json.dumps(out, indent=2, default=str))
    log(f"[minimax] obj ${res['objective']:,.2f}M bound ${res['dual_bound']:,.2f}M ({res['highs_model_status']}, "
        f"{res['wall_seconds']:.0f}s); engine max regret ${out['engine_max_regret_M']:,.2f}M")
    return out


def load_solutions(G: dict) -> dict[str, tuple[dict, dict]]:
    """{forecast name: (summary, engine package)} for every saved per-forecast solve."""
    cs = CS.tier2(G)
    out = {}
    for f in sorted(MILP_OUT.glob("*_summary.json")):
        sm = json.loads(f.read_text())
        a = load_assignment(MILP_OUT / f"{slug(sm['forecast'])}_assignment.json")
        out[sm["forecast"]] = (sm, DC.pkg_from_assignment(a, cs))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--forecast", action="append", help="path name (repeatable); default: five stakeholders + median")
    ap.add_argument("--time-limit", type=float, default=600.0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--minimax", action="store_true", help="only solve the tier-2 minimax-regret MILP "
                    "(needs the five stakeholder solves)")
    a = ap.parse_args()
    G = E.load_grid()
    if a.minimax:
        solve_minimax_regret(G, a.time_limit, a.force)
        return
    names = a.forecast or DEFAULT_FORECASTS
    paths = all_paths()
    for alias, target in ALIASES.items():
        assert np.allclose(paths[alias], paths[target]), f"{alias} is no longer identical to {target}"
    for n in names:
        n = ALIASES.get(n, n)
        if n not in paths:
            raise SystemExit(f"unknown forecast {n!r}; choose from {list(paths)}")
        solve_forecast(n, G, a.time_limit, a.force)
    assert set(STAKEHOLDERS) <= set(paths)


if __name__ == "__main__":
    main()
