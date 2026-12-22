"""Defence-healthcare trade-off tests: the H = 1000 point reproduces the recommended optimum, the frontier is monotone,
every saved point is feasible and agrees with the engine, and the valuation term is linearised exactly.
Run: python3 -m pytest tests/test_healthcare_tradeoff.py -q"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analysis.healthcare_tradeoff import core as C           # noqa: E402
from analysis.healthcare_tradeoff import run_tradeoff as RT  # noqa: E402
from analysis.milp import choice_set as CS                   # noqa: E402
from analysis.milp import model as MD                        # noqa: E402
from analysis.milp import solve as SV                        # noqa: E402
from analysis.milp.engine_bridge import POOLED, E, load      # noqa: E402

TOL = C.TOL
POINTS = sorted(RT.POINTS.glob("H*.json"))                    # tier-2 frontier solves
VPOINTS = sorted(RT.POINTS.glob("v*.json"))                   # tier-2 valuation solves
ALL = sorted(f for d in RT.POINTS_BY_TIER.values() for f in d.glob("*.json"))   # + tier 1, polish
FRONTIER = C.RESULTS / "frontier.csv"


@pytest.fixture(scope="module")
def setup():
    G, P = load()
    return G, P[POOLED]


@pytest.fixture(scope="module")
def tier2(setup):
    G, _ = setup
    return CS.tier2(G)


def _pts(paths):
    return [json.loads(f.read_text()) for f in paths]


# ------------------------------------------------------------------------------------------- model reuse
def test_default_cap_is_case_cap():
    assert C.cap_for(1000) == 2500.0 and C.cap_for(0) == 1500.0
    with pytest.raises(ValueError):
        C.cap_for(1001)


def test_recommended_reproduced_at_H1000(setup, tier2):
    """The unchanged builder with cap 1500 + 1000 gives the recommended portfolio $51,207.71M (fixed solve) = engine."""
    G, p = setup
    m = MD.build_model(tier2, p, G, cap=C.cap_for(1000))
    a = C.recommended_assignment(tier2, G)
    fx = SV.evaluate_fixed(m, a)
    assert fx["status"] == "Optimal"
    assert abs(fx["objective"] - C.REF_RECOMMENDED_TOTAL) < TOL
    assert abs(fx["objective"] - E.evaluate(C.portfolios.recommended(G), p, G)["total_cost"]) < TOL
    # it spends 2,490 a year, so a cap of 2,400 (H = 900) excludes it
    m9 = MD.build_model(tier2, p, G, cap=C.cap_for(900))
    assert SV.evaluate_fixed(m9, a)["objective"] is None


@pytest.mark.parametrize("v", [1.25, 2.0])
def test_valuation_term_exact(setup, tier2, v):
    """With binaries fixed, the valued MILP objective = engine total + (v - 1) * healthcare redirected."""
    G, p = setup
    for pkg in (C.portfolios.recommended(G), C.portfolios.greedy_benchmark(G)):
        m = MD.build_model(tier2, p, G, cap=C.cap_for(1000))
        C.add_healthcare_valuation(m, v)
        fx = SV.evaluate_fixed(m, C.DC.assignment_from_pkg(pkg, tier2))
        en = C.engine_numbers(pkg, p, G, v)
        assert abs(fx["objective"] - en["valued_objective"]) < TOL


def test_repair_makes_cap_feasible(setup, tier2):
    G, p = setup
    m = MD.build_model(tier2, p, G, cap=C.cap_for(300))
    a = C.repair_to_cap(C.recommended_assignment(tier2, G), m, p, G, C.cap_for(300))
    en = C.engine_numbers(C.DC.pkg_from_assignment(a, tier2), p, G)
    assert max(en["annual_spend"]) <= C.cap_for(300) + 1e-9


# ------------------------------------------------------------------------------------------- saved frontier
@pytest.mark.skipif(not POINTS, reason="frontier not computed")
def test_frontier_grid_complete_and_H1000_matches():
    pts = {int(d["H"]): d for d in _pts(POINTS)}
    assert sorted(pts) == list(range(0, 1001, 100))
    assert abs(pts[1000]["engine"]["total_cost"] - C.REF_RECOMMENDED_TOTAL) < TOL


@pytest.mark.skipif(not FRONTIER.exists(), reason="summary not written")
def test_frontier_monotone_non_increasing():
    fr = pd.read_csv(FRONTIER).sort_values("H_annual_limit")
    assert list(fr.H_annual_limit) == list(range(0, 1001, 100))
    assert (fr.total_cost.diff().dropna() <= 1e-6).all()
    assert (fr.lower_bound.diff().dropna() <= 1e-6).all()
    assert (fr.healthcare_redirected_5yr <= 5 * fr.H_annual_limit + 1e-6).all()
    assert abs(fr.set_index("H_annual_limit").total_cost[1000] - C.REF_RECOMMENDED_TOTAL) < TOL


@pytest.mark.skipif(not FRONTIER.exists(), reason="summary not written")
def test_frontier_rows_engine_consistent(setup):
    """Each frontier row: the chosen saved solution re-evaluated by the engine gives the row's numbers and fits the cap."""
    G, p = setup
    fr = pd.read_csv(FRONTIER)
    pts = {f"{d['tier']} {d['label']}": d for d in _pts(ALL)}
    for _, r in fr.iterrows():
        d = pts[r.best_source]
        pkg = C.DC.pkg_from_assignment(C.assignment_from_json(d["assignment"]), RT.TIERS[d["tier"]](G))
        en = C.engine_numbers(pkg, p, G)
        assert abs(en["total_cost"] - r.total_cost) < TOL
        assert max(en["annual_spend"]) <= r.annual_cap + 1e-9
        assert r.lower_bound <= r.total_cost + TOL


