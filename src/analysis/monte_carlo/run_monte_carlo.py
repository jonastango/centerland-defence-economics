"""Workstream C driver: Monte Carlo validation, risk measures, correlation sensitivity, CVaR comparison.

    python3 src/analysis/monte_carlo/run_monte_carlo.py            # 1,000,000 paths (about 2-3 min on 2 cores)
    python3 src/analysis/monte_carlo/run_monte_carlo.py --paths 200000

Outputs go to results/monte_carlo/.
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
sys.path.insert(0, str(HERE))
from ewc26_stage4 import load_grid, forecast_paths, evaluate, greedy, YEARS  # noqa: E402
from simulator import PolicyArrays, analytic_moments, policy_arrays, simulate_losses  # noqa: E402
from risk import Z99, mean_se, summarise, var_cvar  # noqa: E402

OUT = ROOT / "results" / "monte_carlo"
SEED = 20261222
CAP = 2500.0
POOLED = "Pooled mean (equal weights)"
STAKEHOLDERS = ["Defence Industry Executive", "Intelligence Director", "Minister of Finance", "The General", "The Public"]
RHOS_POOLED = (0.0, 0.2, 0.5)
ALT_SOURCES = ["Defence Industry Executive", "The General", "The Public"]   # greedy portfolios at cap 2500


def describe(pkg: dict) -> dict:
    """Plain summary of a package's contents."""
    aer = pkg.get("aerial", [])
    return {"fighter": sum(a["kind"] == "fighter" for a in aer), "ad_battery": sum(a["kind"] == "ad" for a in aer),
            "drones": sum(a.get("n", 1) for a in aer if a["kind"] == "drone"),
            "drone_factory": bool(pkg.get("factory")), "tank": len(pkg.get("tank", [])),
            "radar": len(pkg.get("radar", [])), "hardening": len(pkg.get("hardening", [])),
            "wmp": bool(pkg.get("wmp")), "diplomacy_years": sorted(pkg.get("diplomacy", []))}


def build_policies(G: dict, allp: dict) -> tuple[dict[str, dict], list[dict]]:
    """Do nothing, the recommended portfolio and the alternative greedy portfolios (all at the $2,500M cap)."""
    pk = {"Do nothing": {}}
    pk["Recommended (pooled greedy)"], _ = greedy(allp[POOLED], G, cap=CAP)
    for s in ALT_SOURCES:
        pk[f"Greedy for {s}"], _ = greedy(allp[s], G, cap=CAP)
    rows = []
    for name, pkg in pk.items():
        e = evaluate(pkg, allp[POOLED], G)
        rows.append({"policy": name, "spend_M": round(e["total_spend"], 2),
                     "annual_spend_M": e["spend"].round(2).tolist(), **describe(pkg)})
    return pk, rows


def validation_rows(forecast: str, pols: list[PolicyArrays], loss: np.ndarray) -> list[dict]:
    rows = []
    for j, pl in enumerate(pols):
        m, se = mean_se(loss[j])
        an = analytic_moments(pl)
        rows.append({"forecast": forecast, "policy": pl.name, "analytic_expected_loss_M": round(pl.analytic_el, 2),
                     "mc_mean_loss_M": round(m, 2), "mc_standard_error_M": round(se, 2),
                     "ci99_low_M": round(m - Z99 * se, 2), "ci99_high_M": round(m + Z99 * se, 2),
                     "z_score": round((m - pl.analytic_el) / se, 3) if se > 0 else 0.0,
                     "analytic_in_ci99": bool(abs(m - pl.analytic_el) <= Z99 * se + 1e-9),
                     "within_4se": bool(abs(m - pl.analytic_el) <= 4 * se + 1e-9),
                     "analytic_sd_M": round(an["sd"], 2), "mc_sd_M": round(float(loss[j].std(ddof=1)), 2),
                     "analytic_p_zero_war_years": round(an["p_zero_war_years"], 5),
                     "mc_p_zero_war_loss": round(float((loss[j] == 0).mean()), 5)})
    return rows


