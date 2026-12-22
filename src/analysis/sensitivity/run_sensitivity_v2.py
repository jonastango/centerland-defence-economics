"""Workstream D refresh (22 Dec): fixed-portfolio sensitivity for the MILP-optimal recommended portfolio.

    python3 src/analysis/sensitivity/run_sensitivity_v2.py           # about 1-2 min on 2 cores
    python3 src/analysis/sensitivity/run_sensitivity_v2.py --quick   # smaller Sobol samples

The recommendation changed from the greedy portfolio ($54,988.55M) to the MILP-proven optimum
(`portfolios.recommended(G)`, $51,207.71M). This driver reruns the analyses that hold the portfolio
FIXED (tornado, Sobol, discounting PV curve, break-evens) for the new portfolio and writes
results/sensitivity_v2/. The original results/sensitivity/ (greedy portfolio) are kept as history.

Not rerun: greedy re-optimisation under perturbed parameters. The best portfolio under perturbed
parameters would need MILP re-solves (Workstream A); a greedy re-run would no longer be a fair
"re-optimised" comparison because greedy is not optimal at the case values either.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))          # <worktree>/src

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from analysis.sensitivity import breakeven, discounting, plots, sobol, tornado  # noqa: E402
from analysis.sensitivity.fast import FixedPortfolioModel  # noqa: E402
from analysis.sensitivity.model_access import ENGINE_EVALUATE, ROOT, Context, context  # noqa: E402
from analysis.sensitivity.wrapper import DEFAULTS, evaluate_params, saving  # noqa: E402
from portfolios import greedy_benchmark, recommended  # noqa: E402

OUT_DIR = ROOT / "results" / "sensitivity_v2"
OLD_DIR = ROOT / "results" / "sensitivity"

#: Reference figures for the MILP-optimal recommended portfolio (run.py checks the same values).
REFERENCE_V2 = dict(spend=12450.0, portfolio_total=51207.71, baseline_el=79367.5)

#: Effectiveness inputs that can move the new portfolio (6 AD, 1 fighter, 7 tanks, 2 radars,
#: 3 hardened regions). Drones, diplomacy and WMP are absent, so their parameters cannot matter.
V2_PROTECTION_KEYS: tuple[str, ...] = ("eff_ad", "eff_fighter", "radar_bonus", "tank_reduction",
                                       "hardening_reduction")
IRRELEVANT_KEYS: tuple[str, ...] = ("eff_drone", "diplomacy_reduction", "wmp_multiplier")


def _json_default(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.bool_):
        return bool(o)
    raise TypeError(type(o))


def context_v2() -> Context:
    """Shared context with the recommended (MILP-optimal) portfolio as the fixed portfolio."""
    base = context()                  # grid, forecasts (also builds the greedy benchmark, ~8 s)
    return Context(G=base.G, p=base.p, paths=base.paths, pkg=recommended(base.G), steps=[])


def verify_wrapper(ctx: Context) -> dict:
    """Wrapper (full loop and shortcut) vs the engine's evaluate() at the case values (tolerance $0.01M)."""
    out = {}
    for name, pkg in (("do_nothing", {}), ("recommended_milp", ctx.pkg)):
        e = ENGINE_EVALUATE(pkg, ctx.p, ctx.G)
        full = evaluate_params(pkg, ctx.p, ctx.G, force_full=True)
        short = evaluate_params(pkg, ctx.p, ctx.G)
        out[name] = dict(engine_total_M=e["total_cost"], wrapper_full_loop_total_M=full["total_cost"],
                         wrapper_shortcut_total_M=short["total_cost"],
                         abs_diff_full_M=abs(e["total_cost"] - full["total_cost"]),
                         abs_diff_shortcut_M=abs(e["total_cost"] - short["total_cost"]),
                         max_abs_diff_annual_el_M=float(np.abs(e["el"] - full["el"]).max()))
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    one = {k: np.array([v]) for k, v in DEFAULTS.items()}
    fast = F.evaluate(one)
    e = ENGINE_EVALUATE(ctx.pkg, ctx.p, ctx.G)
    out["fast_model_total_M"] = float(fast["portfolio_total"][0])
    out["fast_model_abs_diff_M"] = abs(float(fast["portfolio_total"][0]) - e["total_cost"])
    out["reference_checks"] = dict(
        baseline_ok=abs(out["do_nothing"]["engine_total_M"] - REFERENCE_V2["baseline_el"]) < 0.01,
        spend_ok=abs(e["total_spend"] - REFERENCE_V2["spend"]) < 0.01,
        total_ok=abs(e["total_cost"] - REFERENCE_V2["portfolio_total"]) < 0.01,
        wrapper_within_0p01=max(out["do_nothing"]["abs_diff_full_M"], out["recommended_milp"]["abs_diff_full_M"],
                                out["fast_model_abs_diff_M"]) < 0.01)
    return out


