"""Parameter-exposed re-computation of the engine's expected-loss calculation.

`evaluate()` in src/model/ewc26_stage4.py hard-codes the case's protection effectiveness values.
To perturb them without editing the engine, `evaluate_params` reproduces evaluate()'s loss loop
line for line with every case parameter taken from a flat parameter dict. Cash flows are NOT
re-implemented: they come from the engine's own evaluate() and are only scaled/discounted.

At the default parameters `evaluate_params` equals `evaluate` to < $0.01M (proved in
tests/test_sensitivity.py on the recommended portfolio, on do-nothing and on random portfolios).

Parameter conventions (all are case-given except the four scales and the discount rate):
    eff_ad, eff_fighter, eff_drone   aerial damage reduction (0.40, 0.50, 0.30)
    radar_bonus                      +percentage points to aerial reduction in radar range (0.10)
    tank_reduction                   1 - tank factor (0.35, i.e. x0.65)
    hardening_reduction              1 - hardening factor (0.50)
    diplomacy_reduction              1 - diplomacy factor on p_war (0.15, i.e. x0.85)
    wmp_multiplier                   scales the WMP reductions 5/10/15 % (1.0)
    q_<zone>                         conditional damage probability by threat zone (0.10 ... 0.80)
    v_<tier>                         multiplier on regions of a given case value tier (1.0)
    value_scale, cost_scale, war_scale   global multipliers (1.0)
    discount_rate                    annual discount rate applied to costs and losses (0.0)
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import numpy as np

from .model_access import ENGINE_EVALUATE, NY, YEARS, S4

THREAT_ZONES: dict[str, float] = {"very_low": 0.10, "low": 0.15, "medium": 0.25,
                                  "high": 0.40, "very_high": 0.80}
VALUE_TIERS: dict[str, float] = {"mountain_50": 50.0, "forest_100": 100.0, "rural_200": 200.0,
                                 "airport_1200": 1200.0, "city_reservoir_1600": 1600.0,
                                 "bridge_2100": 2100.0, "industrial_2300": 2300.0,
                                 "capital_3300": 3300.0}

EFFECTIVENESS_KEYS = ("eff_ad", "eff_fighter", "eff_drone", "radar_bonus", "tank_reduction",
                      "hardening_reduction", "diplomacy_reduction", "wmp_multiplier")

DEFAULTS: dict[str, float] = {
    "eff_ad": 0.40, "eff_fighter": 0.50, "eff_drone": 0.30, "radar_bonus": 0.10,
    "tank_reduction": 0.35, "hardening_reduction": 0.50, "diplomacy_reduction": 0.15,
    "wmp_multiplier": 1.0,
    **{f"q_{z}": v for z, v in THREAT_ZONES.items()},
    **{f"v_{t}": 1.0 for t in VALUE_TIERS},
    "value_scale": 1.0, "cost_scale": 1.0, "war_scale": 1.0, "discount_rate": 0.0,
}

#: Keys that require the full loss loop; if all are at default the cheap engine path is exact.
_LOSS_SHAPE_KEYS = tuple(k for k in DEFAULTS if k not in ("value_scale", "cost_scale",
                                                          "war_scale", "discount_rate"))


def params(**overrides: float) -> dict[str, float]:
    """Return a full parameter dict: defaults updated with `overrides` (unknown keys rejected)."""
    bad = set(overrides) - set(DEFAULTS)
    if bad:
        raise KeyError(f"unknown parameter(s): {sorted(bad)}")
    out = dict(DEFAULTS)
    out.update({k: float(v) for k, v in overrides.items()})
    return out


def with_effectiveness_multiplier(P: dict[str, float], m: float) -> dict[str, float]:
    """Scale every protective effect (aerial, radar, tank, hardening, diplomacy, WMP) by m."""
    Q = dict(P)
    for k in EFFECTIVENESS_KEYS:
        Q[k] = P[k] * m
    return Q


def discount_factors(rate: float, n: int = NY + 1) -> np.ndarray:
    """Present-value factors (1+r)^-t, t = 0 for 2027 (index n-1 = post-2031 payments, t = 5)."""
    return (1.0 + rate) ** -np.arange(n, dtype=float)


def zone_index(Q: np.ndarray) -> np.ndarray:
    """Map each cell's case damage probability to its threat-zone index (-1 if none, e.g. outside)."""
    idx = np.full(Q.shape, -1, int)
    for j, v in enumerate(THREAT_ZONES.values()):
        idx[np.isclose(Q, v)] = j
    return idx


