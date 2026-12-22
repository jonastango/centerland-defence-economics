"""Forecast-uncertainty refresh after the MILP optimum (22 Dec). One command, after milp_candidates.py:

    python3 -I src/analysis/forecast_uncertainty/milp_candidates.py            # per-forecast MILP optima (slow)
    python3 -I src/analysis/forecast_uncertainty/run_forecast_uncertainty_v2.py  # decision analysis (~1 min)

Differences from Workstream B's original run (results/forecast_uncertainty/, kept as history):
  * the focus portfolio is the NEW recommended portfolio, ``portfolios.recommended(G)`` (MILP-proven optimum on
    the pooled forecast, $51,207.71M); the old greedy portfolio ($54,988.55M) is a benchmark;
  * the candidate set adds the tier-2 MILP optimum for every stakeholder forecast and the median envelope, so
    regrets at the five stakeholder vertices are measured against proven optima (within each solve's gap).

Candidate set = do nothing + recommended + greedy benchmark + per-forecast MILP optima + Workstream B's 21
greedy candidates, deduplicated on (S, L). All decision maths is Workstream B's (fu_decision.py), unchanged.
Outputs: results/forecast_uncertainty_v2/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import numpy as np          # noqa: E402
import pandas as pd         # noqa: E402

import milp_candidates as MC  # noqa: E402  (also puts src/ on sys.path)
import fu_decision as D       # noqa: E402
from fu_engine import (POOLED, SHORT, STAKEHOLDERS, CostFunction, all_paths, cost_function_from_pkg,  # noqa: E402
                       evaluate, load_grid, rebuild_pkg, stakeholder_matrix)
import portfolios as PF       # noqa: E402

OUT = MC.OUT
V1_DIR = MC.ROOT / "results" / "forecast_uncertainty"
SEED = 20261222               # same seeds as Workstream B, so Monte Carlo noise is comparable
N_DRAWS = 200_000
ALPHAS = [1.0, 0.5, 2.0, 5.0]
ACCURACIES = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
RECOMMENDED = "Recommended (MILP optimum, pooled)"
GREEDY = "Greedy benchmark (old recommendation)"
REC_TOTAL, GREEDY_TOTAL = 51207.71, 54988.55
V1_GREEDY_NAME = "Recommended (greedy on pooled)"
MINIMAX_NAME = "MILP minimax-regret (tier 2)"
MINIMAX_ASSIGNMENT = OUT / "minimax_regret_milp_assignment.json"


# ------------------------------------------------------------------------------------------ candidates
def milp_label(forecast: str) -> str:
    return f"MILP optimum on {SHORT.get(forecast, forecast)}"


def candidate_entries(G: dict) -> list[dict]:
    """(name, package, rebuild spec) for every candidate, before deduplication, in priority order."""
    ents = [dict(name="Do nothing", pkg={}, spec={"type": "do_nothing"}),
            dict(name=RECOMMENDED, pkg=PF.recommended(G), spec={"type": "recommended"}),
            dict(name=GREEDY, pkg=PF.greedy_benchmark(G), spec={"type": "greedy_benchmark"})]
    for fc, (_sm, pkg) in MC.load_solutions(G).items():
        ents.append(dict(name=milp_label(fc), pkg=pkg, spec={"type": "milp", "forecast": fc}))
    if MINIMAX_ASSIGNMENT.exists():
        ents.append(dict(name=MINIMAX_NAME, pkg=rebuild({"type": "milp_minimax"}, G), spec={"type": "milp_minimax"}))
    for d in json.load(open(MC.V1_CACHE)):
        cf = CostFunction.from_dict(d)
        if cf.name == "Do nothing":
            continue
        nm = "v1 greedy on pooled" if cf.name == V1_GREEDY_NAME else f"v1 {cf.name}"
        ents.append(dict(name=nm, pkg=rebuild_pkg(cf, G), spec={"type": "v1", "name": cf.name}))
    return ents


def rebuild(spec: dict, G: dict) -> dict:
    """Engine package from a stored rebuild spec (used by the tests)."""
    t = spec["type"]
    if t == "do_nothing":
        return {}
    if t == "recommended":
        return PF.recommended(G)
    if t == "greedy_benchmark":
        return PF.greedy_benchmark(G)
    if t == "milp":
        return MC.load_solutions(G)[spec["forecast"]][1]
    if t == "milp_minimax":
        from analysis.milp import choice_set as CS
        from analysis.milp import decode as DC
        return DC.pkg_from_assignment(MC.load_assignment(MINIMAX_ASSIGNMENT), CS.tier2(G))
    cf = next(CostFunction.from_dict(d) for d in json.load(open(MC.V1_CACHE)) if d["name"] == spec["name"])
    return rebuild_pkg(cf, G)


def build_candidates(G: dict, tol: float = 1e-6) -> tuple[list[CostFunction], list[list[dict]]]:
    """Deduplicated cost functions and, for each, the rebuild specs of every member merged into it."""
    cfs: list[CostFunction] = []
    specs: list[list[dict]] = []
    for e in candidate_entries(G):
        cf = cost_function_from_pkg(e["name"], e["pkg"], G)
        cf.sources = [e["name"]]
        for i, u in enumerate(cfs):
            if abs(u.spend_total - cf.spend_total) < tol and np.allclose(u.L, cf.L, atol=tol):
                u.sources.append(e["name"])
                specs[i].append(e["spec"])
                break
        else:
            cfs.append(cf)
            specs.append([e["spec"]])
    return cfs, specs


def describe_pkg(pkg: dict) -> str:
    from analysis.milp import decode as DC
    rows = DC.describe(pkg)
    if not rows:
        return "(nothing)"
    n_dr = sum(r["kind"] == "drone" for r in rows)
    parts = [f"{r['kind']} {r['where']}@{r['year']}{'i' if r['financing'] == 'instalments' else ''}"
             for r in rows if r["kind"] not in ("drone", "diplomacy")]
    dip = [str(r["year"]) for r in rows if r["kind"] == "diplomacy"]
    if n_dr:
        parts.append(f"{n_dr} drones")
    if dip:
        parts.append("diplomacy " + ",".join(dip))
    return "; ".join(parts)


# ------------------------------------------------------------------------------------------ verification
def verify(cfs, specs, G, paths, P) -> pd.DataFrame:
    rng = np.random.default_rng(SEED + 1)
    tests = dict(paths)
    for i, w in enumerate(rng.dirichlet(np.ones(5), size=8)):
        tests[f"random weights #{i + 1}"] = w @ P
    for i in range(4):
        tests[f"random path #{i + 1}"] = rng.uniform(0, 0.7, size=5)
    rows = []
    for cf, sp in zip(cfs, specs):
        pkg = rebuild(sp[0], G)
        for name, p in tests.items():
            ev = evaluate(pkg, p, G)
            rows.append({"portfolio": cf.name, "path": name, "evaluate_total_M": ev["total_cost"],
                         "affine_total_M": float(cf.cost(p)), "abs_diff_M": abs(ev["total_cost"] - float(cf.cost(p))),
                         "max_annual_spend_M": float(ev["spend"].max()), "post2031_M": float(ev.get("post2031", 0))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------------------------------ main
def main() -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    G = load_grid()
    paths = all_paths()
    P = stakeholder_matrix()
    pooled = paths[POOLED]
    sols = MC.load_solutions(G)
    missing = [s for s in STAKEHOLDERS if s not in sols]
    if missing:
        raise SystemExit(f"run milp_candidates.py first; missing per-forecast optima: {missing}")
    cfs, specs = build_candidates(G)
    names = [cf.name for cf in cfs]
    rec, grd = names.index(RECOMMENDED), names.index(GREEDY)
    S = np.array([cf.spend_total for cf in cfs])
    L = np.vstack([cf.L for cf in cfs])
    V = D.stakeholder_cost_matrix(S, L, P)
    json.dump([dict(cf.to_dict(), rebuild=sp) for cf, sp in zip(cfs, specs)],
              open(OUT / "candidate_portfolios.json", "w"), indent=1)

    # ---------------- per-forecast MILP solves table
    solve_rows = []
    for fc, (sm, pkg) in sols.items():
        solve_rows.append({
            "forecast": fc, "status": sm["status"].replace("HighsModelStatus.k", ""),
            "objective_M": round(sm["objective_M"], 4), "dual_bound_M": round(sm["dual_bound_M"], 4),
            "gap_abs_M": round(sm["gap_abs_M"], 4), "gap_rel": sm["gap_rel"], "proven_optimal": sm["proven_optimal"],
            "solve_seconds": round(sm["solver"]["wall_seconds"], 1), "nodes": sm["solver"]["nodes"],
            "build_and_tighten_seconds": sm["build_and_tighten_seconds"], "time_limit_s": sm["time_limit_s"],
            "warm_start": sm["warm_start"], "warm_start_total_M": round(sm["warm_start_total_M"], 2),
            "engine_total_M": round(sm["engine_total_M"], 4), "milp_minus_engine_M": sm["milp_minus_engine_M"],
            "agrees_with_engine": sm["agrees_with_engine"], "feasible": sm["feasibility"]["all_ok"],
            "optimum_spend_M": round(sm["engine_spend_M"], 2),
            "recommended_total_M": round(sm["recommended_total_on_this_path_M"], 2),
            "recommended_excess_M": round(sm["recommended_excess_over_optimum_M"], 2),
            "greedy_benchmark_total_M": round(float(evaluate(PF.greedy_benchmark(G), paths[fc], G)["total_cost"]), 2),
            "do_nothing_M": round(float(evaluate({}, paths[fc], G)["total_el"]), 2),
            "optimum_measures": describe_pkg(pkg)})
    solves = pd.DataFrame(solve_rows)
    solves.to_csv(OUT / "milp_per_forecast_solves.csv", index=False)

    # ---------------- verification and checks
    ver = verify(cfs, specs, G, paths, P)
    ver.to_csv(OUT / "verification_affine_vs_evaluate.csv", index=False)
    rec_pooled = float(cfs[rec].cost(pooled))
    vertex_best = V.min(axis=0)
    vertex_bound = np.array([sols[s][0]["dual_bound_M"] for s in STAKEHOLDERS])
    vertex_milp = np.array([sols[s][0]["objective_M"] for s in STAKEHOLDERS])
    R5 = D.regret(V)
    checks = {
        "affine_vs_evaluate_max_abs_diff_M": float(ver.abs_diff_M.max()),
        "affine_matches_evaluate_to_0.01M": bool(ver.abs_diff_M.max() < 0.01),
        "recommended_pooled_total_M": round(rec_pooled, 2),
        "recommended_pooled_total_matches_51207.71": abs(rec_pooled - REC_TOTAL) < 0.01,
        "recommended_spend_12450": abs(cfs[rec].spend_total - 12450) < 1e-6,
        "greedy_benchmark_pooled_matches_54988.55": abs(float(cfs[grd].cost(pooled)) - GREEDY_TOTAL) < 0.01,
        "recommended_best_in_set_at_pooled": bool(int((V @ np.full(5, .2)).argmin()) == rec),
        "all_candidates_within_cap": bool((ver.max_annual_spend_M <= 2500 + 1e-9).all()),
        "no_payments_after_2031": bool((ver.post2031_M == 0).all()),
        "all_milp_solutions_agree_with_engine": bool(solves.agrees_with_engine.all()),
        "all_milp_solutions_feasible": bool(solves.feasible.all()),
        "vertex_best_in_set_equals_milp_incumbent": bool(np.allclose(vertex_best, vertex_milp, atol=0.01)),
        "vertex_best_in_set_not_below_dual_bound": bool((vertex_best >= vertex_bound - 0.01).all()),
        "all_regrets_nonnegative": bool((R5 >= -1e-9).all()),
        "pooled_equals_equal_weights": bool(np.allclose(np.full(5, .2) @ P, pooled)),
    }

    # ---------------- candidate table
    Vall = {n: np.array([float(cf.cost(p)) for cf in cfs]) for n, p in paths.items()}
    pkgs = [rebuild(sp[0], G) for sp in specs]
    cand = pd.DataFrame({
        "portfolio": names, "spend_total_M": S.round(2),
        **{f"cost_{SHORT[s]}_M": V[:, i].round(2) for i, s in enumerate(STAKEHOLDERS)},
        "cost_pooled_M": Vall[POOLED].round(2), "cost_median_M": Vall["Median of five"].round(2),
        **{f"regret_{SHORT[s]}_M": R5[:, i].round(2) for i, s in enumerate(STAKEHOLDERS)},
        "max_regret_simplex_M": R5.max(axis=1).round(2),
        "measures": [describe_pkg(pk) for pk in pkgs], "members": ["; ".join(cf.sources) for cf in cfs]})
    cand.to_csv(OUT / "candidate_portfolios.csv", index=False)

    # ---------------- Dirichlet weight space
    dsum = {a: D.dirichlet_summary(V, a, N_DRAWS, SEED + int(10 * a), focus=rec, baseline=0) for a in ALPHAS}
    dgr = {a: D.dirichlet_summary(V, a, N_DRAWS, SEED + int(10 * a), focus=grd, baseline=0) for a in ALPHAS}
    share = pd.DataFrame({"portfolio": names})
    for a in ALPHAS:
        share[f"share_best_alpha{a:g}"] = dsum[a]["share_best"].round(5)
        share[f"se_alpha{a:g}"] = dsum[a]["share_best_se"].round(5)
        share[f"mean_regret_alpha{a:g}_M"] = dsum[a]["mean_regret_all"].round(1)
        share[f"p95_regret_alpha{a:g}_M"] = dsum[a]["p95_regret_all"].round(1)
    share.to_csv(OUT / "weight_space_shares.csv", index=False)

    def focus_rows(ds, label):
        return [{"portfolio": label, "alpha": a, "n_draws": N_DRAWS, "p_best": d["focus_p_best"],
                 "p_best_se": float(d["share_best_se"][rec if label == RECOMMENDED else grd]),
                 "mean_regret_M": round(d["focus_mean_regret"], 1), "mean_regret_se_M": round(d["focus_mean_regret_se"], 1),
                 "median_regret_M": round(d["focus_median_regret"], 1), "p95_regret_M": round(d["focus_p95_regret"], 1),
                 "max_regret_sampled_M": round(d["focus_max_regret_sampled"], 1),
                 "p_beats_do_nothing": d["focus_p_beats_baseline"],
                 "most_often_best": names[int(d["share_best"].argmax())],
                 "most_often_best_share": float(d["share_best"].max())} for a, d in ds.items()]
    rec_rows, grd_rows = focus_rows(dsum, RECOMMENDED), focus_rows(dgr, GREEDY)
    pd.DataFrame(rec_rows + grd_rows).to_csv(OUT / "focus_regret_by_alpha.csv", index=False)

    # ---------------- minimax regret
    k_mm, mm_val, mr = D.minimax_regret_pure(V)
    x_mix, mix_val = D.minimax_regret_mixed(V)
    sampled_max = np.max([dsum[a]["max_regret_sampled_all"] for a in ALPHAS], axis=0)
    checks["sampled_regret_never_exceeds_vertex_max"] = bool((sampled_max <= mr + 1e-6).all())
    checks["each_vertex_best_has_zero_regret"] = bool(all(R5[int(V[:, i].argmin()), i] == 0 for i in range(5)))
    minimax = {
        "pure_minimax_portfolio": names[k_mm], "pure_minimax_max_regret_M": round(mm_val, 2),
        "pure_minimax_regret_by_stakeholder_M": dict(zip(STAKEHOLDERS, R5[k_mm].round(2).tolist())),
        "pure_minimax_worst_stakeholder": STAKEHOLDERS[int(R5[k_mm].argmax())],
        "pure_minimax_measures": describe_pkg(pkgs[k_mm]), "pure_minimax_spend_M": round(float(S[k_mm]), 2),
        "pure_minimax_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[k_mm].round(2).tolist())),
        "pure_minimax_cost_pooled_M": round(float(Vall[POOLED][k_mm]), 2),
        "recommended_max_regret_M": round(float(mr[rec]), 2),
        "recommended_regret_by_stakeholder_M": dict(zip(STAKEHOLDERS, R5[rec].round(2).tolist())),
        "recommended_worst_stakeholder": STAKEHOLDERS[int(R5[rec].argmax())],
        "recommended_max_regret_rank": int((mr < mr[rec] - 1e-9).sum()) + 1,
        "greedy_benchmark_max_regret_M": round(float(mr[grd]), 2),
        "do_nothing_max_regret_M": round(float(mr[0]), 2),
        "mixed_minimax_max_regret_M": round(mix_val, 2),
        "mixed_minimax_weights": {names[k]: round(float(x), 4) for k, x in enumerate(x_mix) if x > 1e-6},
        "note": "Max regret over the simplex equals the max over the five stakeholder vertices (regret is convex in w). "
                "At the vertices the benchmark is the tier-2 MILP optimum, so each candidate's max regret is exact "
                "(within the solves' gaps); the minimax choice is the best of the candidate set, not of all portfolios.",
    }
    pd.DataFrame({"portfolio": names, "max_regret_M": mr.round(2),
                  "worst_case_stakeholder": [STAKEHOLDERS[i] for i in R5.argmax(axis=1)],
                  "pooled_cost_M": Vall[POOLED].round(2), "spend_M": S.round(2)}
                 ).sort_values("max_regret_M").to_csv(OUT / "minimax_regret_ranking.csv", index=False)

    # ---------------- value of information
    prior = np.full(5, 0.2)
    ev = D.evpi_discrete(V, prior)
    evsi = [{"signal_accuracy": q, "value_M": round(D.evsi_symmetric_signal(V, prior, q), 2)} for q in ACCURACIES]
    pd.DataFrame(evsi).to_csv(OUT / "value_of_information_by_accuracy.csv", index=False)
    evd = {a: D.evpi_dirichlet(V, a, N_DRAWS, SEED + 100 + int(10 * a)) for a in ALPHAS}
    voi = {
        "prior": "equal (1/5 each) over 'which stakeholder is right'",
        "best_without_info": names[ev["best_without_info"]],
        "expected_cost_without_info_M": round(ev["expected_cost_without_info"], 2),
        "expected_cost_with_perfect_info_M": round(ev["expected_cost_with_perfect_info"], 2),
        "evpi_M": round(ev["evpi"], 2),
        "evpi_upper_bound_from_dual_bounds_M": round(ev["expected_cost_without_info"] - float(prior @ vertex_bound), 2),
        "best_given_each_stakeholder": {s: names[k] for s, k in zip(STAKEHOLDERS, ev["best_given_stakeholder"])},
        "recommended_expected_regret_equal_prior_M": round(float(R5[rec] @ prior), 2),
        "evpi_if_weights_dirichlet_M": {f"alpha={a:g}": {"evpi": round(d["evpi"], 1), "se": round(d["evpi_se"], 1),
                                                          "best_without_info": names[d["best_without_info"]]}
                                        for a, d in evd.items()},
        "imperfect_signal_value_M": evsi,
    }

    # ---------------- break-evens
    delta = D.savings_by_stakeholder(V, rec, 0)
    i_pub = STAKEHOLDERS.index("The Public")
    others = [i for i in range(5) if i != i_pub]
    be_rows = [{"high_risk_side": SHORT[STAKEHOLDERS[i]], "saving_if_high_side_right_M": round(delta[i], 2),
                "saving_if_Public_right_M": round(delta[i_pub], 2),
                "min_weight_on_high_side": round(D.two_point_breakeven(delta[i_pub], delta[i]), 4)} for i in others]
    d_eq = delta[others].mean()
    be_rows.append({"high_risk_side": "Other four, equal split", "saving_if_high_side_right_M": round(d_eq, 2),
                    "saving_if_Public_right_M": round(delta[i_pub], 2),
                    "min_weight_on_high_side": round(D.two_point_breakeven(delta[i_pub], d_eq), 4)})
    pd.DataFrame(be_rows).to_csv(OUT / "breakeven_weights.csv", index=False)
    a_pool = L @ pooled
    lam_star = D.scaling_breakeven(S[rec], a_pool[rec], S[0], a_pool[0])
    lam_star_g = D.scaling_breakeven(S[grd], a_pool[grd], S[0], a_pool[0])
    env = D.lower_envelope(S, a_pool, lam_max=3.0)
    pd.DataFrame([{"lambda_from": round(f, 4), "lambda_to": round(t, 4), "best_portfolio": names[k],
                   "mean_annual_war_prob_from": round(f * pooled.mean(), 4),
                   "mean_annual_war_prob_to": round(t * pooled.mean(), 4)} for f, t, k in env]
                 ).to_csv(OUT / "scaling_envelope.csv", index=False)
    rec_ranges = [(f, t) for f, t, k in env if k == rec]
    breakeven = {
        "savings_by_stakeholder_M": dict(zip(STAKEHOLDERS, delta.round(2).tolist())),
        "min_weight_high_side": {r["high_risk_side"]: r["min_weight_on_high_side"] for r in be_rows},
        "max_Public_weight_for_benefit": {r["high_risk_side"]: round(1 - r["min_weight_on_high_side"], 4) for r in be_rows},
        "scaling_lambda_breakeven_vs_do_nothing": round(lam_star, 4),
        "scaling_mean_annual_war_prob_at_breakeven": round(lam_star * pooled.mean(), 4),
        "greedy_benchmark_scaling_lambda_vs_do_nothing": round(lam_star_g, 4),
        "pooled_mean_annual_war_prob": round(float(pooled.mean()), 4),
        "lambda_ranges_where_recommended_is_best_in_set": [[round(f, 4), round(t, 4)] for f, t in rec_ranges],
        "lambda_range_scanned": [0, 3.0],
    }

    # ---------------- comparison with the original (v1) run
    v1 = json.load(open(V1_DIR / "summary.json"))
    v1r = {r["alpha"]: r for r in v1["dirichlet_sensitivity"]}
    comp = []
    for a in ALPHAS:
        r = next(x for x in rec_rows if x["alpha"] == a)
        comp += [{"metric": f"P(focus best), alpha={a:g}", "v1_old_greedy_focus": v1r[a]["p_recommended_best"],
                  "v2_new_recommended_focus": r["p_best"]},
                 {"metric": f"mean regret $M, alpha={a:g}", "v1_old_greedy_focus": v1r[a]["mean_regret_M"],
                  "v2_new_recommended_focus": r["mean_regret_M"]},
                 {"metric": f"95th-pct regret $M, alpha={a:g}", "v1_old_greedy_focus": v1r[a]["p95_regret_M"],
                  "v2_new_recommended_focus": r["p95_regret_M"]}]
    comp += [
        {"metric": "focus pooled cost $M", "v1_old_greedy_focus": GREEDY_TOTAL,
         "v2_new_recommended_focus": round(rec_pooled, 2)},
        {"metric": "focus max regret $M", "v1_old_greedy_focus": v1["minimax_regret"]["recommended_max_regret_M"],
         "v2_new_recommended_focus": minimax["recommended_max_regret_M"]},
        {"metric": "minimax portfolio max regret $M", "v1_old_greedy_focus": v1["minimax_regret"]["pure_minimax_max_regret_M"],
         "v2_new_recommended_focus": minimax["pure_minimax_max_regret_M"]},
        {"metric": "mixed minimax max regret $M", "v1_old_greedy_focus": v1["minimax_regret"]["mixed_minimax_max_regret_M"],
         "v2_new_recommended_focus": minimax["mixed_minimax_max_regret_M"]},
        {"metric": "EVPI (equal prior) $M", "v1_old_greedy_focus": v1["value_of_information"]["evpi_M"],
         "v2_new_recommended_focus": voi["evpi_M"]},
        {"metric": "scaling lambda vs do nothing", "v1_old_greedy_focus": v1["breakeven"]["scaling_lambda_breakeven_vs_do_nothing"],
         "v2_new_recommended_focus": breakeven["scaling_lambda_breakeven_vs_do_nothing"]},
        {"metric": "lowest lambda where focus is best in set",
         "v1_old_greedy_focus": v1["breakeven"]["lambda_ranges_where_recommended_is_best_in_set"][0][0],
         "v2_new_recommended_focus": rec_ranges[0][0] if rec_ranges else None},
        {"metric": "number of distinct candidates", "v1_old_greedy_focus": v1["n_candidates_unique"],
         "v2_new_recommended_focus": len(cfs)},
    ]
    for s, i in zip(STAKEHOLDERS, range(5)):
        comp.append({"metric": f"benchmark cost at {SHORT[s]} vertex $M",
                     "v1_old_greedy_focus": v1["best_in_set_by_stakeholder"][s]["cost_M"],
                     "v2_new_recommended_focus": round(float(vertex_best[i]), 2)})
    for a in ALPHAS:
        comp.append({"metric": f"EVPI Dirichlet alpha={a:g} $M",
                     "v1_old_greedy_focus": v1["value_of_information"]["evpi_if_weights_dirichlet_M"][f"alpha={a:g}"]["evpi"],
                     "v2_new_recommended_focus": round(evd[a]["evpi"], 1)})
    pd.DataFrame(comp).to_csv(OUT / "comparison_with_v1.csv", index=False)

    d1 = dsum[1.0]
    summary = {
        "n_candidates_unique": len(cfs), "candidate_members": {cf.name: cf.sources for cf in cfs},
        "focus": RECOMMENDED, "benchmark": GREEDY,
        "milp_per_forecast": solve_rows,
        "vertex_benchmark_M": dict(zip(STAKEHOLDERS, vertex_best.round(2).tolist())),
        "vertex_dual_bound_M": dict(zip(STAKEHOLDERS, np.round(vertex_bound, 2).tolist())),
        "vertex_max_regret_understatement_M": dict(zip(STAKEHOLDERS, np.round(vertex_best - vertex_bound, 4).tolist())),
        "best_in_set_by_stakeholder": {s: {"portfolio": names[int(V[:, i].argmin())], "cost_M": round(float(V[:, i].min()), 2)}
                                       for i, s in enumerate(STAKEHOLDERS)},
        "recommended_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[rec].round(2).tolist())),
        "greedy_benchmark_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[grd].round(2).tolist())),
        "do_nothing_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[0].round(2).tolist())),
        "uniform_dirichlet": {"p_recommended_best": round(d1["focus_p_best"], 4),
                              "p_recommended_best_se": round(float(d1["share_best_se"][rec]), 4),
                              "mean_regret_M": round(d1["focus_mean_regret"], 1),
                              "p95_regret_M": round(d1["focus_p95_regret"], 1),
                              "p_beats_do_nothing": round(d1["focus_p_beats_baseline"], 4)},
        "dirichlet_recommended": rec_rows, "dirichlet_greedy_benchmark": grd_rows,
        "minimax_regret": minimax, "value_of_information": voi, "breakeven": breakeven,
        "checks": checks, "all_checks_pass": all(v for v in checks.values() if isinstance(v, bool)),
        "seed": SEED, "runtime_s": round(time.time() - t0, 1),
    }
    json.dump(summary, open(OUT / "summary.json", "w"), indent=2, default=float)
    return summary


if __name__ == "__main__":
    s = main()
    print(json.dumps({k: s[k] for k in ("n_candidates_unique", "uniform_dirichlet", "checks", "runtime_s")},
                     indent=2, default=float))
    sys.exit(0 if s["all_checks_pass"] else 1)
