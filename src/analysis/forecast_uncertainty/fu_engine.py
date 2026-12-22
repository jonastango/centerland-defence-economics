"""Bridge to the audited Stage 4 engine (Workstream B: forecast uncertainty).

Nothing in this module re-implements a case rule. It imports ``load_grid``, ``forecast_paths``, ``evaluate``,
``candidates``, ``apply``, ``block`` and ``greedy`` from ``src/model/ewc26_stage4.py`` and turns the output of
``evaluate()`` into an *affine cost function* of the war-probability path:

    total_cost(p) = S + sum_t p_t * L_t,      L_t = d_t * exposure_t

where S is total cash spend (including any instalment interest and post-2031 payments) and d_t = 0.85 in years
with diplomacy, else 1. S and L do not depend on p, so a portfolio is fully described (for this analysis) by the
pair (S, L).
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
MODEL_DIR = ROOT / "src" / "model"
if str(MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(MODEL_DIR))

from ewc26_stage4 import (  # noqa: E402  (path set above)
    YEARS, apply, block, candidates, evaluate, forecast_paths, greedy, load_grid,
)

CAP = 2500.0                      # annual cash cap ($M), case p.34
DIPLOMACY_FACTOR = 0.85           # case p.13 (used only to *describe* L; the engine applies it)
POOLED = "Pooled mean (equal weights)"
STAKEHOLDERS = ["Defence Industry Executive", "Intelligence Director", "Minister of Finance",
                "The General", "The Public"]
SHORT = {"Defence Industry Executive": "Executive", "Intelligence Director": "Intelligence",
         "Minister of Finance": "Finance", "The General": "General", "The Public": "Public"}


@dataclass
class CostFunction:
    """Affine cost function of one portfolio: total_cost(p) = spend_total + L @ p."""
    name: str
    spend_total: float
    L: np.ndarray                         # shape (5,): d_t * exposure_t, $M per unit probability
    spend_by_year: np.ndarray
    diplomacy_years: list[int]
    genes: list[tuple[str, int, bool]] = field(default_factory=list)   # (candidate id, start year, instalments)
    drones: list[tuple[int, int]] = field(default_factory=list)        # drone cells (row, col)
    drone_year: int | None = None
    sources: list[str] = field(default_factory=list)                   # forecasts/weights that produced it

    def cost(self, p: np.ndarray) -> np.ndarray:
        """Total cost for one path (shape (5,)) or many paths (shape (n, 5))."""
        return self.spend_total + np.asarray(p) @ self.L

    def to_dict(self) -> dict:
        return {"name": self.name, "spend_total": self.spend_total, "L": self.L.tolist(),
                "spend_by_year": self.spend_by_year.tolist(), "diplomacy_years": self.diplomacy_years,
                "genes": [list(g) for g in self.genes], "drones": [list(c) for c in self.drones],
                "drone_year": self.drone_year, "sources": self.sources}

    @staticmethod
    def from_dict(d: dict) -> "CostFunction":
        return CostFunction(d["name"], float(d["spend_total"]), np.array(d["L"], float),
                            np.array(d["spend_by_year"], float), list(d["diplomacy_years"]),
                            [tuple(g) for g in d["genes"]], [tuple(c) for c in d["drones"]],
                            d["drone_year"], list(d["sources"]))


def stakeholder_matrix() -> np.ndarray:
    """5 x 5 matrix P: row s = stakeholder s's annual war probabilities 2027-2031 (decimals)."""
    paths, _ = forecast_paths()
    assert list(paths) == STAKEHOLDERS, list(paths)
    return np.vstack([paths[s] for s in STAKEHOLDERS])


def all_paths() -> dict[str, np.ndarray]:
    """The five case paths plus the engine's four derived paths (pooled, median, min, max)."""
    paths, derived = forecast_paths()
    return {**paths, **derived}


def cost_function_from_pkg(name: str, pkg: dict, G: dict, steps: list[dict] | None = None) -> CostFunction:
    """Read (S, L) off ``evaluate()``. A probability path of ones gives el_t = d_t * exposure_t = L_t."""
    ev = evaluate(pkg, np.ones(len(YEARS)), G)
    dip = sorted(int(y) for y in pkg.get("diplomacy", set()))
    d = np.array([DIPLOMACY_FACTOR if y in dip else 1.0 for y in YEARS])
    L = np.asarray(ev["el"], float)
    assert np.allclose(L, d * ev["exposure"], atol=1e-9)
    drones = [a for a in pkg.get("aerial", []) if a["kind"] == "drone"]
    cells = sorted({(int(r), int(c)) for a in drones for r, c in zip(*np.nonzero(a["mask"]))})
    genes = [(s["cid"], int(s["start_year"]), bool(s["fin"])) for s in (steps or [])]
    return CostFunction(name, float(ev["total_spend"]), L, np.asarray(ev["spend"], float), dip, genes, cells,
                        int(drones[0]["year"]) if drones else None)


def rebuild_pkg(cf: CostFunction, G: dict) -> dict:
    """Rebuild an engine package from stored genes and drone cells (as ``greedy`` builds it), so that any
    cached portfolio can be re-scored with ``evaluate()``."""
    C = {c["id"]: c for c in candidates(G)}
    pkg: dict = {"financed": False}
    for cid, y, fin in cf.genes:
        pkg = apply(pkg, C[cid], int(y), bool(fin))
    for r, c in cf.drones:
        pkg = apply(pkg, dict(kind="ad", mask=block(r, c, 1, 1), id="x"), cf.drone_year)
        pkg["aerial"][-1]["kind"] = "drone"
    return pkg


def do_nothing(G: dict) -> CostFunction:
    cf = cost_function_from_pkg("Do nothing", {}, G)
    cf.sources = ["do nothing"]
    return cf
