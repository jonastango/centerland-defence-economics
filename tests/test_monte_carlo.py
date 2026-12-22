"""Workstream C tests: Monte Carlo simulator agrees with the engine and risk measures behave."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "model"))
sys.path.insert(0, str(ROOT / "src" / "analysis" / "monte_carlo"))
from ewc26_stage4 import load_grid, forecast_paths, greedy  # noqa: E402
from simulator import analytic_moments, policy_arrays, simulate_losses  # noqa: E402
from risk import var_cvar, summarise  # noqa: E402

N = 100_000
POOLED = "Pooled mean (equal weights)"


@pytest.fixture(scope="module")
def setup():
    G = load_grid()
    paths, derived = forecast_paths()
    allp = {**paths, **derived}
    rec, _ = greedy(allp[POOLED], G, cap=2500.0)
    return G, allp, rec


def test_engine_reference_figures(setup):
    G, allp, rec = setup
    dn = policy_arrays("Do nothing", {}, allp[POOLED], G)
    pr = policy_arrays("Recommended", rec, allp[POOLED], G)
    assert abs(dn.analytic_el - 79367.5) < 0.01
    assert abs(pr.analytic_el - 43988.55) < 0.01 and abs(pr.spend - 11000) < 1e-6


@pytest.mark.parametrize("forecast", [POOLED, "Defence Industry Executive", "The Public"])
def test_mean_within_4_standard_errors(setup, forecast):
    G, allp, rec = setup
    pols = [policy_arrays("Do nothing", {}, allp[forecast], G), policy_arrays("Recommended", rec, allp[forecast], G)]
    L = simulate_losses(pols, N, seed=1)[0.0]
    for j, pl in enumerate(pols):
        se = L[j].std(ddof=1) / np.sqrt(N)
        assert abs(L[j].mean() - pl.analytic_el) < 4 * se, (pl.name, L[j].mean(), pl.analytic_el, se)
        assert abs(L[j].std(ddof=1) / analytic_moments(pl)["sd"] - 1) < 0.03       # spread matches the exact SD


def test_correlated_variant_keeps_mean_and_widens_tail(setup):
    G, allp, rec = setup
    pl = policy_arrays("Recommended", rec, allp[POOLED], G)
    L = simulate_losses([pl], N, seed=2, rhos=(0.0, 0.5))
    se = L[0.5][0].std(ddof=1) / np.sqrt(N)
    assert abs(L[0.5][0].mean() - pl.analytic_el) < 4 * se
    assert analytic_moments(pl, 0.5)["sd"] > analytic_moments(pl, 0.0)["sd"]
    assert var_cvar(L[0.5][0], 0.99)[1] > var_cvar(L[0.0][0], 0.99)[1]


def test_zero_probability_forecast_gives_zero_loss(setup):
    G, _, rec = setup
    zero = np.zeros(5)
    pols = [policy_arrays("Do nothing", {}, zero, G), policy_arrays("Recommended", rec, zero, G)]
    L = simulate_losses(pols, 20_000, seed=3, rhos=(0.0, 0.5))
    assert all(np.all(v == 0) for v in L.values())


def test_seed_reproducible(setup):
    G, allp, rec = setup
    pols = [policy_arrays("Recommended", rec, allp[POOLED], G)]
    a = simulate_losses(pols, 30_000, seed=7, chunk=10_000)[0.0]
    b = simulate_losses(pols, 30_000, seed=7, chunk=10_000)[0.0]
    c = simulate_losses(pols, 30_000, seed=8, chunk=10_000)[0.0]
    assert np.array_equal(a, b) and not np.array_equal(a, c)


def test_coupling_portfolio_never_damages_more(setup):
    """Common random numbers: protection only lowers probabilities, so loss(portfolio) <= loss(do nothing) path by path."""
    G, allp, rec = setup
    pols = [policy_arrays("Do nothing", {}, allp[POOLED], G), policy_arrays("Recommended", rec, allp[POOLED], G)]
    L = simulate_losses(pols, 20_000, seed=4)[0.0]
    assert np.all(L[1] <= L[0] + 1e-9)


def test_var_le_cvar():
    rng = np.random.default_rng(0)
    for x in (rng.exponential(1.0, 50_000), np.where(rng.random(50_000) < 0.7, 0.0, rng.gamma(2, 3, 50_000)),
              np.full(1000, 5.0)):
        for a in (0.9, 0.95, 0.99):
            v, c = var_cvar(x, a)
            assert v <= c + 1e-12
    s = summarise(rng.exponential(1.0, 20_000))
    assert s["VaR95"] <= s["CVaR95"] and s["VaR99"] <= s["CVaR99"]


def test_cvar_known_distribution():
    """Exponential(1): VaR_a = -ln(1-a), CVaR_a = VaR_a + 1."""
    x = np.random.default_rng(5).exponential(1.0, 2_000_000)
    v, c = var_cvar(x, 0.95)
    assert abs(v - np.log(20)) < 0.02 and abs(c - (np.log(20) + 1)) < 0.03
