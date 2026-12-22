"""Shared pytest configuration for the Centerland test suite (Stage 11, Workstream E).

Legacy scripts excluded from collection
---------------------------------------
The three files below are v3-era scripts kept for the audit trail. They are NOT edited, only excluded:

* ``test_engine.py``: imports ``ewc26_stage4`` from the ``tests/`` folder (the old ``stage4/`` layout), so it
  fails to import under the current layout. Its content (``run_tests``) is wrapped, one pytest test per
  built-in check, in ``test_engine_builtin.py``.
* ``validate_stage3.py``: reads Stage 3 v3 files (``EWC26_Stage3_Atlas_512_v3.csv``, ``inputs/...``) relative to
  its own folder; those paths no longer exist. The v5 atlas checks are in ``test_data_integrity.py``.
* ``validate_stage4.py``: reads v3 ``outputs/`` and ``inputs/`` folders that no longer exist and expects the
  superseded v3 exposure ($74,970M). Superseded by ``run.py`` + ``test_reproduce.py`` + ``test_regression.py``.
"""
from __future__ import annotations

import os

import numpy as np
import pytest
from hypothesis import HealthCheck, settings

collect_ignore = ["test_engine.py", "validate_stage3.py", "validate_stage4.py"]

# Hypothesis profiles: modest example counts so CI stays fast; deterministic (derandomised) in CI.
settings.register_profile(
    "ci", max_examples=40, deadline=None, derandomize=True, database=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
settings.register_profile(
    "thorough", max_examples=500, deadline=None, database=None,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large],
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "ci"))


@pytest.fixture(scope="session")
def G() -> dict:
    """The real Atlas v5 grid, loaded once per session through the engine's own loader."""
    from ewc26_stage4 import load_grid
    return load_grid()


@pytest.fixture(scope="session")
def pooled() -> np.ndarray:
    """Pooled (equal-weight mean) war-probability path, as used for the headline figures."""
    from ewc26_stage4 import forecast_paths
    paths, derived = forecast_paths()
    return derived["Pooled mean (equal weights)"]


@pytest.fixture(scope="session")
def greedy_result(G, pooled):
    """The audited greedy run under the $2,500M annual cap (about 10 s, computed once per session)."""
    from ewc26_stage4 import greedy
    return greedy(pooled, G, cap=2500.0)
