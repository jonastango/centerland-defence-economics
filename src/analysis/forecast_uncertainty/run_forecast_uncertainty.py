"""Workstream B: forecast uncertainty and decision theory. One command:

    python3 src/analysis/forecast_uncertainty/run_forecast_uncertainty.py            # uses cached candidates
    python3 src/analysis/forecast_uncertainty/run_forecast_uncertainty.py --rebuild  # re-runs all greedy searches

The rebuild runs 45 greedy searches in a 2-process pool (about 4-6 minutes on 2 cores). Everything after that
is exact matrix arithmetic plus seeded Monte Carlo (seconds). Outputs go to results/forecast_uncertainty/.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np          # noqa: E402
import pandas as pd         # noqa: E402

from fu_engine import (ROOT, POOLED, STAKEHOLDERS, SHORT, CostFunction, all_paths, evaluate,  # noqa: E402
                       load_grid, rebuild_pkg, stakeholder_matrix)
from fu_candidates import RECOMMENDED, build_candidates, load_candidates, save_candidates  # noqa: E402
import fu_decision as D     # noqa: E402

OUT = ROOT / "results" / "forecast_uncertainty"
CACHE = OUT / "candidate_portfolios.json"
SEED = 20261222
N_DRAWS = 200_000
ALPHAS = [1.0, 0.5, 2.0, 5.0]
ACCURACIES = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
REFERENCE_TOTAL = 54988.55


# ----------------------------------------------------------------------------------------- helpers
def describe(cf: CostFunction) -> str:
    parts = [f"{cid}@{y}{'i' if fin else ''}" for cid, y, fin in cf.genes]
    if cf.drones:
        parts.append(f"{len(cf.drones)} drones@{cf.drone_year}")
    return "; ".join(parts) if parts else "(nothing)"


def verify(cfs: list[CostFunction], G: dict, paths: dict[str, np.ndarray], P: np.ndarray) -> pd.DataFrame:
    """Re-score every candidate with evaluate() on the named paths, random simplex weights and random
    off-simplex paths; compare with the affine shortcut S + L.p."""
    rng = np.random.default_rng(SEED + 1)
    tests = dict(paths)
    for i, w in enumerate(rng.dirichlet(np.ones(5), size=8)):
        tests[f"random weights #{i + 1}"] = w @ P
    for i in range(4):
        tests[f"random path #{i + 1}"] = rng.uniform(0, 0.7, size=5)
    rows = []
    for cf in cfs:
        pkg = rebuild_pkg(cf, G)
        for name, p in tests.items():
            ev = evaluate(pkg, p, G)
            rows.append({"portfolio": cf.name, "path": name, "evaluate_total_M": ev["total_cost"],
                         "affine_total_M": float(cf.cost(p)),
                         "abs_diff_M": abs(ev["total_cost"] - float(cf.cost(p))),
                         "max_annual_spend_M": float(ev["spend"].max())})
    return pd.DataFrame(rows)


def chart(cfs, V, dsum: dict, rec: int, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
    SERIES = {1.0: "#257de0", 0.5: "#f47230", 5.0: "#00b894", 2.0: "#6a4ce2"}
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2), gridspec_kw={"width_ratios": [1.1, 1]})

    show = [k for k in range(len(cfs)) if max(dsum[a]["share_best"][k] for a in ALPHAS) >= 0.005 or k in (0, rec)]
    show = sorted(show, key=lambda k: -dsum[1.0]["share_best"][k])
    order = [1.0, 0.5, 2.0, 5.0]
    h = 0.8 / len(order)
    y = np.arange(len(show))
    for j, a in enumerate(order):
        vals = [100 * dsum[a]["share_best"][k] for k in show]
        ax1.barh(y + (j - 1.5) * h, vals, height=h * 0.85, color=SERIES[a], label=f"Dirichlet(α={a:g})")
    ax1.set_yticks(y, [("★ " if k == rec else "") + cfs[k].name for k in show])
    ax1.invert_yaxis()
    ax1.set_xlabel("Share of weight vectors where the portfolio is cheapest (%)")
    ax1.set_title("Which portfolio is best, across stakeholder weightings", loc="left", color=INK)
    ax1.grid(axis="x", color=GRID); ax1.set_axisbelow(True)
    ax1.legend(frameon=False, loc="lower right")

    xmax = max(np.quantile(dsum[a]["focus_regret_draws"], 0.995) for a in order)
    for a in order:
        r = np.sort(dsum[a]["focus_regret_draws"])
        ecdf = np.arange(1, len(r) + 1) / len(r)
        ax2.step(r, 100 * ecdf, where="post", linewidth=2, color=SERIES[a],
                 label=f"α={a:g}: P(best) {100 * dsum[a]['focus_p_best']:.0f}%, mean \\${r.mean():,.0f}M, "
                       f"95th pct \\${np.quantile(r, .95):,.0f}M")
    ax2.set_xlim(-xmax * 0.02, xmax)
    ax2.set_ylim(0, 101)
    ax2.set_xlabel("Regret of the recommended portfolio (\\$M, vs best portfolio in candidate set)")
    ax2.set_ylabel("Share of weight vectors with regret ≤ x (%)")
    ax2.set_title("Regret distribution of the recommended portfolio", loc="left", color=INK)
    ax2.grid(color=GRID); ax2.set_axisbelow(True)
    ax2.legend(frameon=False, loc="lower right", fontsize=9)
    fig.suptitle("Workstream B: forecast-weight uncertainty (weights w ~ Dirichlet(α) on the five stakeholder "
                 f"forecasts; {N_DRAWS:,} draws each)", x=0.01, ha="left", color=INK, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ----------------------------------------------------------------------------------------- main
def main(rebuild: bool = False) -> dict:
    t0 = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    G = load_grid()
    paths = all_paths()
    P = stakeholder_matrix()
    if rebuild or not CACHE.exists():
        cfs, runs = build_candidates()
        save_candidates(cfs, CACHE)
        pd.DataFrame(runs).to_csv(OUT / "greedy_runs.csv", index=False)
    else:
        cfs = load_candidates(CACHE)
    names = [cf.name for cf in cfs]
    rec = names.index(RECOMMENDED)
    S = np.array([cf.spend_total for cf in cfs])
    L = np.vstack([cf.L for cf in cfs])
    V = D.stakeholder_cost_matrix(S, L, P)                 # (K, 5)
    pooled = paths[POOLED]
    assert np.allclose(pooled, P.mean(axis=0))

    # ---------------- verification
    ver = verify(cfs, G, paths, P)
    ver.to_csv(OUT / "verification_affine_vs_evaluate.csv", index=False)
    max_diff = float(ver.abs_diff_M.max())
    rec_pooled = float(cfs[rec].cost(pooled))
    checks = {
        "affine_vs_evaluate_max_abs_diff_M": max_diff,
        "affine_matches_evaluate_to_0.01M": max_diff < 0.01,
        "recommended_pooled_total_M": round(rec_pooled, 2),
        "recommended_pooled_total_matches_54988.55": abs(rec_pooled - REFERENCE_TOTAL) < 0.01,
        "recommended_spend_11000": abs(cfs[rec].spend_total - 11000) < 1e-6,
        "all_candidates_within_cap": bool((ver.max_annual_spend_M <= 2500 + 1e-9).all()),
        "pooled_equals_equal_weights": bool(np.allclose(np.full(5, .2) @ P, pooled)),
    }

    # ---------------- candidate table
    Vall = {n: np.array([float(cf.cost(p)) for cf in cfs]) for n, p in paths.items()}
    R5 = D.regret(V)
    cand = pd.DataFrame({
        "portfolio": names, "spend_total_M": S.round(2),
        **{f"cost_{SHORT[s]}_M": V[:, i].round(2) for i, s in enumerate(STAKEHOLDERS)},
        "cost_pooled_M": Vall[POOLED].round(2), "cost_median_M": Vall["Median of five"].round(2),
        **{f"regret_{SHORT[s]}_M": R5[:, i].round(2) for i, s in enumerate(STAKEHOLDERS)},
        "max_regret_simplex_M": R5.max(axis=1).round(2),
        "L_2027..2031": [" ".join(f"{x:.1f}" for x in cf.L) for cf in cfs],
        "measures": [describe(cf) for cf in cfs], "generated_by": ["; ".join(cf.sources) for cf in cfs]})
    cand.to_csv(OUT / "candidate_portfolios.csv", index=False)

    # ---------------- 2. weight space (Dirichlet)
    dsum = {a: D.dirichlet_summary(V, a, N_DRAWS, SEED + int(10 * a), focus=rec, baseline=0) for a in ALPHAS}
    share = pd.DataFrame({"portfolio": names})
    for a in ALPHAS:
        share[f"share_best_alpha{a:g}"] = dsum[a]["share_best"].round(5)
        share[f"se_alpha{a:g}"] = dsum[a]["share_best_se"].round(5)
        share[f"mean_regret_alpha{a:g}_M"] = dsum[a]["mean_regret_all"].round(1)
        share[f"p95_regret_alpha{a:g}_M"] = dsum[a]["p95_regret_all"].round(1)
    share.to_csv(OUT / "weight_space_shares.csv", index=False)
    rec_rows = [{"alpha": a, "n_draws": N_DRAWS, "p_recommended_best": d["focus_p_best"],
                 "mean_regret_M": round(d["focus_mean_regret"], 1), "mean_regret_se_M": round(d["focus_mean_regret_se"], 1),
                 "median_regret_M": round(d["focus_median_regret"], 1), "p95_regret_M": round(d["focus_p95_regret"], 1),
                 "max_regret_sampled_M": round(d["focus_max_regret_sampled"], 1),
                 "p_beats_do_nothing": d["focus_p_beats_baseline"],
                 "most_often_best": names[int(d["share_best"].argmax())],
                 "most_often_best_share": float(d["share_best"].max())} for a, d in dsum.items()]
    pd.DataFrame(rec_rows).to_csv(OUT / "recommended_regret_by_alpha.csv", index=False)

    # ---------------- 3. minimax regret
    k_mm, mm_val, mr = D.minimax_regret_pure(V)
    x_mix, mix_val = D.minimax_regret_mixed(V)
    # numerical confirmation that sampled simplex regret never exceeds the vertex maximum
    sampled_max = np.max([dsum[a]["max_regret_sampled_all"] for a in ALPHAS], axis=0)
    checks["sampled_regret_never_exceeds_vertex_max"] = bool((sampled_max <= mr + 1e-6).all())
    checks["all_regrets_nonnegative"] = bool((R5 >= -1e-9).all())
    minimax = {
        "pure_minimax_portfolio": names[k_mm], "pure_minimax_max_regret_M": round(mm_val, 2),
        "pure_minimax_worst_stakeholder": STAKEHOLDERS[int(R5[k_mm].argmax())],
        "pure_minimax_measures": describe(cfs[k_mm]),
        "pure_minimax_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[k_mm].round(2).tolist())),
        "pure_minimax_cost_pooled_M": round(float(Vall[POOLED][k_mm]), 2),
        "recommended_max_regret_M": round(float(mr[rec]), 2),
        "recommended_worst_stakeholder": STAKEHOLDERS[int(R5[rec].argmax())],
        "do_nothing_max_regret_M": round(float(mr[0]), 2),
        "mixed_minimax_max_regret_M": round(mix_val, 2),
        "mixed_minimax_weights": {names[k]: round(float(x), 4) for k, x in enumerate(x_mix) if x > 1e-6},
        "note": "Max regret over the simplex equals max over the five stakeholders (regret is convex in w). "
                "Regret is measured against the best portfolio in the candidate set.",
    }
    pd.DataFrame({"portfolio": names, "max_regret_M": mr.round(2),
                  "worst_case_stakeholder": [STAKEHOLDERS[i] for i in R5.argmax(axis=1)]}
                 ).sort_values("max_regret_M").to_csv(OUT / "minimax_regret_ranking.csv", index=False)

    # ---------------- 4. value of information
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
        "best_given_each_stakeholder": {s: names[k] for s, k in zip(STAKEHOLDERS, ev["best_given_stakeholder"])},
        "recommended_expected_regret_equal_prior_M": round(float(R5[rec] @ prior), 2),
        "evpi_if_weights_dirichlet_M": {f"alpha={a:g}": {"evpi": round(d["evpi"], 1), "se": round(d["evpi_se"], 1),
                                                          "best_without_info": names[d["best_without_info"]]}
                                        for a, d in evd.items()},
        "imperfect_signal_value_M": evsi,
    }

    # ---------------- 5. break-evens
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
    hi = [STAKEHOLDERS.index(s) for s in ("Defence Industry Executive", "Intelligence Director")]
    lo = [i for i in range(5) if i not in hi]
    d_hi, d_lo = delta[hi].mean(), delta[lo].mean()
    be_rows.append({"high_risk_side": "{Executive, Intelligence} vs {Finance, General, Public}, equal within",
                    "saving_if_high_side_right_M": round(d_hi, 2), "saving_if_Public_right_M": round(d_lo, 2),
                    "min_weight_on_high_side": (round(D.two_point_breakeven(d_lo, d_hi), 4) if d_lo < 0 else 0.0)})
    pd.DataFrame(be_rows).to_csv(OUT / "breakeven_weights.csv", index=False)

    a_pool = L @ pooled
    lam_star = D.scaling_breakeven(S[rec], a_pool[rec], S[0], a_pool[0])
    env = D.lower_envelope(S, a_pool, lam_max=3.0)
    pd.DataFrame([{"lambda_from": round(f, 4), "lambda_to": round(t, 4), "best_portfolio": names[k],
                   "mean_annual_war_prob_from": round(f * pooled.mean(), 4),
                   "mean_annual_war_prob_to": round(t * pooled.mean(), 4)} for f, t, k in env]
                 ).to_csv(OUT / "scaling_envelope.csv", index=False)
    rec_ranges = [(f, t) for f, t, k in env if k == rec]
    breakeven = {
        "savings_by_stakeholder_M": dict(zip(STAKEHOLDERS, delta.round(2).tolist())),
        "max_Public_weight_for_benefit": {r["high_risk_side"]: round(1 - r["min_weight_on_high_side"], 4)
                                          for r in be_rows[:5]},
        "min_weight_high_side": {r["high_risk_side"]: r["min_weight_on_high_side"] for r in be_rows},
        "scaling_lambda_breakeven_vs_do_nothing": round(lam_star, 4),
        "scaling_mean_annual_war_prob_at_breakeven": round(lam_star * pooled.mean(), 4),
        "pooled_mean_annual_war_prob": round(float(pooled.mean()), 4),
        "lambda_ranges_where_recommended_is_best_in_set": [[round(f, 4), round(t, 4)] for f, t in rec_ranges],
        "lambda_range_scanned": [0, 3.0],
    }

    # ---------------- summary
    d1 = dsum[1.0]
    summary = {
        "n_candidates_unique": len(cfs), "n_greedy_runs": int(sum(len(cf.sources) for cf in cfs) - 1),
        "recommended_is_best_in_set_at_pooled": bool(int(Vall[POOLED].argmin()) == rec),
        "best_in_set_at_pooled": names[int(Vall[POOLED].argmin())],
        "best_in_set_at_pooled_cost_M": round(float(Vall[POOLED].min()), 2),
        "recommended_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[rec].round(2).tolist())),
        "do_nothing_cost_by_stakeholder_M": dict(zip(STAKEHOLDERS, V[0].round(2).tolist())),
        "best_in_set_by_stakeholder": {s: {"portfolio": names[int(V[:, i].argmin())], "cost_M": round(float(V[:, i].min()), 2),
                                           "greedy_on_this_forecast_cost_M": round(float(V[names.index(next(
                                               cf.name for cf in cfs if f"Greedy on {SHORT[s]}" in cf.sources)), i]), 2)}
                                       for i, s in enumerate(STAKEHOLDERS)},
        "uniform_dirichlet": {"p_recommended_best": round(d1["focus_p_best"], 4),
                              "p_recommended_best_se": round(float(d1["share_best_se"][rec]), 4),
                              "mean_regret_M": round(d1["focus_mean_regret"], 1),
                              "p95_regret_M": round(d1["focus_p95_regret"], 1),
                              "p_beats_do_nothing": round(d1["focus_p_beats_baseline"], 4)},
        "dirichlet_sensitivity": rec_rows, "minimax_regret": minimax, "value_of_information": voi,
        "breakeven": breakeven, "checks": checks, "all_checks_pass": all(v for k, v in checks.items()
                                                                         if isinstance(v, bool)),
        "seed": SEED, "runtime_s": None,
    }
    chart(cfs, V, dsum, rec, OUT / "forecast_uncertainty_chart.png")
    summary["runtime_s"] = round(time.time() - t0, 1)
    json.dump(summary, open(OUT / "summary.json", "w"), indent=2, default=float)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true", help="re-run every greedy search (about 5 min)")
    s = main(ap.parse_args().rebuild)
    print(json.dumps({k: s[k] for k in ("n_candidates_unique", "best_in_set_at_pooled", "uniform_dirichlet",
                                        "checks", "runtime_s")}, indent=2, default=float))
    sys.exit(0 if s["all_checks_pass"] else 1)
