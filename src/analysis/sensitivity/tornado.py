"""One-at-a-time (OAT) tornado sensitivity: each parameter +/-20 % with all others at case values."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .model_access import ANNUAL_CAP, Context
from .wrapper import DEFAULTS, THREAT_ZONES, VALUE_TIERS, greedy_params, params, saving

#: Human-readable labels; parameters bounded to [0, 1] are probabilities or fractional reductions.
LABELS: dict[str, str] = {
    "eff_ad": "AD battery reduction (0.40)", "eff_fighter": "Fighter reduction (0.50)",
    "eff_drone": "Drone reduction (0.30)", "radar_bonus": "Radar bonus (+0.10)",
    "tank_reduction": "Tank reduction (0.35, i.e. x0.65)",
    "hardening_reduction": "Hardening reduction (0.50)",
    "diplomacy_reduction": "Diplomacy reduction (0.15, i.e. x0.85)",
    "wmp_multiplier": "WMP reductions (5/10/15%) multiplier",
    **{f"q_{z}": f"Damage prob. {z.replace('_', ' ')} zone ({v:.2f})" for z, v in THREAT_ZONES.items()},
    **{f"v_{t}": f"Value tier {t.rsplit('_', 1)[0].replace('_', '/')} (${v:,.0f}M)" for t, v in VALUE_TIERS.items()},
    "value_scale": "All region values (scale)", "cost_scale": "All costs (scale)",
    "war_scale": "War probability path (scale)",
}
UNIT_BOUNDED = {k for k in DEFAULTS if k.startswith(("eff_", "q_")) or k.endswith("_reduction")
                or k == "radar_bonus"}
TORNADO_KEYS = [k for k in DEFAULTS if k != "discount_rate"]


def oat_range(key: str, rel: float = 0.20) -> tuple[float, float]:
    """(low, high) = default x (1 -/+ rel), clipped to [0, 1] for probabilities/reductions."""
    b = DEFAULTS[key]
    lo, hi = b * (1 - rel), b * (1 + rel)
    if key in UNIT_BOUNDED:
        lo, hi = max(lo, 0.0), min(hi, 1.0)
    return lo, hi


def fixed_portfolio_tornado(ctx: Context, rel: float = 0.20) -> pd.DataFrame:
    """Saving of the recommended portfolio vs do-nothing with the portfolio held fixed."""
    base = saving(ctx.pkg, ctx.p, ctx.G)
    rows = []
    for k in TORNADO_KEYS:
        lo, hi = oat_range(k, rel)
        s_lo = saving(ctx.pkg, ctx.p, ctx.G, params(**{k: lo}))
        s_hi = saving(ctx.pkg, ctx.p, ctx.G, params(**{k: hi}))
        rows.append(dict(parameter=k, label=LABELS[k], base_value=DEFAULTS[k], low_value=lo, high_value=hi,
                         saving_base_M=base, saving_low_M=s_lo, saving_high_M=s_hi,
                         swing_M=abs(s_hi - s_lo),
                         elasticity=((s_hi - s_lo) / base) / ((hi - lo) / DEFAULTS[k])))
    df = pd.DataFrame(rows).sort_values("swing_M", ascending=False).reset_index(drop=True)
    df.insert(0, "rank", np.arange(1, len(df) + 1))
    return df


def reoptimised_tornado(ctx: Context, keys: list[str], rel: float = 0.20,
                        cap: float = ANNUAL_CAP) -> pd.DataFrame:
    """Re-run the engine's greedy() at the low and high value of each key (about 7-15 s per run)."""
    rows = []
    for k in keys:
        for side, v in zip(("low", "high"), oat_range(k, rel)):
            P = params(**{k: v})
            t0 = time.time()
            pkg, steps = greedy_params(ctx.p, ctx.G, P, cap=cap)
            s_re = saving(pkg, ctx.p, ctx.G, P)
            s_fix = saving(ctx.pkg, ctx.p, ctx.G, P)
            rows.append(dict(parameter=k, side=side, value=v, saving_fixed_M=s_fix,
                             saving_reoptimised_M=s_re, reoptimisation_gain_M=s_re - s_fix,
                             best_known_saving_M=max(s_re, s_fix),
                             n_steps=len(steps), measures=" | ".join(f"{s['measure']} ({s['start_year']})" for s in steps),
                             same_measures_as_recommended=sorted(s["cid"] for s in steps)
                             == sorted(s["cid"] for s in ctx.steps),
                             same_measures_and_years=sorted((s["cid"], s["start_year"]) for s in steps)
                             == sorted((s["cid"], s["start_year"]) for s in ctx.steps),
                             runtime_s=round(time.time() - t0, 1)))
    return pd.DataFrame(rows)