def tier_index(V: np.ndarray) -> np.ndarray:
    """Map each cell's value to its case value tier index (-1 for $0, i.e. rivers/outside)."""
    idx = np.full(V.shape, -1, int)
    for j, v in enumerate(VALUE_TIERS.values()):
        idx[np.isclose(V, v)] = j
    return idx


def year_states(pkg: dict, G: dict) -> list[dict]:
    """Per-year protection state of a package, replicating evaluate()'s activation rules:
    delivery at start of purchase year, drones only from factory year + 2, tanks not on
    mountainous/river regions, hardening from its year, runway conversions to $1,200M."""
    V = G["V"].copy()
    for rw in pkg.get("runway", []):
        for (r, c) in rw.get("convert", []):
            V[r, c] = 1200.0
    fac = pkg.get("factory")
    kinds = ("ad", "fighter", "drone")
    states = []
    for y in YEARS:
        radar = np.zeros((16, 32), bool)
        for rd in pkg.get("radar", []):
            if rd["year"] <= y:
                radar |= rd["mask"]
        active = np.zeros((3, 16, 32), bool)
        for a in pkg.get("aerial", []):
            if a["year"] > y:
                continue
            if a["kind"] == "drone" and (not fac or fac["year"] + 2 > y):
                continue
            active[kinds.index(a["kind"])] |= a["mask"]
        tank = np.zeros((16, 32), bool)
        for t in pkg.get("tank", []):
            if t["year"] <= y:
                tank |= t["mask"]
        tank &= ~(G["MT"] | G["RV"])
        hard = np.zeros((16, 32), bool)
        for h in pkg.get("hardening", []):
            if h[2] <= y:
                hard[h[0], h[1]] = True
        states.append(dict(active=active, radar=radar, tank=tank, hard=hard, V=V))
    return states


def wmp_reduction(y: int, pkg: dict) -> float:
    """WMP damage reduction in year y (0, 0.05, 0.10, 0.15) from the engine's wmp_factor."""
    w = pkg.get("wmp")
    return 0.0 if not w else 1.0 - S4.wmp_factor(y, w["start"])


def _q_grid(G: dict, P: dict[str, float]) -> np.ndarray:
    zi = zone_index(G["Q"])
    qv = np.array([P[f"q_{z}"] for z in THREAT_ZONES])
    return np.where(zi >= 0, qv[np.clip(zi, 0, None)], G["Q"])


def _v_mult_grid(V: np.ndarray, P: dict[str, float]) -> np.ndarray:
    ti = tier_index(V)
    vm = np.array([P[f"v_{t}"] for t in VALUE_TIERS])
    return np.where(ti >= 0, vm[np.clip(ti, 0, None)], 1.0) * P["value_scale"]


def _needs_full_loop(P: dict[str, float]) -> bool:
    return any(P[k] != DEFAULTS[k] for k in _LOSS_SHAPE_KEYS)


def evaluate_params(pkg: dict, p: np.ndarray, G: dict, P: dict[str, float] | None = None,
                    force_full: bool = False) -> dict:
    """Engine-compatible evaluation with exposed parameters.

    Returns the keys greedy() relies on: `spend` (nominal annual cash, x cost_scale; used for the
    annual cap) and `total_cost` (present value of spend + expected loss; the objective), plus
    el (undiscounted annual expected loss), exposure, post2031, total_el, total_spend, df.
    """
    P = DEFAULTS if P is None else P
    df = discount_factors(P["discount_rate"])
    pw = np.clip(np.asarray(p, float) * P["war_scale"], 0.0, 1.0)
    if not (force_full or _needs_full_loop(P)):
        # Exact shortcut: losses are linear in p, so scale/discount p and let the engine do the rest.
        eng = ENGINE_EVALUATE(pkg, pw * P["value_scale"], G)
        el, expo = eng["el"], eng["exposure"] * P["value_scale"]
    else:
        eng = ENGINE_EVALUATE(pkg, p, G)            # cash flows only
        el, expo = _loss_loop(pkg, pw, G, P)
    spend = eng["spend"] * P["cost_scale"]
    post = eng["post2031"] * P["cost_scale"]
    total_el = float((el * df[:NY]).sum())
    total_spend = float((spend * df[:NY]).sum() + post * df[NY])
    return dict(el=el, exposure=expo, spend=spend, post2031=post, total_el=total_el,
                total_spend=total_spend, total_cost=total_el + total_spend, df=df[:NY])