def risk_rows(forecast: str, rho: float, pols: list[PolicyArrays], loss: np.ndarray) -> list[dict]:
    """Distribution of total cost (spend + loss) for each policy, plus ex-post comparison with do nothing (row 0)."""
    dn_cost = loss[0] + pols[0].spend
    rows = []
    for j, pl in enumerate(pols):
        cost = loss[j] + pl.spend
        saving = dn_cost - cost
        rows.append({"forecast": forecast, "rho": rho, "policy": pl.name, "spend_M": round(pl.spend, 2),
                     "p_zero_war_years": round(float(np.prod(1 - pl.war_p)), 5),
                     "p_zero_damage": round(float((loss[j] == 0).mean()), 5),
                     **{k: round(v, 2) for k, v in summarise(cost).items()},
                     "p_costs_more_than_do_nothing": round(float((cost > dn_cost + 1e-9).mean()), 5),
                     "p_costs_more_and_no_war_do_nothing": round(float(((cost > dn_cost + 1e-9) & (loss[0] == 0)).mean()), 5),
                     "p_costs_more_despite_war_damage": round(float(((cost > dn_cost + 1e-9) & (loss[0] > 0)).mean()), 5),
                     "expected_saving_vs_do_nothing_M": round(float(saving.mean()), 2),
                     "median_saving_vs_do_nothing_M": round(float(np.median(saving)), 2),
                     "p5_saving_M": round(float(np.quantile(saving, 0.05)), 2),
                     "p95_saving_M": round(float(np.quantile(saving, 0.95)), 2)})
    return rows


def cvar_difference_rows(forecast: str, pols: list[PolicyArrays], loss: np.ndarray, ref: int = 1,
                         alpha: float = 0.95, n_batches: int = 50) -> list[dict]:
    """CVaR(policy) - CVaR(recommended) with a paired batch-means standard error (common random numbers)."""
    rows = []
    for j, pl in enumerate(pols):
        cj, cr = loss[j] + pl.spend, loss[ref] + pols[ref].spend
        d = var_cvar(cj, alpha)[1] - var_cvar(cr, alpha)[1]
        bd = [var_cvar(a, alpha)[1] - var_cvar(b, alpha)[1]
              for a, b in zip(np.array_split(cj, n_batches), np.array_split(cr, n_batches))]
        dm = float(cj.mean() - cr.mean())
        dse = float((cj - cr).std(ddof=1) / np.sqrt(cj.size))
        rows.append({"forecast": forecast, "policy": pl.name, "mean_minus_recommended_M": round(dm, 2),
                     "mean_diff_se_M": round(dse, 2), "CVaR95_minus_recommended_M": round(d, 2),
                     "CVaR95_diff_se_M": round(float(np.std(bd, ddof=1) / np.sqrt(n_batches)), 2)})
    return rows


def war_year_distribution(pols: list[PolicyArrays]) -> pd.DataFrame:
    """Exact distribution of the number of war years (Poisson-binomial) for each policy."""
    rows = []
    for pl in pols:
        dist = np.array([1.0])
        for w in pl.war_p:
            dist = np.convolve(dist, [1 - w, w])
        rows += [{"policy": pl.name, "war_years": k, "probability": round(float(d), 6)} for k, d in enumerate(dist)]
    return pd.DataFrame(rows)


