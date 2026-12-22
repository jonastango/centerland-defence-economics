"""Workstream D driver: run every sensitivity analysis and write results/sensitivity/.

    python3 src/analysis/sensitivity/run_sensitivity.py          # full run (about 4-6 min on 2 cores)
    python3 src/analysis/sensitivity/run_sensitivity.py --quick  # smaller Sobol, no re-optimisation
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
from analysis.sensitivity.model_access import (ENGINE_EVALUATE, OUT_DIR, REFERENCE,  # noqa: E402
                                               context)
from analysis.sensitivity.wrapper import evaluate_params, saving  # noqa: E402


def _json_default(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(type(o))


def verify_wrapper(ctx) -> dict:
    """Wrapper (full loop and shortcut) vs engine evaluate() at defaults; reference figures."""
    out = {}
    for name, pkg in (("do_nothing", {}), ("recommended", ctx.pkg)):
        e = ENGINE_EVALUATE(pkg, ctx.p, ctx.G)
        w = evaluate_params(pkg, ctx.p, ctx.G, force_full=True)
        out[name] = dict(engine_total_M=e["total_cost"], wrapper_total_M=w["total_cost"],
                         abs_diff_M=abs(e["total_cost"] - w["total_cost"]),
                         max_abs_diff_annual_el_M=float(np.abs(e["el"] - w["el"]).max()))
    e = ENGINE_EVALUATE(ctx.pkg, ctx.p, ctx.G)
    out["reference_checks"] = dict(
        baseline_ok=abs(out["do_nothing"]["engine_total_M"] - REFERENCE["baseline_el"]) < 0.01,
        spend_ok=abs(e["total_spend"] - REFERENCE["spend"]) < 0.01,
        total_ok=abs(e["total_cost"] - REFERENCE["portfolio_total"]) < 0.01,
        annual_spend_ok=bool(np.allclose(e["spend"], REFERENCE["annual_spend"])))
    return out


def main(quick: bool = False) -> dict:
    t0 = time.time()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ctx = context()
    summary: dict = dict(workstream="D: global sensitivity analysis", quick=quick)
    summary["wrapper_verification"] = verify_wrapper(ctx)
    base_saving = saving(ctx.pkg, ctx.p, ctx.G)
    summary["case_saving_M"] = base_saving
    summary["case_saving_pct"] = base_saving / REFERENCE["baseline_el"]
    e_dn, e_pf = evaluate_params({}, ctx.p, ctx.G), evaluate_params(ctx.pkg, ctx.p, ctx.G)
    summary["loss_avoided_M"] = e_dn["total_el"] - e_pf["total_el"]
    summary["benefit_cost_ratio"] = summary["loss_avoided_M"] / e_pf["total_spend"]
    print(f"[{time.time() - t0:5.1f}s] context + verification done; case saving ${base_saving:,.2f}M")

    # 1. Tornado ------------------------------------------------------------------------------
    tor = tornado.fixed_portfolio_tornado(ctx)
    tor.to_csv(OUT_DIR / "tornado_fixed_portfolio.csv", index=False)
    plots.tornado_chart(tor, OUT_DIR / "tornado.png")
    # value_scale is exactly confounded with war_scale: re-optimise only one of the pair
    top = [k for k in tor.parameter if k != "value_scale"][:4]
    top_eff = next(k for k in tor.parameter if k.startswith("eff_"))   # most influential effectiveness input
    if top_eff not in top:
        top.append(top_eff)
    summary["tornado_top_drivers"] = tor.head(8)[["rank", "parameter", "saving_low_M", "saving_high_M",
                                                  "swing_M", "elasticity"]].to_dict("records")
    if not quick:
        reo = tornado.reoptimised_tornado(ctx, top)
        reo.to_csv(OUT_DIR / "tornado_reoptimised.csv", index=False)
        summary["tornado_reoptimised"] = reo.drop(columns=["measures"]).to_dict("records")
    print(f"[{time.time() - t0:5.1f}s] tornado done; top drivers {top}")

    # 2. Sobol --------------------------------------------------------------------------------
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    summary["n_protection_classes"] = int(len(F.c_V))
    n = 2 ** 10 if quick else 2 ** 13
    variants = {"main": dict(), "with_discount": dict(include_discount=True),
                "equal_ranges": dict(war_range=(0.8, 1.2))}
    summary["sobol"] = {}
    titles = {"main": "Sobol indices of the saving (war scale 0.5-2x; other inputs +/-20%)",
              "with_discount": "Sobol indices incl. discount rate 0-10%",
              "equal_ranges": "Sobol indices with every input +/-20% (war scale 0.8-1.2x)"}
    results = {}
    for name, kw in variants.items():
        df, st = sobol.run_sobol(F, n_base=n, **kw)
        results[name] = df
        df.to_csv(OUT_DIR / f"sobol_{name}.csv", index=False)
        summary["sobol"][name] = dict(stats=st, indices=df.drop(columns=["label"]).to_dict("records"))
        plots.sobol_chart(df, OUT_DIR / ("sobol.png" if name == "main" else f"sobol_{name}.png"), titles[name])
        print(f"[{time.time() - t0:5.1f}s] Sobol {name} done")
    conv = [results["main"].assign(n_base=n)]
    for m in ((2 ** 8,) if quick else (2 ** 9, 2 ** 11)):
        conv.append(sobol.run_sobol(F, n_base=m)[0].assign(n_base=m))
    pd.concat(conv)[["n_base", "parameter", "S1", "S1_conf95", "ST", "ST_conf95"]].sort_values(
        ["parameter", "n_base"]).to_csv(OUT_DIR / "sobol_convergence.csv", index=False)
    print(f"[{time.time() - t0:5.1f}s] Sobol convergence done")

    # 3. Discounting --------------------------------------------------------------------------
    curve = discounting.pv_curve(ctx, np.round(np.arange(0, 0.1001, 0.005), 4))
    curve.to_csv(OUT_DIR / "discount_pv_curve.csv", index=False)
    plots.discount_chart(curve, OUT_DIR / "discounting.png")
    summary["discount_curve"] = curve[curve.discount_rate.isin([0.0, 0.035, 0.07, 0.10])].to_dict("records")
    if not quick:
        ds, dsteps = discounting.reoptimise(ctx)
        ds.to_csv(OUT_DIR / "discount_reoptimised_summary.csv", index=False)
        dsteps.to_csv(OUT_DIR / "discount_reoptimised_steps.csv", index=False)
        summary["discount_reoptimised"] = ds.to_dict("records")
    summary["instalment_breakeven_rates"] = discounting.instalment_breakeven_rates()
    print(f"[{time.time() - t0:5.1f}s] discounting done")

    # 4. Break-evens --------------------------------------------------------------------------
    summary["breakeven_effectiveness"] = breakeven.effectiveness_breakeven(ctx)
    summary["breakeven_war"] = breakeven.war_breakeven(ctx)
    summary["breakeven_discount_rate"] = breakeven.discount_breakeven(ctx)
    single = breakeven.single_parameter_breakevens(ctx)
    single.to_csv(OUT_DIR / "breakeven_single_parameter.csv", index=False)
    summary["breakeven_single_parameter"] = single[single.breakeven_value.notna()].drop(
        columns=["label"]).to_dict("records")
    summary["runtime_s"] = round(time.time() - t0, 1)
    json.dump(summary, open(OUT_DIR / "summary.json", "w"), indent=2, default=_json_default)
    print(f"[{summary['runtime_s']:5.1f}s] all done -> {OUT_DIR}")
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    main(ap.parse_args().quick)
