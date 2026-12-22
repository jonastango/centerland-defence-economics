"""Shared access to the audited Stage 4 engine (imported, never modified)."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
for _p in (ROOT / "src" / "model", ROOT / "src"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import ewc26_stage4 as S4  # noqa: E402  (audited engine)

#: The engine's own evaluate(), captured at import so it can always be reached even while
#: `wrapper.engine_evaluate_patched` temporarily swaps S4.evaluate for greedy().
ENGINE_EVALUATE = S4.evaluate
YEARS: list[int] = list(S4.YEARS)
NY: int = S4.NY
POOLED = "Pooled mean (equal weights)"
ANNUAL_CAP = 2500.0
OUT_DIR = ROOT / "results" / "sensitivity"

#: Reference figures from docs/STAGE11_PLAN.md (must be reproduced, never changed).
REFERENCE = dict(exposure_given_war=74875.0, baseline_el=79367.5, spend=11000.0,
                 portfolio_el=43988.55, portfolio_total=54988.55,
                 annual_spend=[2486.0, 2478.5, 2478.5, 1778.5, 1778.5])


@dataclass
class Context:
    """Everything the analyses share: grid, pooled path, all forecast paths, recommended portfolio."""
    G: dict
    p: np.ndarray
    paths: dict
    pkg: dict
    steps: list


@lru_cache(maxsize=1)
def context() -> Context:
    """Load the grid and forecasts and rebuild the recommended portfolio with the engine's greedy()
    under the $2,500M annual cap (deterministic, about 7-9 s)."""
    G = S4.load_grid()
    paths, derived = S4.forecast_paths()
    allp = {**paths, **derived}
    p = allp[POOLED]
    pkg, steps = S4.greedy(p, G, cap=ANNUAL_CAP)
    return Context(G=G, p=p, paths=allp, pkg=pkg, steps=steps)
