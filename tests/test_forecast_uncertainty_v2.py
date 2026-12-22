"""Tests for the forecast-uncertainty refresh after the MILP optimum (results/forecast_uncertainty_v2/).

Run:  python3 -m pytest tests/test_forecast_uncertainty_v2.py -q
Uses the saved per-forecast MILP solutions and candidate set (built by milp_candidates.py and
run_forecast_uncertainty_v2.py) and re-scores them with the audited engine's evaluate().
"""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "analysis" / "forecast_uncertainty"))

import milp_candidates as MC  # noqa: E402  (also puts src/ on sys.path)
import run_forecast_uncertainty_v2 as R2  # noqa: E402
import fu_decision as D  # noqa: E402
from fu_engine import POOLED, STAKEHOLDERS, CostFunction, all_paths, evaluate, stakeholder_matrix  # noqa: E402
import portfolios as PF  # noqa: E402
from ewc26_stage4 import identical_overlap  # noqa: E402

OUT = ROOT / "results" / "forecast_uncertainty_v2"
TOL = 0.01


@pytest.fixture(scope="module")
def sols(G):
    s = MC.load_solutions(G)
    assert set(STAKEHOLDERS) <= set(s), "run milp_candidates.py first"
    return s


@pytest.fixture(scope="module")
def cand():
    f = OUT / "candidate_portfolios.json"
    assert f.exists(), "run run_forecast_uncertainty_v2.py first"
    return json.load(open(f))


@pytest.fixture(scope="module")
def V(cand):
    P = stakeholder_matrix()
    S = np.array([c["spend_total"] for c in cand])
    L = np.array([c["L"] for c in cand])
    return D.stakeholder_cost_matrix(S, L, P)


def test_recommended_pooled_cost(G, cand):
    pooled = all_paths()[POOLED]
    ev = evaluate(PF.recommended(G), pooled, G)
    assert abs(ev["total_cost"] - 51207.71) < TOL
    assert abs(ev["total_spend"] - 12450.0) < 1e-6
    rec = CostFunction.from_dict(next(c for c in cand if c["name"] == R2.RECOMMENDED))
    assert abs(float(rec.cost(pooled)) - 51207.71) < TOL


def test_greedy_benchmark_still_reproduces(G):
    assert abs(evaluate(PF.greedy_benchmark(G), all_paths()[POOLED], G)["total_cost"] - 54988.55) < TOL


@pytest.mark.parametrize("forecast", STAKEHOLDERS + ["Median of five"])
def test_milp_solution_agrees_with_engine_and_is_feasible(G, sols, forecast):
    if forecast not in sols:
        pytest.skip(f"{forecast} not solved")
    sm, pkg = sols[forecast]
    p = all_paths()[forecast]
    ev = evaluate(pkg, p, G)
    assert abs(ev["total_cost"] - sm["objective_M"]) < TOL
    assert abs(ev["total_cost"] - sm["engine_total_M"]) < 1e-6
    assert sm["dual_bound_M"] <= sm["objective_M"] + TOL
    assert not identical_overlap(pkg)
    assert (ev["spend"] <= 2500 + 1e-9).all()
    assert ev.get("post2031", 0) == 0
    assert MC.feasibility(pkg, p, G)["all_ok"]


@pytest.mark.parametrize("forecast", STAKEHOLDERS)
def test_milp_optimum_not_worse_than_recommended(G, sols, forecast):
    """Warm-started from the best known portfolio, so the per-forecast optimum beats the recommended one there."""
    sm, pkg = sols[forecast]
    p = all_paths()[forecast]
    assert evaluate(pkg, p, G)["total_cost"] <= evaluate(PF.recommended(G), p, G)["total_cost"] + TOL


def test_regret_nonnegative(V):
    R = D.regret(V)
    assert (R >= -1e-9).all()
    rng = np.random.default_rng(0)
    W = rng.dirichlet(np.ones(5), size=2000)
    assert (D.regret(D.costs_at_weights(V, W)) >= -1e-9).all()


def test_each_vertex_best_has_zero_regret_and_is_milp_optimum(V, sols):
    R = D.regret(V)
    for i, s in enumerate(STAKEHOLDERS):
        k = int(V[:, i].argmin())
        assert R[k, i] == 0.0
        # the benchmark at each stakeholder vertex is the MILP incumbent, and is never below the dual bound
        assert abs(V[k, i] - sols[s][0]["objective_M"]) < TOL
        assert V[k, i] >= sols[s][0]["dual_bound_M"] - TOL


def test_max_regret_attained_at_vertices(V):
    mr = D.max_regret_over_simplex(V)
    rng = np.random.default_rng(1)
    W = rng.dirichlet(np.full(5, 0.5), size=5000)
    assert (D.regret(D.costs_at_weights(V, W)).max(axis=1) <= mr + 1e-6).all()


def test_candidates_affine_form_matches_engine(G, cand):
    """Each stored (S, L) reproduces evaluate() on an off-simplex random path."""
    p = np.random.default_rng(2).uniform(0, 0.7, size=5)
    for c in cand:
        pkg = R2.rebuild(c["rebuild"][0], G)
        assert abs(evaluate(pkg, p, G)["total_cost"] - float(CostFunction.from_dict(c).cost(p))) < TOL, c["name"]


def test_summary_checks_pass():
    s = json.load(open(OUT / "summary.json"))
    assert s["all_checks_pass"], s["checks"]
    assert s["checks"]["recommended_best_in_set_at_pooled"]
