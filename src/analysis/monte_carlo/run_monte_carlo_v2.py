"""Workstream C refresh (22 Dec): Monte Carlo risk measures with the MILP-optimal portfolio as the focus.

    python3 src/analysis/monte_carlo/run_monte_carlo_v2.py                 # 400,000 paths (default)
    python3 src/analysis/monte_carlo/run_monte_carlo_v2.py --paths 1000000

The recommendation changed from the greedy portfolio ($54,988.55M) to the MILP-proven optimum
(`portfolios.recommended(G)`, $51,207.71M). This driver reuses the audited simulator and risk code
(simulator.py, risk.py, helper functions in run_monte_carlo.py) unchanged and only changes the set
of policies (row 1 = the new recommended portfolio, the reference for every comparison). It also adds
an explicit check of the hardening treatment, because the new portfolio hardens three regions.

Outputs go to results/monte_carlo_v2/; results/monte_carlo/ (greedy portfolio, 1M paths) is kept.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src" / "model"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))
from ewc26_stage4 import YEARS, load_grid, forecast_paths, evaluate, greedy  # noqa: E402
from portfolios import greedy_benchmark, recommended  # noqa: E402
from simulator import PolicyArrays, analytic_moments, policy_arrays, simulate_losses  # noqa: E402
from risk import mean_se, summarise, var_cvar  # noqa: E402
from run_monte_carlo import (ALT_SOURCES, CAP, POOLED, RHOS_POOLED, SEED, STAKEHOLDERS,  # noqa: E402
                             cvar_difference_rows, describe, plot_distribution, plot_tails, risk_rows,
                             validation_rows, war_year_distribution)

OUT = ROOT / "results" / "monte_carlo_v2"
OLD = ROOT / "results" / "monte_carlo"
REC = "Recommended (MILP optimum)"
GREEDY = "Greedy benchmark (pooled)"
DEFAULT_PATHS = 400_000


def build_policies(G: dict, allp: dict) -> tuple[dict[str, dict], list[dict]]:
    """Do nothing, the MILP-optimal recommendation (row 1), the greedy benchmark and the stakeholder greedies."""
    pk = {"Do nothing": {}, REC: recommended(G), GREEDY: greedy_benchmark(G)}
    for s in ALT_SOURCES:
        pk[f"Greedy for {s}"], _ = greedy(allp[s], G, cap=CAP)
    rows = []
    for name, pkg in pk.items():
        e = evaluate(pkg, allp[POOLED], G)
        rows.append({"policy": name, "spend_M": round(e["total_spend"], 2), "total_cost_M": round(e["total_cost"], 2),
                     "annual_spend_M": e["spend"].round(2).tolist(), **describe(pkg)})
    return pk, rows


def hardening_check(pkg: dict, p: np.ndarray, G: dict) -> dict:
    """Check that the simulator treats hardening exactly as the engine does.

    Engine (``evaluate``): ``hard = 0.5`` on a hardened region from its purchase year; it multiplies the
    region's VALUE (``V * hard * q``), not its probability q. So in the simulator a hardened region must
    (a) keep the same damage probability q as without hardening, and (b) lose 0.5 x V when damaged, and
    every other region must lose its full V. We also report the exact SD under the alternative reading
    (halve q, lose the full V): same mean, different spread.
    """
    pl = policy_arrays("with hardening", pkg, p, G)
    unhard = dict(pkg)
    unhard.pop("hardening", None)
    pl0 = policy_arrays("without hardening", unhard, p, G)
    inc = G["IN"].ravel()
    flat_in = np.flatnonzero(inc)                       # flat grid index of each in-country region
    ncol = G["IN"].shape[1]
    start = {int(np.flatnonzero(flat_in == r * ncol + c)[0]): y for (r, c, y, *_x) in pkg.get("hardening", [])}
    h = np.zeros(flat_in.size, bool)
    h[list(start)] = True
    V = G["V"].ravel()[inc]
    ok_q = bool(np.array_equal(pl.q, pl0.q))
    ok_amount = True
    for t, y in enumerate(YEARS):
        expect = V.copy()
        for k, y0 in start.items():
            if y0 <= y:
                expect[k] = 0.5 * V[k]
        ok_amount &= bool(np.allclose(pl.amount[t], expect, rtol=0, atol=1e-12))
    alt = PolicyArrays("halve probability instead", pl.war_p, np.where(h[None, :], pl.q * 0.5, pl.q),
                       np.where(h[None, :], V[None, :], pl.amount), pl.spend, pl.analytic_el)
    m_val, m_prob = analytic_moments(pl), analytic_moments(alt)
    return {"n_hardened_regions": int(h.sum()),
            "hardened_regions_value_M": [float(v) for v in V[h]],
            "q_unchanged_by_hardening": ok_q,
            "amount_is_half_value_on_hardened_and_full_value_elsewhere": ok_amount,
            "engine_expected_loss_M": round(pl.analytic_el, 4),
            "simulator_expected_loss_exact_M": round(float((pl.war_p * (pl.q * pl.amount).sum(1)).sum()), 4),
            "exact_sd_halve_value_M (engine reading, used)": round(m_val["sd"], 2),
            "exact_sd_halve_probability_M (alternative)": round(m_prob["sd"], 2),
            "exact_mean_halve_probability_M": round(m_prob["mean"], 4),
            "matches_engine": bool(ok_q and ok_amount and abs(m_val["mean"] - pl.analytic_el) < 1e-6)}


def old_vs_new_rows(pr: pd.DataFrame) -> list[dict]:
    """Old greedy-portfolio figures (results/monte_carlo, 1M paths) next to the new run."""
    old = json.load(open(OLD / "summary.json"))["pooled"]
    keys = ["spend_M", "mean", "sd", "p_zero_war_years", "VaR90", "CVaR90", "VaR95", "CVaR95", "VaR99", "CVaR99",
            "p_costs_more_than_do_nothing"]
    rows = []
    for k in keys:
        rows.append({"measure": k,
                     "old_recommended_greedy_1M": old["Recommended (pooled greedy)"][k],
                     "new_greedy_benchmark_rerun": float(pr.loc[GREEDY, k]),
                     "new_recommended_milp": float(pr.loc[REC, k]),
                     "new_minus_old_recommended": round(float(pr.loc[REC, k]) - old["Recommended (pooled greedy)"][k], 5),
                     "old_do_nothing_1M": old["Do nothing"][k], "new_do_nothing_rerun": float(pr.loc["Do nothing", k])})
    return rows


def main(n_paths: int = DEFAULT_PATHS, seed: int = SEED, out: Path = OUT) -> dict:
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    G = load_grid()
    paths, derived = forecast_paths()
    allp = {**paths, **derived}
    pk, contents = build_policies(G, allp)
    names = list(pk)
    hchk = hardening_check(pk[REC], allp[POOLED], G)
    assert hchk["matches_engine"], hchk
    print(f"  policies built, hardening check passed ({time.time() - t0:.0f}s)", flush=True)

    val, risk, corr, cdiff = [], [], [], []
    stake_costs: dict[str, np.ndarray] = {}
    pooled_losses, pooled_pols = None, None
    for f in [POOLED] + STAKEHOLDERS:
        pols = [policy_arrays(n, pk[n], allp[f], G) for n in names]
        rhos = RHOS_POOLED if f == POOLED else (0.0,)
        L = simulate_losses(pols, n_paths, seed, rhos)
        val += validation_rows(f, pols, L[0.0])
        for r in rhos:
            risk += risk_rows(f, r, pols, L[r])
        cdiff += cvar_difference_rows(f, pols, L[0.0], ref=1)
        if f in STAKEHOLDERS:
            stake_costs[f] = (L[0.0] + np.array([pl.spend for pl in pols])[:, None]).astype(np.float32)
        else:
            pooled_losses, pooled_pols = L, pols
            for r in rhos:
                for j, pl in enumerate(pols):
                    an = analytic_moments(pl, r)
                    m, se = mean_se(L[r][j])
                    v, c = var_cvar(L[r][j] + pl.spend, 0.95)
                    v99, c99 = var_cvar(L[r][j] + pl.spend, 0.99)
                    corr.append({"policy": pl.name, "rho": r, "analytic_mean_loss_M": round(an["mean"], 2),
                                 "mc_mean_loss_M": round(m, 2), "mc_se_M": round(se, 2),
                                 "z_score": round((m - an["mean"]) / se, 3), "analytic_sd_M": round(an["sd"], 2),
                                 "mc_sd_M": round(float(L[r][j].std(ddof=1)), 2), "VaR95_cost_M": round(v, 2),
                                 "CVaR95_cost_M": round(c, 2), "VaR99_cost_M": round(v99, 2),
                                 "CVaR99_cost_M": round(c99, 2),
                                 "mean_cost_M": round(float(m + pl.spend), 2)})
        print(f"  {f}: done ({time.time() - t0:.0f}s)", flush=True)

    val_df, risk_df, corr_df = pd.DataFrame(val), pd.DataFrame(risk), pd.DataFrame(corr)
    corr_df["rank_by_CVaR95_within_rho"] = corr_df.groupby("rho")["CVaR95_cost_M"].rank(method="min").astype(int)
    corr_df["rank_by_mean_within_rho"] = corr_df.groupby("rho")["mean_cost_M"].rank(method="min").astype(int)
    val_df.to_csv(out / "validation.csv", index=False)
    risk_df.to_csv(out / "risk_measures.csv", index=False)
    corr_df.to_csv(out / "correlation_sensitivity.csv", index=False)
    pd.DataFrame(contents).to_csv(out / "policies.csv", index=False)
    war_year_distribution(pooled_pols).to_csv(out / "war_years_distribution_pooled.csv", index=False)
    json.dump(hchk, open(out / "hardening_check.json", "w"), indent=2)

    # "One stakeholder is right" mixture (same construction as the original run)
    mix = np.concatenate([stake_costs[f] for f in STAKEHOLDERS], axis=1).astype(np.float64)
    mix_rows = []
    for j, n in enumerate(names):
        prow = next(r for r in risk if r["forecast"] == POOLED and r["rho"] == 0 and r["policy"] == n)
        sm = summarise(mix[j])
        mix_rows.append({"policy": n, "pooled_mean": prow["mean"], "mixture_mean": round(sm["mean"], 2),
                         "pooled_sd": prow["sd"], "mixture_sd": round(sm["sd"], 2),
                         "pooled_CVaR95": prow["CVaR95"], "mixture_CVaR95": round(sm["CVaR95"], 2),
                         "pooled_CVaR99": prow["CVaR99"], "mixture_CVaR99": round(sm["CVaR99"], 2),
                         "pooled_p_costs_more_than_do_nothing": prow["p_costs_more_than_do_nothing"],
                         "mixture_p_costs_more_than_do_nothing": round(float((mix[j] > mix[0] + 1e-6).mean()), 5)})
    mix_df = pd.DataFrame(mix_rows)
    mix_df["mixture_rank_by_CVaR95"] = mix_df["mixture_CVaR95"].rank(method="min").astype(int)
    mix_df.to_csv(out / "mixture_of_stakeholders.csv", index=False)
    del mix, stake_costs

    cv = risk_df[risk_df.rho == 0][["forecast", "policy", "spend_M", "mean", "sd", "CVaR95", "CVaR95_se", "CVaR99",
                                    "p_costs_more_than_do_nothing"]].copy()
    cv["rank_by_mean"] = cv.groupby("forecast")["mean"].rank(method="min").astype(int)
    cv["rank_by_CVaR95"] = cv.groupby("forecast")["CVaR95"].rank(method="min").astype(int)
    cv = cv.merge(pd.DataFrame(cdiff), on=["forecast", "policy"])
    cv.to_csv(out / "cvar_comparison.csv", index=False)

    qs = np.round(np.arange(0, 100.01, 0.5), 1)
    dist = {"percentile": qs}
    for j, pl in enumerate(pooled_pols):
        dist[pl.name] = np.quantile(pooled_losses[0.0][j] + pl.spend, qs / 100, method="inverted_cdf").round(2)
    pd.DataFrame(dist).to_csv(out / "total_cost_percentiles_pooled.csv", index=False)

    plot_distribution(pooled_losses[0.0][0], pooled_losses[0.0][1] + pooled_pols[1].spend, pooled_pols[1].spend,
                      out / "loss_distribution_pooled.png")
    plot_tails(pooled_losses, pooled_pols, out / "correlation_tails_pooled.png")

    pr = risk_df[(risk_df.forecast == POOLED) & (risk_df.rho == 0)].set_index("policy")
    ovn = pd.DataFrame(old_vs_new_rows(pr))
    ovn.to_csv(out / "old_vs_new_pooled.csv", index=False)
    pcv = cv[cv.forecast == POOLED].set_index("policy")
    rec_vs_greedy = pcv.loc[GREEDY]
    summary = {
        "n_paths": n_paths, "seed": seed, "chunk": 50_000, "focus_policy": REC,
        "model": "war ~ Bernoulli(p_t*d_t) per year independently (d_t = 0.85 in diplomacy years); given war each "
                 "in-country region damaged ~ Bernoulli(q_it) independently (residual after protection); loss = "
                 "V * damage factor (0.5 on hardened regions, as in the engine); undiscounted; total cost = spend + loss",
        "hardening_check": hchk,
        "validation_all_within_4se": bool(val_df.within_4se.all()),
        "validation_all_in_ci99": bool(val_df.analytic_in_ci99.all()),
        "validation_max_abs_z": float(val_df.z_score.abs().max()),
        "validation_recommended_by_forecast": val_df[val_df.policy == REC][
            ["forecast", "analytic_expected_loss_M", "mc_mean_loss_M", "mc_standard_error_M", "z_score",
             "within_4se"]].to_dict("records"),
        "pooled": {p: {k: (float(pr.loc[p, k]) if not isinstance(pr.loc[p, k], str) else pr.loc[p, k])
                       for k in ["spend_M", "mean", "mean_se", "sd", "p_zero_war_years", "p_zero_damage", "p50",
                                 "VaR90", "CVaR90", "CVaR90_se", "VaR95", "CVaR95", "CVaR95_se", "VaR99", "CVaR99",
                                 "CVaR99_se", "max", "p_costs_more_than_do_nothing",
                                 "p_costs_more_and_no_war_do_nothing", "p_costs_more_despite_war_damage",
                                 "expected_saving_vs_do_nothing_M", "median_saving_vs_do_nothing_M"]}
                   for p in pr.index},
        "cvar95_best_policy_pooled": pcv["CVaR95"].idxmin(),
        "mean_best_policy_pooled": pcv["mean"].idxmin(),
        "cvar95_best_policy_by_forecast": cv.loc[cv.groupby("forecast")["CVaR95"].idxmin(), ["forecast", "policy"]]
            .set_index("forecast")["policy"].to_dict(),
        "mean_best_policy_by_forecast": cv.loc[cv.groupby("forecast")["mean"].idxmin(), ["forecast", "policy"]]
            .set_index("forecast")["policy"].to_dict(),
        "greedy_minus_recommended_pooled": {"mean_M": float(rec_vs_greedy["mean_minus_recommended_M"]),
                                            "mean_se_M": float(rec_vs_greedy["mean_diff_se_M"]),
                                            "CVaR95_M": float(rec_vs_greedy["CVaR95_minus_recommended_M"]),
                                            "CVaR95_se_M": float(rec_vs_greedy["CVaR95_diff_se_M"])},
        "cvar95_best_policy_by_rho_pooled": corr_df.loc[corr_df.groupby("rho")["CVaR95_cost_M"].idxmin(),
                                                        ["rho", "policy"]].set_index("rho")["policy"].to_dict(),
        "old_vs_new_pooled": ovn.to_dict(orient="records"),
        "correlation": corr_df.to_dict(orient="records"),
        "mixture_of_stakeholders": mix_df.to_dict(orient="records"),
        "runtime_s": round(time.time() - t0, 1),
    }
    json.dump(summary, open(out / "summary.json", "w"), indent=2, default=str)
    print(f"Monte Carlo v2 done: {n_paths:,} paths x {len(names)} policies x 6 forecasts in {summary['runtime_s']}s")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=DEFAULT_PATHS)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()
    main(a.paths, a.seed)
