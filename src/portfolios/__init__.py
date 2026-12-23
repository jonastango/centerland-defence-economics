"""Canonical portfolio definitions shared by run.py and every analysis module.

- `recommended(G)`: the MILP-proven optimum on the pooled forecast (Workstream A, tier 2, gap 0),
  stored as plain rows in data/portfolios/recommended_milp_optimum.csv.
- `greedy_benchmark(G)`: the earlier greedy portfolio (kept as a benchmark, $54,988.55M).
"""
from __future__ import annotations
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "model"))
from ewc26_stage4 import parse, block, greedy, forecast_paths, fighter_capital_ok  # noqa: E402

RECOMMENDED_CSV = ROOT / "data" / "portfolios" / "recommended_milp_optimum.csv"


def _window(where: str) -> tuple[int, int, int, int]:
    a, b = (where.split(":") + [where])[:2]
    (r0, c0), (r1, c1) = parse(a), parse(b)
    return r0, c0, r1 - r0 + 1, c1 - c0 + 1


def from_rows(rows: pd.DataFrame) -> dict:
    """Build an engine package from rows with columns kind, where, year, financing."""
    pkg: dict = {"financed": False}
    for _, x in rows.iterrows():
        fin, y = x["financing"] == "instalments", int(x["year"])
        k = x["kind"]
        if k == "factory":                      # sited by the case rule (S3:S4 in our plans); no coverage mask
            pkg["factory"] = dict(year=y, fin=fin)
            continue
        r0, c0, h, w = _window(x["where"])
        m = block(r0, c0, h, w)
        if k in ("ad", "fighter"):
            pkg.setdefault("aerial", []).append(dict(kind=k, mask=m, year=y, fin=fin, id=f"{k}:{x['where']}"))
        elif k == "tank":
            pkg.setdefault("tank", []).append(dict(mask=m, year=y, fin=fin, id=f"tank:{x['where']}"))
        elif k == "radar":
            pkg.setdefault("radar", []).append(dict(mask=m, year=y, fin=fin, id=f"radar:{x['where']}"))
        elif k == "hardening":
            pkg.setdefault("hardening", []).append((r0, c0, y, fin))
        elif k == "diplomacy":
            pkg.setdefault("diplomacy", set()).add(y)
        elif k == "drone":
            pkg.setdefault("aerial", []).append(dict(kind="drone", mask=m, year=y, fin=fin, id=f"drone:{x['where']}"))
        elif k == "factory":
            pkg["factory"] = dict(year=y, fin=fin)
        else:
            raise ValueError(f"unsupported kind in portfolio file: {k}")
    return pkg


def recommended_rows() -> pd.DataFrame:
    return pd.read_csv(RECOMMENDED_CSV)


def recommended(G: dict | None = None) -> dict:
    """The recommended portfolio (MILP-proven optimum, pooled forecast)."""
    return from_rows(recommended_rows())


def placement_problems(rows: pd.DataFrame, G: dict) -> list[str]:
    """Case placement rules checked from the atlas (empty list = all satisfied)."""
    out = []
    for _, x in rows.iterrows():
        r0, c0, h, w = _window(x["where"])
        m = block(r0, c0, h, w)
        if x["kind"] == "tank" and (m & (G["MT"] | G["RV"])).any():
            out.append(f"tank {x['where']} covers mountain/river")
        if x["kind"] == "radar" and not G["MT"][r0 + 3, c0 + 3]:
            out.append(f"radar {x['where']} not centred on a mountain")
        if x["kind"] == "ad" and not G["IN"][r0 + 1, c0 + 1]:
            out.append(f"AD {x['where']} centred outside Centerland")
        if x["kind"] == "fighter" and not fighter_capital_ok(r0, c0):
            out.append(f"fighter {x['where']} does not contain the Capital Airport runway")
        if x["kind"] == "hardening" and (not G["IN"][r0, c0] or G["V"][r0, c0] <= 0):
            out.append(f"hardening {x['where']} on a region with no value")
    return out


def greedy_benchmark(G: dict) -> dict:
    """The earlier greedy portfolio (pooled forecast, $2,500M cap)."""
    paths, derived = forecast_paths()
    return greedy(derived["Pooled mean (equal weights)"], G, cap=2500.0)[0]
