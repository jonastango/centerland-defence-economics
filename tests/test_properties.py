"""Property-based tests (hypothesis) on random feasible packages.

Packages are built from the engine's own ``candidates(G)`` via ``apply`` on the real Atlas v5 grid, with random
start years and financing, skipping any addition that would break the identical-protection rule (so every
package is feasible in that sense; the annual cap is deliberately NOT imposed, because the properties below must
hold for any package). Random interceptor drones are added when a factory is present.

Example counts are modest (profile ``ci`` in conftest.py: 40 examples per property, derandomised). Run
``HYPOTHESIS_PROFILE=thorough pytest tests/test_properties.py`` for 500 examples each.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from ewc26_stage4 import WMP_START_YEARS, YEARS, apply, block, candidates, evaluate, identical_overlap, load_grid

REL = 1e-9


@lru_cache(maxsize=1)
def grid_and_candidates():
    G = load_grid()
    return G, candidates(G)


def years_for(cand: dict) -> list[int]:
    """Start years the optimiser itself allows for a candidate (mirrors greedy's choice set)."""
    if cand.get("fixed_year"):
        return [cand["year"]]
    if cand["kind"] == "wmp":
        return WMP_START_YEARS
    if cand["kind"] == "factory":
        return [2027, 2028, 2029]
    return YEARS


def add(pkg: dict, cand: dict, year: int, fin: bool) -> dict | None:
    """apply() a candidate; return None if the result breaks the identical-protection rule."""
    if cand["kind"] == "diplomacy":
        fin = False
    new = apply(pkg, cand, year, fin)
    return None if identical_overlap(new) else new


def add_drone(pkg: dict, r: int, c: int) -> dict | None:
    """Add one interceptor drone on (r, c) at factory year + 2, the same way the engine's add_best_drones does."""
    fac = pkg.get("factory")
    if not fac or fac["year"] + 2 > 2031:
        return None
    new = apply(pkg, dict(kind="ad", mask=block(r, c, 1, 1), id="drone"), fac["year"] + 2)
    new["aerial"][-1]["kind"] = "drone"
    return None if identical_overlap(new) else new


@st.composite
def packages(draw, max_items: int = 12) -> dict:
    G, C = grid_and_candidates()
    pkg: dict = {"financed": False}
    for _ in range(draw(st.integers(0, max_items))):
        cand = C[draw(st.integers(0, len(C) - 1))]
        year = draw(st.sampled_from(years_for(cand)))
        fin = draw(st.booleans())
        pkg = add(pkg, cand, year, fin) or pkg
    # The factory is 1 of ~109 candidates, so give it its own coin flip to exercise drone rules often enough.
    if draw(st.booleans()):
        fac = next(c for c in C if c["kind"] == "factory")
        pkg = add(pkg, fac, draw(st.sampled_from([2027, 2028, 2029])), draw(st.booleans())) or pkg
    if pkg.get("factory"):
        for _ in range(draw(st.integers(0, 5))):
            pkg = add_drone(pkg, draw(st.integers(0, 15)), draw(st.integers(0, 31))) or pkg
    return pkg


probs = st.lists(st.floats(0.0, 1.0, allow_nan=False), min_size=5, max_size=5).map(np.array)


def el(pkg: dict, p: np.ndarray) -> np.ndarray:
    G, _ = grid_and_candidates()
    return evaluate(pkg, p, G)["el"]


# ------------------------------------------------------------------ properties
@given(pkg=packages(), p=probs, data=st.data())
def test_adding_protection_never_increases_expected_loss(pkg, p, data):
    """Monotonicity: adding any feasible candidate never raises expected loss, in any year."""
    G, C = grid_and_candidates()
    cand = C[data.draw(st.integers(0, len(C) - 1))]
    bigger = add(pkg, cand, data.draw(st.sampled_from(years_for(cand))), data.draw(st.booleans()))
    if bigger is None:
        return
    before, after = el(pkg, p), el(bigger, p)
    assert np.all(after <= before + 1e-9 * (1 + before))


@given(pkg=packages(), p1=probs, p2=probs, a=st.floats(0, 3), b=st.floats(0, 3))
def test_expected_loss_is_linear_in_p(pkg, p1, p2, a, b):
    """EL(a p1 + b p2) = a EL(p1) + b EL(p2), year by year (p enters only as a multiplier)."""
    lhs = el(pkg, a * p1 + b * p2)
    rhs = a * el(pkg, p1) + b * el(pkg, p2)
    assert lhs == pytest.approx(rhs, rel=1e-9, abs=1e-6)


@given(pkg=packages(), p=probs, k=st.floats(0, 10))
def test_scaling_p_scales_expected_loss(pkg, p, k):
    """EL(k p) = k EL(p)."""
    assert el(pkg, k * p) == pytest.approx(k * el(pkg, p), rel=1e-9, abs=1e-6)


@given(pkg=packages(), p=probs)
def test_expected_loss_between_zero_and_do_nothing(pkg, p):
    """0 <= EL(package) <= EL(do nothing), in every year (no candidate raises any region's damage)."""
    e, base = el(pkg, p), el({}, p)
    assert np.all(e >= 0)
    assert np.all(e <= base + 1e-9 * (1 + base))


@given(pkg=packages(), p=probs)
def test_spend_equals_sum_of_cash_lines(pkg, p):
    """Annual spend and total spend equal the sums of the itemised cash lines (incl. post-2031 payments)."""
    G, _ = grid_and_candidates()
    e = evaluate(pkg, p, G)
    per_year = {y: 0.0 for y in YEARS}
    post = 0.0
    for _, d in e["cash_lines"]:
        for y, v in d.items():
            if y == "post-2031":
                post += v
            else:
                per_year[y] += v
    assert e["spend"] == pytest.approx([per_year[y] for y in YEARS], abs=1e-9)
    assert e["total_spend"] == pytest.approx(sum(per_year.values()) + post, abs=1e-9)
    assert e["total_cost"] == pytest.approx(e["total_spend"] + e["total_el"], abs=1e-9)


@given(pkg=packages(), p=probs)
def test_spend_does_not_depend_on_p(pkg, p):
    """Cash costs are decided by the package alone, never by the war-probability path."""
    G, _ = grid_and_candidates()
    assert evaluate(pkg, p, G)["spend"].tolist() == evaluate(pkg, np.zeros(5), G)["spend"].tolist()