def old_vs_new(new_tor: pd.DataFrame) -> pd.DataFrame:
    """Side-by-side tornado swings: greedy portfolio (results/sensitivity) vs the new portfolio."""
    old = pd.read_csv(OLD_DIR / "tornado_fixed_portfolio.csv")[["parameter", "rank", "swing_M", "elasticity"]]
    new = new_tor[["parameter", "label", "rank", "swing_M", "elasticity", "saving_low_M", "saving_high_M"]]
    m = new.merge(old, on="parameter", suffixes=("_new", "_old"), how="outer")
    return m.sort_values("rank_new").reset_index(drop=True)


def effectiveness_breakeven_v2(ctx: Context) -> dict:
    """Common effectiveness multiplier at which the new portfolio stops beating doing nothing,
    with the implied values of the inputs that matter for this portfolio."""
    be = breakeven.effectiveness_breakeven(ctx)
    m = be["breakeven_multiplier"]
    be["implied_values"] = {k: DEFAULTS[k] * m for k in V2_PROTECTION_KEYS}
    return be


def main(quick: bool = False) -> dict:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ctx = context_v2()
    summary: dict = dict(workstream="D refresh: sensitivity of the MILP-optimal recommended portfolio",
                         quick=quick, portfolio="portfolios.recommended(G) (data/portfolios/recommended_milp_optimum.csv)")
    summary["wrapper_verification"] = verify_wrapper(ctx)
    assert summary["wrapper_verification"]["reference_checks"]["wrapper_within_0p01"], "wrapper disagrees with evaluate()"
    base_saving = saving(ctx.pkg, ctx.p, ctx.G)
    e_dn, e_pf = evaluate_params({}, ctx.p, ctx.G), evaluate_params(ctx.pkg, ctx.p, ctx.G)
    summary.update(case_saving_M=base_saving, case_saving_pct=base_saving / e_dn["total_cost"],
                   portfolio_spend_M=e_pf["total_spend"], portfolio_el_M=e_pf["total_el"],
                   loss_avoided_M=e_dn["total_el"] - e_pf["total_el"],
                   benefit_cost_ratio=(e_dn["total_el"] - e_pf["total_el"]) / e_pf["total_spend"])
    gb = greedy_benchmark(ctx.G)
    summary["greedy_benchmark_case_saving_M"] = saving(gb, ctx.p, ctx.G)
    print(f"[{time.time() - t0:5.1f}s] verification done; case saving ${base_saving:,.2f}M")

    # 1. Tornado (fixed portfolio) -------------------------------------------------------------
    tor = tornado.fixed_portfolio_tornado(ctx)
    tor.to_csv(OUT_DIR / "tornado_fixed_portfolio.csv", index=False)
    plots.tornado_chart(tor, OUT_DIR / "tornado.png")
    cmp = old_vs_new(tor)
    cmp.to_csv(OUT_DIR / "tornado_old_vs_new.csv", index=False)
    summary["tornado_top_drivers"] = tor.head(10)[["rank", "parameter", "saving_low_M", "saving_high_M",
                                                   "swing_M", "elasticity"]].to_dict("records")
    summary["tornado_zero_swing_parameters"] = tor.loc[tor.swing_M < 1e-6, "parameter"].tolist()
    summary["tornado_effectiveness_swings"] = tor[tor.parameter.isin(V2_PROTECTION_KEYS + IRRELEVANT_KEYS)][
        ["parameter", "rank", "swing_M", "elasticity"]].to_dict("records")
    print(f"[{time.time() - t0:5.1f}s] tornado done")

    # 2. Sobol ---------------------------------------------------------------------------------
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    summary["n_protection_classes"] = int(len(F.c_V))
    n = 2 ** 10 if quick else 2 ** 13
    variants = {"main": dict(), "with_discount": dict(include_discount=True),
                "equal_ranges": dict(war_range=(0.8, 1.2))}
    titles = {"main": "Sobol indices of the saving, MILP portfolio (war scale 0.5-2x; other inputs +/-20%)",
              "with_discount": "Sobol indices incl. discount rate 0-10%, MILP portfolio",
              "equal_ranges": "Sobol indices with every input +/-20%, MILP portfolio"}
    summary["sobol"], results = {}, {}
    for name, kw in variants.items():
        df, st = sobol.run_sobol(F, n_base=n, protection_keys=V2_PROTECTION_KEYS, **kw)
        results[name] = df
        df.to_csv(OUT_DIR / f"sobol_{name}.csv", index=False)
        summary["sobol"][name] = dict(stats=st, indices=df.drop(columns=["label"]).to_dict("records"))
        plots.sobol_chart(df, OUT_DIR / ("sobol.png" if name == "main" else f"sobol_{name}.png"), titles[name])
        print(f"[{time.time() - t0:5.1f}s] Sobol {name} done")
    conv = [results["main"].assign(n_base=n)]
    for m in ((2 ** 8,) if quick else (2 ** 9, 2 ** 11)):
        conv.append(sobol.run_sobol(F, n_base=m, protection_keys=V2_PROTECTION_KEYS)[0].assign(n_base=m))
    pd.concat(conv)[["n_base", "parameter", "S1", "S1_conf95", "ST", "ST_conf95"]].sort_values(
        ["parameter", "n_base"]).to_csv(OUT_DIR / "sobol_convergence.csv", index=False)

    # 3. Discounting (fixed portfolio PV curve) ------------------------------------------------
    curve = discounting.pv_curve(ctx, np.round(np.arange(0, 0.1001, 0.005), 4))
    curve.to_csv(OUT_DIR / "discount_pv_curve.csv", index=False)
    plots.discount_chart(curve, OUT_DIR / "discounting.png")
    summary["discount_curve"] = curve[curve.discount_rate.isin([0.0, 0.035, 0.07, 0.10])].to_dict("records")
    summary["instalment_breakeven_rates"] = discounting.instalment_breakeven_rates()
    old_curve = pd.read_csv(OLD_DIR / "discount_pv_curve.csv")
    summary["discount_old_vs_new"] = [
        dict(discount_rate=r, old_greedy_saving_pv_M=float(old_curve.loc[np.isclose(old_curve.discount_rate, r), "saving_pv_M"].iloc[0]),
             new_milp_saving_pv_M=float(curve.loc[np.isclose(curve.discount_rate, r), "saving_pv_M"].iloc[0]))
        for r in (0.0, 0.035, 0.07, 0.10)]
    print(f"[{time.time() - t0:5.1f}s] discounting done")

    # 4. Break-evens ---------------------------------------------------------------------------
    summary["breakeven_effectiveness"] = effectiveness_breakeven_v2(ctx)
    summary["breakeven_war"] = breakeven.war_breakeven(ctx)
    summary["breakeven_discount_rate"] = breakeven.discount_breakeven(ctx)
    single = breakeven.single_parameter_breakevens(ctx)
    single.to_csv(OUT_DIR / "breakeven_single_parameter.csv", index=False)
    summary["breakeven_single_parameter"] = single[single.breakeven_value.notna()].drop(
        columns=["label"]).to_dict("records")
    old = json.load(open(OLD_DIR / "summary.json"))
    summary["old_greedy_portfolio"] = dict(
        case_saving_M=old["case_saving_M"], benefit_cost_ratio=old["benefit_cost_ratio"],
        breakeven_effectiveness_multiplier=old["breakeven_effectiveness"]["breakeven_multiplier"],
        breakeven_war_scale=old["breakeven_war"]["breakeven_scale_analytic"],
        breakeven_cumulative_probability=old["breakeven_war"]["breakeven_cumulative_probability"],
        sobol_main_mean_saving_M=old["sobol"]["main"]["stats"]["mean_saving_M"],
        sobol_main_war_scale_ST=next(r["ST"] for r in old["sobol"]["main"]["indices"] if r["parameter"] == "war_scale"))
    summary["reoptimisation_note"] = ("Not rerun. Under perturbed parameters the optimal portfolio could change; "
                                      "finding it needs MILP re-solves (Workstream A). All figures here hold the "
                                      "MILP-optimal portfolio fixed.")
    summary["runtime_s"] = round(time.time() - t0, 1)
    json.dump(summary, open(OUT_DIR / "summary.json", "w"), indent=2, default=_json_default)
    print(f"[{summary['runtime_s']:5.1f}s] all done -> {OUT_DIR}")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    main(ap.parse_args().quick)
