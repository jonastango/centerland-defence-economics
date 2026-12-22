"""Structural break-evens: parameter values at which the FIXED recommended portfolio stops
beating doing nothing (saving = 0), found by bracketing + Brent's method (scipy.optimize.brentq)."""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .model_access import Context
from .tornado import LABELS, TORNADO_KEYS, UNIT_BOUNDED
from .wrapper import DEFAULTS, evaluate_params, params, saving, with_effectiveness_multiplier


def _root(f: Callable[[float], float], lo: float, hi: float) -> float | None:
    """Root of f on [lo, hi] if f changes sign there, else None."""
    flo, fhi = f(lo), f(hi)
    if np.sign(flo) == np.sign(fhi):
        return None
    return float(brentq(f, lo, hi, xtol=1e-10))


def effectiveness_breakeven(ctx: Context) -> dict:
    """Common multiplier m on every protective effect (aerial, radar, tank, hardening, diplomacy,
    WMP) below which the portfolio no longer beats doing nothing."""
    f = lambda m: saving(ctx.pkg, ctx.p, ctx.G, with_effectiveness_multiplier(params(), m))
    m = _root(f, 0.0, 1.0)
    return dict(breakeven_multiplier=m, saving_at_m0_M=f(0.0), saving_at_m1_M=f(1.0),
                implied_values={k: DEFAULTS[k] * m for k in ("eff_fighter", "eff_drone", "radar_bonus",
                                                             "tank_reduction", "diplomacy_reduction")})


def war_breakeven(ctx: Context) -> dict:
    """War-probability scale s below which the portfolio no longer pays, numerically and analytically.
    Saving(s) = s*(B - L) - S while s*p_t <= 1, so s* = S / (B - L) with B, L, S at s = 1."""
    f = lambda s: saving(ctx.pkg, ctx.p, ctx.G, params(war_scale=s))
    s_num = _root(f, 1e-6, 1.0)
    B = evaluate_params({}, ctx.p, ctx.G)["total_el"]
    e = evaluate_params(ctx.pkg, ctx.p, ctx.G)
    s_an = e["total_spend"] / (B - e["total_el"])
    stake = {n: float(np.sum(pp) / np.sum(ctx.p)) for n, pp in ctx.paths.items()}
    return dict(breakeven_scale_numeric=s_num, breakeven_scale_analytic=s_an,
                pooled_cumulative_probability=float(np.sum(ctx.p)),
                breakeven_cumulative_probability=float(np.sum(ctx.p) * s_num),
                breakeven_mean_annual_probability=float(np.mean(ctx.p) * s_num),
                forecast_scale_equivalents=stake)


def single_parameter_breakevens(ctx: Context) -> pd.DataFrame:
    """For each parameter alone: the value giving saving = 0 within its feasible domain
    ([0, 1] for probabilities/reductions, [0, 10] x case value for scales), if any."""
    rows = []
    for k in TORNADO_KEYS:
        hi = 1.0 if k in UNIT_BOUNDED else 10.0 * DEFAULTS[k]
        f = lambda v, k=k: saving(ctx.pkg, ctx.p, ctx.G, params(**{k: v}))
        root = _root(f, 0.0, hi)
        rows.append(dict(parameter=k, label=LABELS[k], case_value=DEFAULTS[k], domain_low=0.0, domain_high=hi,
                         saving_at_domain_low_M=f(0.0), saving_at_domain_high_M=f(hi), breakeven_value=root,
                         breakeven_relative_to_case=None if root is None else root / DEFAULTS[k]))
    return pd.DataFrame(rows)


def discount_breakeven(ctx: Context) -> float | None:
    """Discount rate above which the fixed portfolio stops paying (searched on [0, 100 %])."""
    return _root(lambda r: saving(ctx.pkg, ctx.p, ctx.G, params(discount_rate=r)), 0.0, 1.0)
