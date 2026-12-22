"""Variance-based global sensitivity (Sobol indices) of the fixed-portfolio saving, via SALib.

Sampling: Saltelli/Sobol' scheme (SALib.sample.sobol), N base samples -> N(k+2) model runs
(second-order indices off). Estimators: Saltelli (2010) S1 and Jansen ST, as implemented by
SALib.analyze.sobol; 95 % confidence intervals by bootstrap (1,000 resamples).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from SALib.analyze import sobol as sobol_analyze
from SALib.sample import sobol as sobol_sample

from .fast import FixedPortfolioModel
from .tornado import LABELS
from .wrapper import DEFAULTS, THREAT_ZONES, VALUE_TIERS

SEED = 20261222

#: Joint input ranges (independent uniform). Effectiveness, threat probabilities, value tiers and
#: costs: case value +/-20 % (diplomacy reduction 0.12-0.18); war-probability scale 0.5-2x.
#: Excluded because they cannot affect the FIXED portfolio (it contains no AD battery, hardening
#: or WMP): eff_ad, hardening_reduction, wmp_multiplier.
#: (That list is for the original greedy portfolio; run_sensitivity_v2 passes `protection_keys` for the
#: MILP-optimal portfolio, which has AD and hardening but no drones, diplomacy or WMP.) value_scale is excluded because it is
#: exactly confounded with war_scale (both multiply every loss) and the eight value tiers span it.


#: Inputs varied for the original greedy portfolio (fighter, drones, radar, tanks, diplomacy).
GREEDY_PORTFOLIO_KEYS: tuple[str, ...] = ("eff_fighter", "eff_drone", "radar_bonus", "tank_reduction",
                                          "diplomacy_reduction")


def problem(include_discount: bool = False, war_range: tuple[float, float] = (0.5, 2.0),
            protection_keys: tuple[str, ...] = GREEDY_PORTFOLIO_KEYS) -> dict:
    """SALib problem definition (names, bounds). war_range=(0.8, 1.2) gives the equal-width variant.
    `protection_keys` lists the effectiveness inputs that can affect the portfolio being analysed."""
    names, bounds = [], []
    for k in (*protection_keys,
              *[f"q_{z}" for z in THREAT_ZONES], *[f"v_{t}" for t in VALUE_TIERS], "cost_scale"):
        names.append(k)
        bounds.append([DEFAULTS[k] * 0.8, min(DEFAULTS[k] * 1.2, 1.0) if k.startswith("q_") else DEFAULTS[k] * 1.2])
    names.append("war_scale"); bounds.append(list(war_range))
    if include_discount:
        names.append("discount_rate"); bounds.append([0.0, 0.10])
    return dict(num_vars=len(names), names=names, bounds=bounds)


def run_sobol(model: FixedPortfolioModel, n_base: int = 2 ** 13, include_discount: bool = False,
              war_range: tuple[float, float] = (0.5, 2.0), seed: int = SEED,
              protection_keys: tuple[str, ...] = GREEDY_PORTFOLIO_KEYS) -> tuple[pd.DataFrame, dict]:
    """Sample, evaluate the saving and estimate S1/ST with 95 % bootstrap CIs."""
    prob = problem(include_discount, war_range, protection_keys)
    X = sobol_sample.sample(prob, n_base, calc_second_order=False, scramble=True, seed=seed)
    out = model.evaluate({k: X[:, j] for j, k in enumerate(prob["names"])})
    Y = out["saving"]
    Si = sobol_analyze.analyze(prob, Y, calc_second_order=False, num_resamples=1000,
                               conf_level=0.95, seed=seed)
    df = pd.DataFrame(dict(parameter=prob["names"], label=[LABELS.get(k, "Discount rate (0-10%)") for k in prob["names"]],
                           low=[b[0] for b in prob["bounds"]], high=[b[1] for b in prob["bounds"]],
                           S1=Si["S1"], S1_conf95=Si["S1_conf"], ST=Si["ST"], ST_conf95=Si["ST_conf"]))
    df = df.sort_values("ST", ascending=False).reset_index(drop=True)
    stats = dict(n_base=n_base, ranges={k: b for k, b in zip(prob["names"], prob["bounds"])}, n_model_runs=int(len(Y)), mean_saving_M=float(Y.mean()),
                 sd_saving_M=float(Y.std(ddof=1)), p05_saving_M=float(np.percentile(Y, 5)),
                 p50_saving_M=float(np.percentile(Y, 50)), p95_saving_M=float(np.percentile(Y, 95)),
                 share_of_samples_saving_negative=float((Y < 0).mean()),
                 sum_S1=float(Si["S1"].sum()), sum_ST=float(Si["ST"].sum()))
    return df, stats


def convergence(model: FixedPortfolioModel, sizes: tuple[int, ...] = (2 ** 9, 2 ** 11, 2 ** 13),
                seed: int = SEED) -> pd.DataFrame:
    """S1/ST for the top parameters at increasing sample sizes (stability check)."""
    rows = []
    for n in sizes:
        df, _ = run_sobol(model, n_base=n, seed=seed)
        for _, r in df.iterrows():
            rows.append(dict(n_base=n, parameter=r.parameter, S1=r.S1, S1_conf95=r.S1_conf95,
                             ST=r.ST, ST_conf95=r.ST_conf95))
    return pd.DataFrame(rows)