def _loss_loop(pkg: dict, pw: np.ndarray, G: dict, P: dict[str, float]) -> tuple[np.ndarray, np.ndarray]:
    """evaluate()'s loss loop with parameters exposed (strongest aerial only; tank sequential;
    hardening, WMP and diplomacy multiply)."""
    Qp = _q_grid(G, P)
    eff = np.array([P["eff_ad"], P["eff_fighter"], P["eff_drone"]])
    dip = pkg.get("diplomacy", set())
    el, expo = np.zeros(NY), np.zeros(NY)
    for i, (y, s) in enumerate(zip(YEARS, year_states(pkg, G))):
        aer = np.zeros((16, 32))
        for k in range(3):
            aer = np.maximum(aer, np.where(s["active"][k], eff[k] + P["radar_bonus"] * s["radar"], 0.0))
        q = (Qp * (1 - aer) * np.where(s["tank"], 1 - P["tank_reduction"], 1.0)
             * (1 - P["wmp_multiplier"] * wmp_reduction(y, pkg)))
        hard = np.where(s["hard"], 1 - P["hardening_reduction"], 1.0)
        expo[i] = float((s["V"] * _v_mult_grid(s["V"], P) * hard * q * G["IN"]).sum())
        el[i] = pw[i] * (1 - P["diplomacy_reduction"] if y in dip else 1.0) * expo[i]
    return el, expo


def saving(pkg: dict, p: np.ndarray, G: dict, P: dict[str, float] | None = None) -> float:
    """Do-nothing expected loss minus portfolio total cost (both as PV under P), in $M."""
    return evaluate_params({}, p, G, P)["total_cost"] - evaluate_params(pkg, p, G, P)["total_cost"]


@contextmanager
def engine_evaluate_patched(P: dict[str, float]) -> Iterator[None]:
    """Temporarily route the engine's module-level `evaluate` (looked up by greedy() and
    add_best_drones()) to `evaluate_params` under P. The engine file is not modified; the
    original function is restored on exit even if an exception is raised."""
    S4.evaluate = lambda pkg, p, G, detail=False: evaluate_params(pkg, p, G, P)
    try:
        yield
    finally:
        S4.evaluate = ENGINE_EVALUATE


def greedy_params(p: np.ndarray, G: dict, P: dict[str, float], cap: float = 2500.0) -> tuple[dict, list]:
    """Re-optimise with the engine's own greedy() under parameters P (objective = PV total cost,
    cap = nominal annual cash). Threat/value parameters also re-rank candidate placements because
    candidates() reads G; we pass a G whose V and Q carry the perturbed values."""
    Gp = perturbed_grid(G, P)
    with engine_evaluate_patched(_residual_params(P)):
        return S4.greedy(p, Gp, cap=cap)


def perturbed_grid(G: dict, P: dict[str, float]) -> dict:
    """Copy of G with threat-zone probabilities and value tiers/scale applied to Q and V."""
    Gp = dict(G)
    Gp["Q"] = _q_grid(G, P)
    Gp["V"] = G["V"] * _v_mult_grid(G["V"], P)
    return Gp


def _residual_params(P: dict[str, float]) -> dict[str, float]:
    """Parameters still to apply after `perturbed_grid` has absorbed q_* and v_*/value_scale."""
    R = dict(P)
    for z in THREAT_ZONES:
        R[f"q_{z}"] = DEFAULTS[f"q_{z}"]
    for t in VALUE_TIERS:
        R[f"v_{t}"] = 1.0
    R["value_scale"] = 1.0
    return R
