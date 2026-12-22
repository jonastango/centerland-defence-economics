"""Wraps the engine's built-in ``run_tests`` (case worked examples and gate checks) as individual pytest tests.

This replaces the legacy ``tests/test_engine.py`` script (excluded from collection, see ``conftest.py``) without
editing it: same checks, current import path, one pytest result per check. Also holds the slow full-run test and
known-discrepancy tests (``xfail``) that document engine behaviour which may not match the case.
"""
from __future__ import annotations

import numpy as np
import pytest

from ewc26_stage4 import evaluate, load_grid, parse, run_tests
from synthetic import ONES, ZEROS, cell_mask, grid_with

_RESULTS = run_tests(load_grid())


@pytest.mark.parametrize("check", _RESULTS, ids=[t["test"] for t in _RESULTS])
def test_builtin_case_check(check):
    assert check["passed"], check.get("detail", "")


def test_builtin_suite_size():
    """Guard against checks silently disappearing from run_tests."""
    assert len(_RESULTS) == 24


@pytest.mark.slow
def test_full_run_with_local_search():
    """Full reproduction including local search (a few minutes). Excluded by default; run with `pytest -m slow`."""
    import run
    assert run.main(quick=False)


# ------------------------------------------------------------------ documented discrepancies / validation gaps
@pytest.mark.xfail(strict=True, reason="ENGINE NOTE: a runway's converted region takes airport value $1,200M in "
                   "every year, including years before the runway is built (evaluate() sets V before the year loop). "
                   "Runways are not optimiser candidates, so audited results are unaffected.")
def test_runway_conversion_value_applies_only_from_build_year():
    """p.25 (interpretation): a converted region should take airport value only once the runway exists."""
    g = grid_with({"X7": (200, 0.5)})
    e = evaluate({"runway": [dict(n=1, year=2030, convert=[parse("X7")])]}, ONES, g)
    assert e["exposure"][0] == pytest.approx(100)        # 2027: still Rural ($200M x 0.5)


@pytest.mark.xfail(strict=True, reason="ENGINE NOTE: evaluate() does not reject drones bought before the factory "
                   "can supply them (or with no factory); it charges $20M each and gives no protection until "
                   "factory year + 2. greedy() only adds drones at factory year + 2, so audited results are unaffected.")
def test_drone_purchase_before_factory_is_operational_is_not_charged():
    """p.27 (interpretation): a drone cannot be bought before the factory produces it."""
    pkg = {"factory": dict(year=2027), "aerial": [dict(kind="drone", mask=cell_mask("X7"), year=2027)]}
    assert evaluate(pkg, ZEROS, grid_with({"X7": (1000, 0.8)}))["spend"][0] == pytest.approx(600)
