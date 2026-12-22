"""Tests for Workstream B (forecast uncertainty and decision theory).

Run:  python3 -m pytest tests/test_forecast_uncertainty.py -q
Uses the cached candidate set in results/forecast_uncertainty/candidate_portfolios.json (built by
run_forecast_uncertainty.py --rebuild) and re-scores portfolios with the audited engine's evaluate().
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "analysis" / "forecast_uncertainty"))

from fu_engine import (POOLED, CostFunction, all_paths, cost_function_from_pkg, evaluate, greedy,  # noqa: E402
                       load_grid, rebuild_pkg, stakeholder_matrix)
from fu_candidates import RECOMMENDED, load_candidates  # noqa: E402
import fu_decision as D  # noqa: E402

CACHE = ROOT / "results" / "forecast_uncertainty" / "candidate_portfolios.json"


@pytest.fixture(scope="module")
def G():
    return load_grid()


@pytest.fixture(scope="module")
def P():
    return stakeholder_matrix()


@pytest.fixture(scope="module")
def cfs():
    assert CACHE.exists(), "run run_forecast_uncertainty.py --rebuild first"
    return load_candidates(CACHE)


@pytest.fixture(scope="module")
def V(cfs, P):
    S = np.array([c.spend_total for c in cfs])
    L = np.vstack([c.L for c in cfs])
    return D.stakeholder_cost_matrix(S, L, P)


def test_recommended_pooled_cost_reproduces(G):
    """greedy(pooled, cap=2500) -> spend $11,000M, total $54,988.55M, read through the affine form."""
    pooled = all_paths()[POOLED]
    pkg, steps = greedy(pooled, G, cap=2500.0)
    cf = cost_function_from_pkg("rec", pkg, G, steps)
    assert abs(evaluate(pkg, pooled, G)["total_cost"] - 54988.55) < 0.01
    assert abs(float(cf.cost(pooled)) - 54988.55) < 0.01
    assert abs(cf.spend_total - 11000.0) < 1e-6
    np.testing.assert_allclose(cf.spend_by_year, [2486, 2478.5, 2478.5, 1778.5, 1778.5], atol=1e-6)


def test_cached_recommended_matches(cfs):
    rec = next(c for c in cfs if c.name == RECOMMENDED)
    assert abs(float(rec.cost(all_paths()[POOLED])) - 54988.55) < 0.01


def test_affinity_against_evaluate(cfs, G):
    """total_cost(p) = S + L.p for arbitrary paths, including off-simplex ones, for every candidate."""
    rng = np.random.default_rng(0)
    paths = [rng.uniform(0, 1, 5) for _ in range(3)] + [np.zeros(5), np.ones(5)]
    for cf in cfs:
        pkg = rebuild_pkg(cf, G)
        for p in paths:
            assert abs(evaluate(pkg, p, G)["total_cost"] - float(cf.cost(p))) < 0.01


def test_affinity_two_point(cfs, G):
    """f(a p + (1-a) q) = a f(p) + (1-a) f(q), checked directly on evaluate()."""
    rng = np.random.default_rng(1)
    pkg = rebuild_pkg(next(c for c in cfs if c.name == RECOMMENDED), G)
    f = lambda p: evaluate(pkg, p, G)["total_cost"]
    for _ in range(3):
        p, q, a = rng.uniform(0, .6, 5), rng.uniform(0, .6, 5), rng.uniform()
        assert abs(f(a * p + (1 - a) * q) - (a * f(p) + (1 - a) * f(q))) < 1e-6


def test_weights_affine(V, P, cfs):
    """Cost at weights w equals the w-weighted average of stakeholder costs."""
    W = np.random.default_rng(2).dirichlet(np.ones(5), size=50)
    direct = np.array([[float(cf.cost(w @ P)) for w in W] for cf in cfs])
    np.testing.assert_allclose(D.costs_at_weights(V, W), direct, atol=1e-6)


def test_regret_nonnegative_and_zero_for_best(V):
    W = np.random.default_rng(3).dirichlet(np.ones(5), size=1000)
    R = D.regret(D.costs_at_weights(V, W))
    assert (R >= -1e-9).all()
    np.testing.assert_allclose(R.min(axis=0), 0, atol=1e-9)


def test_max_regret_at_vertices(V):
    """Regret is convex in w, so no sampled interior point beats the vertex maximum."""
    W = np.random.default_rng(4).dirichlet(np.full(5, 0.3), size=20000)
    R = D.regret(D.costs_at_weights(V, W))
    assert (R.max(axis=1) <= D.max_regret_over_simplex(V) + 1e-6).all()


def test_mixed_minimax_not_worse_than_pure(V):
    _, pure, _ = D.minimax_regret_pure(V)
    x, mixed = D.minimax_regret_mixed(V)
    assert mixed <= pure + 1e-6 and abs(x.sum() - 1) < 1e-9 and (x >= -1e-12).all()


def test_evpi_nonnegative_and_signal_bounds(V):
    prior = np.full(5, .2)
    evpi = D.evpi_discrete(V, prior)["evpi"]
    assert evpi >= 0
    vals = [D.evsi_symmetric_signal(V, prior, q) for q in (0.2, 0.4, 0.6, 0.8, 1.0)]
    assert abs(vals[0]) < 1e-6 and abs(vals[-1] - evpi) < 1e-6
    assert all(-1e-9 <= v <= evpi + 1e-9 for v in vals)
    assert all(b >= a - 1e-9 for a, b in zip(vals, vals[1:]))


def test_evpi_equals_expected_regret_of_best_fixed_choice(V):
    prior = np.full(5, .2)
    ev = D.evpi_discrete(V, prior)
    assert abs(ev["evpi"] - D.regret(V)[ev["best_without_info"]] @ prior) < 1e-6


def test_lower_envelope_matches_brute_force():
    rng = np.random.default_rng(5)
    S, a = rng.uniform(0, 100, 12), rng.uniform(0, 300, 12)
    env = D.lower_envelope(S, a, 3.0)
    for lam in np.linspace(0, 3, 301):
        k = next(k for f, t, k in env if f - 1e-9 <= lam <= t + 1e-9)
        assert S[k] + lam * a[k] <= (S + lam * a).min() + 1e-6


def test_breakeven_helpers():
    assert abs(D.two_point_breakeven(-1.0, 3.0) - 0.25) < 1e-12
    assert abs(D.scaling_breakeven(10.0, 1.0, 0.0, 3.0) - 5.0) < 1e-12


def test_costfunction_roundtrip(cfs):
    d = cfs[1].to_dict()
    c2 = CostFunction.from_dict(d)
    assert c2.spend_total == cfs[1].spend_total and np.array_equal(c2.L, cfs[1].L)
