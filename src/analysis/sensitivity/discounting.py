"""Discounting sensitivity (an interpretation: the case itself is undiscounted).

Present value of a year-t flow X_t is X_t / (1+r)^t with t = 0 for 2027 (start-of-horizon
convention). The same factor is applied to both cash costs and expected losses in each year;
post-2031 payments (only from a WMP started in 2030, none in the recommended portfolio) use t = 5.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .model_access import ANNUAL_CAP, ENGINE_EVALUATE, S4, Context
from .wrapper import evaluate_params, greedy_params, params

GREEN_BOOK = 0.035      # UK HM Treasury Green Book social time preference rate (years 0-30)


def pv_curve(ctx: Context, rates: np.ndarray) -> pd.DataFrame:
    """PV of do-nothing, portfolio spend, portfolio loss and saving for the FIXED portfolio."""
    rows = []
    for r in rates:
        P = params(discount_rate=float(r))
        dn = evaluate_params({}, ctx.p, ctx.G, P)
        pf = evaluate_params(ctx.pkg, ctx.p, ctx.G, P)
        rows.append(dict(discount_rate=float(r), do_nothing_pv_M=dn["total_cost"],
                         portfolio_spend_pv_M=pf["total_spend"], portfolio_el_pv_M=pf["total_el"],
                         portfolio_total_pv_M=pf["total_cost"], saving_pv_M=dn["total_cost"] - pf["total_cost"],
                         saving_pct_of_do_nothing=(dn["total_cost"] - pf["total_cost"]) / dn["total_cost"],
                         benefit_cost_ratio=(dn["total_cost"] - pf["total_el"]) / pf["total_spend"]))
    return pd.DataFrame(rows)


def reoptimise(ctx: Context, rates: tuple[float, ...] = (0.0, GREEN_BOOK, 0.07),
               cap: float = ANNUAL_CAP) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Re-run the engine's greedy() with a PV objective at each rate (nominal annual cash cap).
    Returns (summary per rate, step-by-step selection per rate)."""
    summary, steps_rows = [], []
    for r in rates:
        P = params(discount_rate=r)
        t0 = time.time()
        pkg, steps = greedy_params(ctx.p, ctx.G, P, cap=cap)
        dn = evaluate_params({}, ctx.p, ctx.G, P)["total_cost"]
        e = evaluate_params(pkg, ctx.p, ctx.G, P)
        nominal = ENGINE_EVALUATE(pkg, ctx.p, ctx.G)
        fixed = evaluate_params(ctx.pkg, ctx.p, ctx.G, P)["total_cost"]
        summary.append(dict(discount_rate=r, n_measures=len(steps), do_nothing_pv_M=dn,
                            reoptimised_total_pv_M=e["total_cost"], reoptimised_saving_pv_M=dn - e["total_cost"],
                            recommended_portfolio_saving_pv_M=dn - fixed,
                            reoptimised_nominal_spend_M=nominal["total_spend"],
                            reoptimised_nominal_total_M=nominal["total_cost"],
                            reoptimised_undiscounted_saving_M=ENGINE_EVALUATE({}, ctx.p, ctx.G)["total_cost"] - nominal["total_cost"],
                            undiscounted_improvement_vs_recommended_M=ENGINE_EVALUATE(ctx.pkg, ctx.p, ctx.G)["total_cost"] - nominal["total_cost"],
                            reoptimised_post2031_M=nominal["post2031"],
                            reoptimised_identical_overlap=bool(S4.identical_overlap(pkg)),
                            same_measures_as_recommended=sorted(s["cid"] for s in steps) == sorted(s["cid"] for s in ctx.steps),
                            same_measures_and_years=sorted((s["cid"], s["start_year"]) for s in steps)
                            == sorted((s["cid"], s["start_year"]) for s in ctx.steps),
                            peak_annual_spend_M=float(nominal["spend"].max()), runtime_s=round(time.time() - t0, 1)))
        for s in steps:
            steps_rows.append(dict(discount_rate=r, step=s["step"], measure=s["measure"], cid=s["cid"],
                                   start_year=s["start_year"], financing=s["financing"],
                                   total_cost_after_pv_M=float(s["total_cost_after"])))
    return pd.DataFrame(summary), pd.DataFrame(steps_rows)


def instalment_breakeven_rates() -> list[dict]:
    """Discount rate at which paying in instalments (purchase x 1.10 spread equally from the purchase
    year to 2031, the engine's catalogue rule) has the same PV as paying cash in the purchase year.
    Above this rate instalments are cheaper in PV, which is why the 7 % re-optimisation finances
    everything. Computed with the engine's own cash-flow function on a $1M purchase."""
    from scipy.optimize import brentq
    from .model_access import YEARS
    rows = []
    for y in YEARS[:-1]:
        inst = S4.catalogue_cash(1.0, 0.0, y, True)
        pv = lambda r: sum(v * (1 + r) ** -(yy - y) for yy, v in inst.items() if v) - 1.0
        rows.append(dict(purchase_year=y, n_instalments=2031 - y + 1, breakeven_rate=float(brentq(pv, 1e-9, 1.0))))
    return rows
