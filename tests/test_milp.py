"""Workstream A (MILP) tests: the formulation agrees with the engine's evaluate(), solutions are feasible under
every engine rule, and the annual cap holds.  Run: python3 -m pytest tests/test_milp.py -q"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from analysis.milp import choice_set as CS            # noqa: E402
from analysis.milp import decode as DC                # noqa: E402
from analysis.milp import model as MD                 # noqa: E402
from analysis.milp import solve as SV                 # noqa: E402
from analysis.milp.engine_bridge import CAP, POOLED, REF_TOTAL, RESULTS, E, YEARS, greedy_portfolio, load  # noqa: E402
from analysis.milp.random_portfolios import random_assignment  # noqa: E402

TOL = 0.01  # $M, required agreement


@pytest.fixture(scope="module")
def setup():
    G, P = load()
    p = P[POOLED]
    return G, p, greedy_portfolio(p, G)


@pytest.fixture(scope="module")
def tier1(setup):
    G, p, _ = setup
    cs = CS.tier1(G)
    return cs, MD.build_model(cs, p, G, cap=CAP)


@pytest.fixture(scope="module")
def tier1_tight(setup):
    G, p, _ = setup
    cs = CS.tier1(G)
    m = MD.build_model(cs, p, G, cap=CAP)
    MD.tighten(m)
    return cs, m


@pytest.fixture(scope="module")
def tier2(setup):
    G, p, _ = setup
    cs = CS.tier2(G)
    return cs, MD.build_model(cs, p, G, cap=CAP)


@pytest.fixture(scope="module")
def tier2_early(setup):
    G, p, _ = setup
    cs = CS.tier2_early_drones(G)
    return cs, MD.build_model(cs, p, G, cap=CAP)


def test_reference_portfolio_reproduced(setup):
    G, p, pkg = setup
    ev = E.evaluate(pkg, p, G)
    assert abs(ev["total_cost"] - REF_TOTAL) < TOL
    assert np.allclose(ev["spend"], [2486, 2478.5, 2478.5, 1778.5, 1778.5])


@pytest.mark.parametrize("tier_name", ["tier1", "tier1_tight", "tier2"])
def test_greedy_is_feasible_and_agrees(setup, tier_name, request):
    G, p, pkg = setup
    cs, m = request.getfixturevalue(tier_name)
    a = DC.assignment_from_pkg(pkg, cs)
    assert DC.in_model(a, m) == []
    fx = SV.evaluate_fixed(m, a)
    assert fx["status"] == "Optimal"
    assert abs(fx["objective"] - REF_TOTAL) < TOL
    assert np.allclose(fx["cash"], E.evaluate(pkg, p, G)["spend"], atol=1e-6)


def test_tightening_is_valid(tier1_tight):
    """The strengthening adds only valid lower bounds: L_Y <= L_E and both below the do-nothing exposure."""
    _, m = tier1_tight
    for t in YEARS:
        assert 0 <= m.stats["L_Y"][t] <= m.stats["L_E"][t] + 1e-6 <= m.stats["big_M"] + 1e-6


def test_decode_roundtrip(setup, tier2):
    G, p, pkg = setup
    cs, _ = tier2
    a = DC.assignment_from_pkg(pkg, cs)
    assert abs(E.evaluate(DC.pkg_from_assignment(a, cs), p, G)["total_cost"] - E.evaluate(pkg, p, G)["total_cost"]) < 1e-6


@pytest.mark.parametrize("tier_name,n,seed", [("tier1", 12, 1), ("tier1_tight", 12, 3), ("tier2", 8, 2), ("tier2_early", 5, 4)])
def test_random_portfolios_agree(setup, tier_name, n, seed, request):
    G, p, _ = setup
    cs, m = request.getfixturevalue(tier_name)
    rng = np.random.default_rng(seed)
    for _ in range(n):
        a = random_assignment(rng, cs, p, G, CAP)
        pkg = DC.pkg_from_assignment(a, cs)
        assert not E.identical_overlap(pkg)
        fx = SV.evaluate_fixed(m, a)
        assert fx["status"] == "Optimal"
        assert abs(fx["objective"] - E.evaluate(pkg, p, G)["total_cost"]) < TOL


def test_diplomacy_mccormick_exact(setup, tier1):
    """Diplomacy in every year and nothing else: loss x0.85 plus $1,000M a year."""
    G, p, _ = setup
    cs, m = tier1
    a = dict(b=set(), fac=None, wmp=None, dip=set(YEARS))
    base = E.evaluate({}, p, G)["total_el"]
    fx = SV.evaluate_fixed(m, a)
    assert abs(fx["objective"] - (0.85 * base + 5000)) < TOL
    assert abs(fx["objective"] - E.evaluate(DC.pkg_from_assignment(a, cs), p, G)["total_cost"]) < TOL


def test_aerial_max_not_product(setup, tier1):
    """Fighter + overlapping AD + radar: only the strongest system counts (the engine's max rule)."""
    G, p, _ = setup
    cs, m = tier1
    j_f = 0
    fmask = cs.items["fighter"][j_f].mask
    j_ad = next(j for j, it in enumerate(cs.items["ad"]) if (it.mask & fmask).any())
    j_rd = next(j for j, it in enumerate(cs.items["radar"]) if (it.mask & fmask).any())
    a = dict(b={("fighter", j_f, 2027, False), ("ad", j_ad, 2028, False), ("radar", j_rd, 2029, False)},
             fac=None, wmp=None, dip=set())
    fx = SV.evaluate_fixed(m, a)
    assert abs(fx["objective"] - E.evaluate(DC.pkg_from_assignment(a, cs), p, G)["total_cost"]) < TOL


def test_cap_enforced(setup, tier1):
    """Greedy portfolio plus the WMP (3 x $1,100M) breaks the cap: the fixed MILP must be infeasible."""
    G, p, pkg = setup
    cs, m = tier1
    a = DC.assignment_from_pkg(pkg, cs)
    a["wmp"] = (2027, True)
    assert (E.evaluate(DC.pkg_from_assignment(a, cs), p, G)["spend"] > CAP).any()
    assert SV.evaluate_fixed(m, a)["status"] != "Optimal"


def test_overlap_rule_enforced(tier1):
    """Two overlapping tank windows can never be chosen together (identical protection does not stack)."""
    cs, m = tier1
    tanks = cs.items["tank"]
    pair = next((i, j) for i in range(len(tanks)) for j in range(i + 1, len(tanks)) if (tanks[i].mask & tanks[j].mask).any())
    a = dict(b={("tank", pair[0], 2027, False), ("tank", pair[1], 2028, False)}, fac=None, wmp=None, dip=set())
    assert SV.evaluate_fixed(m, a)["status"] != "Optimal"


@pytest.mark.parametrize("tier_name", ["tier1", "tier2"])
def test_saved_solution_feasible_and_consistent(setup, tier_name):
    """The solution written to results/milp/ is feasible under every engine rule, keeps the cap, and its engine
    total equals the reported MILP objective."""
    f = RESULTS / f"{tier_name}_solution_assignment.json"
    s = RESULTS / f"{tier_name}_summary.json"
    if not f.exists() or not s.exists():
        pytest.skip(f"{tier_name} has not been run")
    G, p, _ = setup
    d = json.loads(f.read_text())
    a = dict(b={(k, int(j), int(y), bool(fl)) for k, j, y, fl in d["b"]}, fac=tuple(d["fac"]) if d["fac"] else None,
             wmp=tuple(d["wmp"]) if d["wmp"] else None, dip=set(d["dip"]))
    cs = CS.tier1(G) if tier_name == "tier1" else CS.tier2(G)
    assert cs.name == json.loads(s.read_text())["choice_set"]
    pkg = DC.pkg_from_assignment(a, cs)
    rep = DC.feasibility_report(pkg, p, G, CAP)
    assert all(rep.values()), rep
    ev = E.evaluate(pkg, p, G)
    assert (ev["spend"] <= CAP + 1e-6).all()
    summ = json.loads(s.read_text())
    assert abs(summ["milp_objective"] - ev["total_cost"]) < TOL
    assert ev["total_cost"] <= REF_TOTAL + TOL           # never worse than the greedy portfolio (warm start)
    assert summ["solver"]["dual_bound"] <= ev["total_cost"] + TOL
