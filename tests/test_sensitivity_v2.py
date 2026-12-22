"""Workstream D refresh tests: sensitivity wrapper on the MILP-optimal recommended portfolio.

The parameter-exposed wrapper must equal the engine's evaluate() on the new portfolio (within $0.01M),
the vectorised fast model must equal the wrapper, and the parameters that the new portfolio uses
(AD, hardening) must matter while drones, diplomacy and WMP must not."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src" / "model")]

from analysis.sensitivity import breakeven  # noqa: E402
from analysis.sensitivity.fast import FixedPortfolioModel  # noqa: E402
from analysis.sensitivity.model_access import ENGINE_EVALUATE, POOLED, S4, Context  # noqa: E402
from analysis.sensitivity.wrapper import DEFAULTS, evaluate_params, params, saving  # noqa: E402
from portfolios import recommended  # noqa: E402

TOL = 0.01


@pytest.fixture(scope="module")
def ctx() -> Context:
    G = S4.load_grid()
    paths, derived = S4.forecast_paths()
    allp = {**paths, **derived}
    return Context(G=G, p=allp[POOLED], paths=allp, pkg=recommended(G), steps=[])


@pytest.mark.parametrize("forecast", [POOLED, "Defence Industry Executive", "The Public"])
def test_wrapper_equals_evaluate_on_new_portfolio(ctx, forecast):
    p = ctx.paths[forecast]
    e = ENGINE_EVALUATE(ctx.pkg, p, ctx.G)
    for force in (True, False):
        w = evaluate_params(ctx.pkg, p, ctx.G, force_full=force)
        assert abs(w["total_cost"] - e["total_cost"]) < TOL
        assert np.allclose(w["el"], e["el"], atol=TOL) and np.allclose(w["spend"], e["spend"], atol=TOL)


def test_new_portfolio_reference_figures(ctx):
    w = evaluate_params(ctx.pkg, ctx.p, ctx.G, force_full=True)
    assert abs(w["total_cost"] - 51207.71) < TOL and abs(w["total_spend"] - 12450.0) < 1e-6


def test_fast_model_equals_wrapper_on_new_portfolio(ctx):
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    rng = np.random.default_rng(3)
    keys = ["eff_ad", "eff_fighter", "radar_bonus", "tank_reduction", "hardening_reduction", "q_high",
            "q_very_high", "v_industrial_2300", "v_city_reservoir_1600", "war_scale", "cost_scale", "discount_rate"]
    X = {k: DEFAULTS[k] * rng.uniform(0.7, 1.3, 6) if k != "discount_rate" else rng.uniform(0, 0.1, 6) for k in keys}
    out = F.evaluate(X)
    for i in range(6):
        P = params(**{k: float(X[k][i]) for k in keys})
        assert abs(out["portfolio_total"][i] - evaluate_params(ctx.pkg, ctx.p, ctx.G, P)["total_cost"]) < TOL
        assert abs(out["saving"][i] - saving(ctx.pkg, ctx.p, ctx.G, P)) < TOL


def test_ad_and_hardening_matter_drones_diplomacy_wmp_do_not(ctx):
    base = saving(ctx.pkg, ctx.p, ctx.G)
    for k in ("eff_ad", "hardening_reduction"):
        assert saving(ctx.pkg, ctx.p, ctx.G, params(**{k: DEFAULTS[k] * 1.2})) > base + 100
        assert saving(ctx.pkg, ctx.p, ctx.G, params(**{k: DEFAULTS[k] * 0.8})) < base - 100
    for k in ("eff_drone", "diplomacy_reduction", "wmp_multiplier"):
        assert abs(saving(ctx.pkg, ctx.p, ctx.G, params(**{k: DEFAULTS[k] * 1.2})) - base) < 1e-9


def test_war_breakeven_numeric_equals_analytic_new_portfolio(ctx):
    b = breakeven.war_breakeven(ctx)
    assert abs(b["breakeven_scale_numeric"] - b["breakeven_scale_analytic"]) < 1e-8
    assert 0 < b["breakeven_scale_analytic"] < 1
