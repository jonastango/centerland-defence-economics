"""Vectorised evaluator for a FIXED portfolio, for Monte Carlo / Sobol sampling.

With the portfolio fixed, every in-country cell in every year falls into a small number of
"protection classes": (year, threat zone, value tier, active aerial kinds, radar, tank, hardened).
Expected loss is linear in the summed value of each class, so

    EL = sum_classes  w_year(theta) * Vsum_c * q_zone(theta) * v_tier(theta)
                       * (1 - aer_c(theta)) * tankf_c(theta) * hardf_c(theta)

and N parameter vectors theta are evaluated as one (N x classes) array operation. It is checked
against `wrapper.evaluate_params` at random parameter draws in tests/test_sensitivity.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .model_access import ENGINE_EVALUATE, NY, YEARS
from .wrapper import (DEFAULTS, THREAT_ZONES, VALUE_TIERS, tier_index, wmp_reduction, year_states,
                      zone_index)

ZONE_KEYS = [f"q_{z}" for z in THREAT_ZONES]
TIER_KEYS = [f"v_{t}" for t in VALUE_TIERS]


class FixedPortfolioModel:
    """Pre-computed class table for one portfolio; `evaluate(X)` is vectorised over samples."""

    def __init__(self, pkg: dict, p: np.ndarray, G: dict):
        self.p = np.asarray(p, float)
        eng = ENGINE_EVALUATE(pkg, p, G)
        self.spend, self.post = eng["spend"], eng["post2031"]
        dip = pkg.get("diplomacy", set())
        self.dip = np.array([y in dip for y in YEARS], float)
        self.wred = np.array([wmp_reduction(y, pkg) for y in YEARS])
        zi = zone_index(G["Q"])
        rows = []
        for i, s in enumerate(year_states(pkg, G)):
            ti = tier_index(s["V"])
            cells = G["IN"] & (s["V"] > 0)
            kindmask = (s["active"][0] * 1 + s["active"][1] * 2 + s["active"][2] * 4)
            if (cells & ((zi < 0) | (ti < 0))).any():
                raise ValueError("cell with unmapped zone or value tier")
            rows.append(pd.DataFrame(dict(
                year=i, zone=zi[cells], tier=ti[cells], kinds=kindmask[cells],
                radar=s["radar"][cells], tank=s["tank"][cells], hard=s["hard"][cells],
                V=s["V"][cells])))
        tab = pd.concat(rows).groupby(["year", "zone", "tier", "kinds", "radar", "tank", "hard"],
                                      as_index=False)["V"].sum()
        self.classes = tab
        self.c_year = tab.year.to_numpy()
        self.c_zone = tab.zone.to_numpy()
        self.c_tier = tab.tier.to_numpy()
        self.c_bits = np.stack([(tab.kinds.to_numpy() >> k) & 1 for k in range(3)]).astype(bool)
        self.c_any = tab.kinds.to_numpy() > 0
        self.c_radar = tab.radar.to_numpy().astype(float)
        self.c_tank = tab.tank.to_numpy().astype(bool)
        self.c_hard = tab.hard.to_numpy().astype(bool)
        self.c_V = tab.V.to_numpy()
        # do-nothing exposure by (zone, tier)
        cells = G["IN"] & (G["V"] > 0)
        ti0 = tier_index(G["V"])
        self.base_zt = np.zeros((len(THREAT_ZONES), len(VALUE_TIERS)))
        np.add.at(self.base_zt, (zi[cells], ti0[cells]), G["V"][cells])

    @staticmethod
    def _col(X: dict[str, np.ndarray], key: str, n: int) -> np.ndarray:
        return np.asarray(X[key], float) if key in X else np.full(n, DEFAULTS[key])

    def evaluate(self, X: dict[str, np.ndarray], chunk: int = 4096) -> dict[str, np.ndarray]:
        """X maps parameter names to length-N arrays (missing names take defaults).
        Returns PV do-nothing loss, portfolio loss, portfolio spend, portfolio total and saving."""
        n = len(next(iter(X.values())))
        g = {k: self._col(X, k, n) for k in DEFAULTS}
        df = (1.0 + g["discount_rate"][:, None]) ** -np.arange(NY + 1)[None, :]       # (N, 6)
        pw = np.clip(self.p[None, :] * g["war_scale"][:, None], 0.0, 1.0)              # (N, 5)
        qz = np.stack([g[k] for k in ZONE_KEYS], 1)                                    # (N, 5)
        vm = np.stack([g[k] for k in TIER_KEYS], 1) * g["value_scale"][:, None]        # (N, 8)
        base = (pw * df[:, :NY]).sum(1) * np.einsum("nz,nt,zt->n", qz, vm, self.base_zt)
        w_year = (pw * (1 - g["diplomacy_reduction"][:, None] * self.dip[None, :])
                  * (1 - g["wmp_multiplier"][:, None] * self.wred[None, :]) * df[:, :NY])  # (N, 5)
        eff = np.stack([g["eff_ad"], g["eff_fighter"], g["eff_drone"]], 1)             # (N, 3)
        port = np.empty(n)
        for s in range(0, n, chunk):
            sl = slice(s, s + chunk)
            aer = np.zeros((eff[sl].shape[0], len(self.c_V)))
            for k in range(3):
                aer = np.maximum(aer, np.where(self.c_bits[k][None, :], eff[sl, k:k + 1], 0.0))
            aer = aer + np.where(self.c_any[None, :], g["radar_bonus"][sl, None] * self.c_radar[None, :], 0.0)
            tankf = np.where(self.c_tank[None, :], 1 - g["tank_reduction"][sl, None], 1.0)
            hardf = np.where(self.c_hard[None, :], 1 - g["hardening_reduction"][sl, None], 1.0)
            term = (w_year[sl][:, self.c_year] * self.c_V[None, :] * qz[sl][:, self.c_zone]
                    * vm[sl][:, self.c_tier] * (1 - aer) * tankf * hardf)
            port[sl] = term.sum(1)
        spend = g["cost_scale"] * ((self.spend[None, :] * df[:, :NY]).sum(1) + self.post * df[:, NY])
        total = port + spend
        return dict(baseline=base, portfolio_el=port, portfolio_spend=spend,
                    portfolio_total=total, saving=base - total)
