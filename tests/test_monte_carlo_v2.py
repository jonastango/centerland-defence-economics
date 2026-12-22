"""Workstream C refresh tests: the Monte Carlo simulator on the MILP-optimal recommended portfolio.

Fast (100,000 paths, recommended portfolio and do nothing only; no greedy runs)."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "model"), str(ROOT / "src"), str(ROOT / "src" / "analysis" / "monte_carlo")]
from ewc26_stage4 import load_grid, forecast_paths  # noqa: E402
from portfolios import recommended  # noqa: E402
from simulator import analytic_moments, policy_arrays, simulate_losses  # noqa: E402
from risk import summarise, var_cvar  # noqa: E402
from run_monte_carlo_v2 import hardening_check  # noqa: E402

N = 100_000
POOLED = "Pooled mean (equal weights)"
FORECASTS = [POOLED, "Defence Industry Executive", "Intelligence Director", "Minister of Finance",
             "The General", "The Public"]


@pytest.fixture(scope="module")
def setup():
    G = load_grid()
    paths, derived = forecast_paths()
    return G, {**paths, **derived}, recommended(G)


def test_recommended_reference_figures(setup):
    G, allp, rec = setup
    pl = policy_arrays("Recommended", rec, allp[POOLED], G)
    assert abs(pl.spend - 12450.0) < 1e-6
    assert abs(pl.analytic_el + pl.spend - 51207.71) < 0.01


def test_hardening_treatment_matches_engine(setup):
    """Hardened regions keep their damage probability and lose half their value, exactly as evaluate()."""
    G, allp, rec = setup
    h = hardening_check(rec, allp[POOLED], G)
    assert h["n_hardened_regions"] == 3
    assert h["q_unchanged_by_hardening"] and h["amount_is_half_value_on_hardened_and_full_value_elsewhere"]
    assert h["matches_engine"]
    assert abs(h["simulator_expected_loss_exact_M"] - h["engine_expected_loss_M"]) < 1e-6


@pytest.mark.parametrize("forecast", FORECASTS)
def test_recommended_mean_within_4_standard_errors(setup, forecast):
    G, allp, rec = setup
    pols = [policy_arrays("Do nothing", {}, allp[forecast], G), policy_arrays("Recommended", rec, allp[forecast], G)]
    L = simulate_losses(pols, N, seed=11)[0.0]
    for j, pl in enumerate(pols):
        se = L[j].std(ddof=1) / np.sqrt(N)
        assert abs(L[j].mean() - pl.analytic_el) < 4 * se, (forecast, pl.name, L[j].mean(), pl.analytic_el, se)
        assert abs(L[j].std(ddof=1) / analytic_moments(pl)["sd"] - 1) < 0.03


def test_var_not_above_cvar_and_ordering(setup):
    G, allp, rec = setup
    pl = policy_arrays("Recommended", rec, allp[POOLED], G)
    L = simulate_losses([pl], N, seed=12, rhos=(0.0, 0.5))
    for r in (0.0, 0.5):
        cost = L[r][0] + pl.spend
        s = summarise(cost)
        for a in (90, 95, 99):
            assert s[f"VaR{a}"] <= s[f"CVaR{a}"] + 1e-9
        assert s["CVaR90"] <= s["CVaR95"] <= s["CVaR99"] <= s["max"] + 1e-9
    # correlated damage keeps the mean but fattens the tail
    se = L[0.5][0].std(ddof=1) / np.sqrt(N)
    assert abs(L[0.5][0].mean() - pl.analytic_el) < 4 * se
    assert var_cvar(L[0.5][0], 0.99)[1] > var_cvar(L[0.0][0], 0.99)[1]


def test_coupling_portfolio_never_loses_more_than_do_nothing(setup):
    """Monotone coupling: on the same draws the protected loss never exceeds the unprotected loss."""
    G, allp, rec = setup
    pols = [policy_arrays("Do nothing", {}, allp[POOLED], G), policy_arrays("Recommended", rec, allp[POOLED], G)]
    L = simulate_losses(pols, 20_000, seed=13)[0.0]
    assert (L[1] <= L[0] + 1e-9).all()