@pytest.mark.skipif(not ALL, reason="frontier not computed")
@pytest.mark.parametrize("path", ALL, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_point_feasible_and_engine_consistent(setup, path):
    """Re-decode every saved solution, re-evaluate with the engine and re-check every rule."""
    G, p = setup
    d = json.loads(path.read_text())
    cs = RT.TIERS[d["tier"]](G)
    pkg = C.DC.pkg_from_assignment(C.assignment_from_json(d["assignment"]), cs)
    en = C.engine_numbers(pkg, p, G, d["v"])
    assert abs(en["valued_objective"] - d["solver"]["objective"]) < TOL          # MILP = engine
    assert abs(en["total_cost"] - d["engine"]["total_cost"]) < 1e-6              # saved numbers reproducible
    assert not E.identical_overlap(pkg)
    rows = C.composition_rows(C.assignment_from_json(d["assignment"]), cs)
    placed = rows[rows.kind.isin(["ad", "fighter", "tank", "radar", "hardening"])]
    assert C.portfolios.placement_problems(placed, G) == []
    assert max(en["annual_spend"]) <= d["cap"] + 1e-9
    assert en["post2031"] == 0
    assert all(v for k, v in C.feasibility(pkg, p, G, d["cap"]).items() if isinstance(v, bool))
    assert d["solver"]["dual_bound"] <= d["solver"]["objective"] + TOL


@pytest.mark.skipif(not VPOINTS, reason="valuation not computed")
def test_valuation_redirection_falls_with_v():
    pts = sorted(_pts(VPOINTS), key=lambda d: d["v"])
    h1000 = json.loads((RT.POINTS / "H1000.json").read_text())["engine"]["healthcare_total"]
    hc = [h1000] + [d["engine"]["healthcare_total"] for d in pts]
    assert all(b <= a + 1e-6 for a, b in zip(hc, hc[1:]))


@pytest.mark.skipif(not (C.RESULTS / "frontier.csv").exists(), reason="summary not written")
def test_summary_outputs_consistent():
    fr = pd.read_csv(C.RESULTS / "frontier.csv")
    s = json.loads((C.RESULTS / "summary.json").read_text())
    assert s["reproduces_recommended"] and s["frontier_monotone_non_increasing"] and s["all_points_feasible"]
    assert s["max_abs_milp_minus_engine"] < TOL
    assert np.all(fr.lower_bound <= fr.total_cost + TOL)
