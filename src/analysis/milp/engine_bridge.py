"""Single place where the audited engine is imported. Nothing in the engine is modified or re-implemented here."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_MODEL = ROOT / "src" / "model"
if str(_MODEL) not in sys.path:
    sys.path.insert(0, str(_MODEL))

import ewc26_stage4 as E  # noqa: E402  (audited engine, unchanged)

YEARS: list[int] = list(E.YEARS)
CAP: float = 2500.0                      # $1,500M defence budget + $1,000M healthcare redirection (run.py ANNUAL_CAP)
POOLED = "Pooled mean (equal weights)"
RESULTS = ROOT / "results" / "milp"

# Reference figures from docs/STAGE11_PLAN.md (reproduced, never changed)
REF_TOTAL = 54988.55
REF_SPEND = 11000.0
REF_EL = 43988.55


def load() -> tuple[dict, dict]:
    """Return (grid G, dict of all forecast paths incl. derived ones)."""
    G = E.load_grid()
    paths, derived = E.forecast_paths()
    return G, {**paths, **derived}


def greedy_portfolio(p, G) -> dict:
    """The recorded portfolio: engine greedy under the $2,500M annual cap (as run.py does)."""
    pkg, _steps = E.greedy(p, G, cap=CAP)
    return pkg
