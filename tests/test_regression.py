"""Regression tests: pin the audited headline figures (Stage 11 plan, reference figures).

A regression test does not say the numbers are *right*; it says they have not *changed*. Any engine or data edit
that moves one of these figures must be deliberate, explained and re-audited.
"""
from __future__ import annotations

import pytest

from ewc26_stage4 import evaluate

EXPOSURE = 74_875.0
BASELINE = 79_367.5
SPEND, EL, TOTAL = 11_000.0, 43_988.55, 54_988.55
ANNUAL_SPEND = [2486.0, 2478.5, 2478.5, 1778.5, 1778.5]

# (candidate id, start year, financing) for each greedy step, as audited (results/stage4_7_v5/optimiser_steps.csv).
GREEDY_SEQUENCE = [
    ("FJQ3:Z12", 2027, "cash"),
    ("FACTORY", 2027, "cash"),
    ("TKF10:G11", 2027, "instalments"),
    ("TKH14:I15", 2028, "cash"),
    ("DIP2028", 2028, "annual"),
    ("RDM2:S8", 2028, "cash"),
    ("TKW6:X7", 2028, "cash"),
    ("DIP2030", 2030, "annual"),
    ("RDE10:K16", 2029, "cash"),
    ("DIP2031", 2031, "annual"),
    ("TKP11:Q12", 2028, "instalments"),
    ("TKQ6:R7", 2029, "cash"),
    ("TKL3:M4", 2029, "instalments"),
]


def test_exposure_given_war(G):
    assert float((G["V"] * G["Q"] * G["IN"]).sum()) == pytest.approx(EXPOSURE, abs=1e-6)


def test_pooled_baseline(G, pooled):
    assert evaluate({}, pooled, G)["total_el"] == pytest.approx(BASELINE, abs=0.01)


def test_portfolio_headline(greedy_result, G, pooled):
    pkg, _ = greedy_result
    e = evaluate(pkg, pooled, G)
    assert e["total_spend"] == pytest.approx(SPEND, abs=0.01)
    assert e["total_el"] == pytest.approx(EL, abs=0.01)
    assert e["total_cost"] == pytest.approx(TOTAL, abs=0.01)
    assert e["post2031"] == 0


def test_annual_spend_vector(greedy_result, G, pooled):
    pkg, _ = greedy_result
    assert evaluate(pkg, pooled, G)["spend"].tolist() == pytest.approx(ANNUAL_SPEND, abs=1e-6)


def test_greedy_sequence(greedy_result):
    _, steps = greedy_result
    assert [(s["cid"], s["start_year"], s["financing"]) for s in steps] == GREEDY_SEQUENCE


def test_drone_count(greedy_result):
    """55 interceptor drones (README) deployed from 2029 (factory 2027 + two-year lead)."""
    pkg, _ = greedy_result
    drones = [a for a in pkg["aerial"] if a["kind"] == "drone"]
    assert len(drones) == 55 and {d["year"] for d in drones} == {2029}


def test_greedy_total_cost_is_monotone(greedy_result):
    """Each greedy step strictly lowers total cost (it only accepts improving moves)."""
    _, steps = greedy_result
    totals = [s["total_cost_after"] for s in steps]
    assert all(b < a for a, b in zip(totals, totals[1:]))