def plot_distribution(dn: np.ndarray, port: np.ndarray, spend: float, path: Path) -> None:
    """Histogram and CDF of five-year total cost: do nothing vs the recommended portfolio (pooled, rho = 0)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, orange, ink, ink2 = "#257de0", "#f47230", "#191919", "#666666"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))
    bins = np.arange(0, max(dn.max(), port.max()) / 1000 + 5, 2.5)
    notes: list[str] = []
    for x, col, lab in ((dn, blue, "Do nothing"), (port, orange, f"Recommended portfolio (spend ${spend/1000:,.1f}bn)")):
        ax1.hist(x / 1000, bins=bins, weights=np.full(x.size, 100 / x.size), color=col, alpha=0.55, label=lab,
                 edgecolor="white", linewidth=0.5)
        ax1.axvline(x.mean() / 1000, color=col, lw=2, ls="--")
        xs = np.sort(x) / 1000
        ax2.plot(xs, np.arange(1, xs.size + 1) / xs.size, color=col, lw=2, label=lab)
        v, c = var_cvar(x, 0.95)
        ax2.plot([v / 1000], [0.95], "o", color=col, ms=8, mec="white")
        notes.append(f"{lab.split(' (')[0]}: mean ${x.mean()/1000:,.1f}bn, VaR95 ${v/1000:,.1f}bn, CVaR95 ${c/1000:,.1f}bn")
    ax2.text(0.98, 0.04, "\n".join(notes), transform=ax2.transAxes, ha="right", va="bottom", fontsize=9, color=ink)
    ax1.set_title(f"Five-year total cost, % of {dn.size:,} simulated paths\n(dashed = mean)", color=ink, fontsize=11)
    ax1.set_xlabel("Total cost = spend + war damage, 2027-31 ($bn)", color=ink2)
    ax1.set_ylabel("% of paths per $2.5bn bin", color=ink2)
    ax2.set_title("Cumulative distribution (dot = 95% VaR)", color=ink, fontsize=11)
    ax2.set_xlabel("Total cost = spend + war damage, 2027-31 ($bn)", color=ink2)
    ax2.set_ylabel("P(total cost ≤ x)", color=ink2)
    for ax in (ax1, ax2):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25, lw=0.6)
        ax.legend(frameon=False, fontsize=9, loc="center right" if ax is ax2 else "upper right")
    fig.suptitle("Monte Carlo: pooled forecast, independent damages (case assumptions)", color=ink, fontsize=12)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_tails(losses: dict[float, np.ndarray], pols: list[PolicyArrays], path: Path) -> None:
    """Exceedance curves P(total cost > x) on a log scale for rho in RHOS_POOLED (do nothing and recommended)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    cols = {0.0: "#257de0", 0.2: "#f47230", 0.5: "#00b894"}
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, j in zip(axes, (0, 1)):
        for r, L in losses.items():
            xs = np.sort(L[j] + pols[j].spend) / 1000
            ex = 1 - np.arange(1, xs.size + 1) / xs.size
            lab = "ρ = 0 (case: independent)" if r == 0 else f"ρ = {r} (sensitivity)"
            ax.plot(xs[:-1], ex[:-1], color=cols[r], lw=2, label=lab)
        ax.set_yscale("log")
        ax.set_ylim(1e-4, 1)
        ax.set_title(pols[j].name, fontsize=11, color="#191919")
        ax.set_xlabel("Five-year total cost ($bn)", color="#666666")
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(alpha=0.25, lw=0.6, which="both")
        ax.legend(frameon=False, fontsize=9)
    axes[0].set_ylabel("P(total cost > x), log scale", color="#666666")
    fig.suptitle("Correlated damage given war: same mean, fatter tails (pooled forecast, Gaussian copula)",
                 fontsize=12, color="#191919")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(n_paths: int = 1_000_000, seed: int = SEED, out: Path = OUT) -> dict:
    t0 = time.time()
    out.mkdir(parents=True, exist_ok=True)
    G = load_grid()
    paths, derived = forecast_paths()
    allp = {**paths, **derived}
    pk, contents = build_policies(G, allp)
    names = list(pk)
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
        cdiff += cvar_difference_rows(f, pols, L[0.0])
        if f in STAKEHOLDERS:
            stake_costs[f] = (L[0.0] + np.array([pl.spend for pl in pols])[:, None]).astype(np.float32)
        if f == POOLED:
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
                                 "CVaR99_cost_M": round(c99, 2)})
        print(f"  {f}: done ({time.time() - t0:.0f}s)", flush=True)

    val_df, risk_df, corr_df = pd.DataFrame(val), pd.DataFrame(risk), pd.DataFrame(corr)
    val_df.to_csv(out / "validation.csv", index=False)
    risk_df.to_csv(out / "risk_measures.csv", index=False)
    corr_df.to_csv(out / "correlation_sensitivity.csv", index=False)
    pd.DataFrame(contents).to_csv(out / "policies.csv", index=False)
    war_year_distribution(pooled_pols).to_csv(out / "war_years_distribution_pooled.csv", index=False)

    # Mixture reading: "one of the five stakeholders is right" (each with weight 1/5, for the whole five years).
    # Its distribution is the equal-weight mixture of the five stakeholder distributions; same mean as the pooled
    # path (expected loss is linear in p) but war years become positively correlated, so the tails differ.
    mix = np.concatenate([stake_costs[f] for f in STAKEHOLDERS], axis=1).astype(np.float64)
    mix_rows = []
    for j, n in enumerate(names):
        pooled_row = next(r for r in risk if r["forecast"] == POOLED and r["rho"] == 0 and r["policy"] == n)
        sm = summarise(mix[j])
        mix_rows.append({"policy": n, "pooled_mean": pooled_row["mean"], "mixture_mean": round(sm["mean"], 2),
                         "pooled_sd": pooled_row["sd"], "mixture_sd": round(sm["sd"], 2),
                         "pooled_CVaR95": pooled_row["CVaR95"], "mixture_CVaR95": round(sm["CVaR95"], 2),
                         "pooled_CVaR99": pooled_row["CVaR99"], "mixture_CVaR99": round(sm["CVaR99"], 2),
                         "pooled_p_costs_more_than_do_nothing": pooled_row["p_costs_more_than_do_nothing"],
                         "mixture_p_costs_more_than_do_nothing": round(float((mix[j] > mix[0] + 1e-6).mean()), 5)})
    mix_df = pd.DataFrame(mix_rows)
    mix_df.to_csv(out / "mixture_of_stakeholders.csv", index=False)
    del mix, stake_costs

    # CVaR lens: rank every policy by mean and by CVaR95 under each forecast (rho = 0)
    cv = risk_df[risk_df.rho == 0][["forecast", "policy", "spend_M", "mean", "sd", "CVaR95", "CVaR95_se", "CVaR99",
                                    "p_costs_more_than_do_nothing"]].copy()
    cv["rank_by_mean"] = cv.groupby("forecast")["mean"].rank(method="min").astype(int)
    cv["rank_by_CVaR95"] = cv.groupby("forecast")["CVaR95"].rank(method="min").astype(int)
    cv = cv.merge(pd.DataFrame(cdiff), on=["forecast", "policy"])
    cv.to_csv(out / "cvar_comparison.csv", index=False)

    # Percentile table of the pooled distributions (for plotting elsewhere)
    qs = np.round(np.arange(0, 100.01, 0.5), 1)
    dist = {"percentile": qs}
    for j, pl in enumerate(pooled_pols):
        dist[pl.name] = np.quantile(pooled_losses[0.0][j] + pl.spend, qs / 100, method="inverted_cdf").round(2)
    pd.DataFrame(dist).to_csv(out / "total_cost_percentiles_pooled.csv", index=False)

    plot_distribution(pooled_losses[0.0][0], pooled_losses[0.0][1] + pooled_pols[1].spend, pooled_pols[1].spend,
                      out / "loss_distribution_pooled.png")
    plot_tails(pooled_losses, pooled_pols, out / "correlation_tails_pooled.png")

    pr = risk_df[(risk_df.forecast == POOLED) & (risk_df.rho == 0)].set_index("policy")
    pcv = cv[cv.forecast == POOLED].set_index("policy")
    summary = {
        "n_paths": n_paths, "seed": seed, "chunk": 50_000,
        "model": "war ~ Bernoulli(p_t*d_t) per year independently (d_t = 0.85 in diplomacy years); given war each "
                 "in-country region damaged ~ Bernoulli(q_it) independently (residual after protection); loss = "
                 "V * damage factor; undiscounted; total cost = spend + loss",
        "validation_all_within_4se": bool(val_df.within_4se.all()),
        "validation_all_in_ci99": bool(val_df.analytic_in_ci99.all()),
        "validation_max_abs_z": float(val_df.z_score.abs().max()),
        "pooled": {p: {k: (float(pr.loc[p, k]) if not isinstance(pr.loc[p, k], str) else pr.loc[p, k])
                       for k in ["spend_M", "mean", "mean_se", "sd", "p_zero_war_years", "p_zero_damage", "p50",
                                 "VaR90", "CVaR90", "VaR95", "CVaR95", "VaR99", "CVaR99", "max",
                                 "p_costs_more_than_do_nothing", "p_costs_more_and_no_war_do_nothing",
                                 "p_costs_more_despite_war_damage", "expected_saving_vs_do_nothing_M",
                                 "median_saving_vs_do_nothing_M"]} for p in pr.index},
        "cvar95_best_policy_pooled": pcv["CVaR95"].idxmin(),
        "mean_best_policy_pooled": pcv["mean"].idxmin(),
        "correlation": corr_df.to_dict(orient="records"),
        "mixture_of_stakeholders": mix_df.to_dict(orient="records"),
        "runtime_s": round(time.time() - t0, 1),
    }
    json.dump(summary, open(out / "summary.json", "w"), indent=2)
    print(f"Monte Carlo done: {n_paths:,} paths x {len(names)} policies x 6 forecasts in {summary['runtime_s']}s")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", type=int, default=1_000_000)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()
    main(a.paths, a.seed)
