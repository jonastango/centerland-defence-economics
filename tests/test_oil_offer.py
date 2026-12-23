"""Oil-offer sensitivity (cap $2,850M with Northland revenue): the saved optimum re-evaluates exactly in the engine."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src" / "model")]
import pandas as pd
from ewc26_stage4 import load_grid, forecast_paths, evaluate, identical_overlap
from portfolios import from_rows, placement_problems

G = load_grid()
POOLED = forecast_paths()[1]["Pooled mean (equal weights)"]
ROWS = pd.read_csv(ROOT / "results" / "oil_offer" / "oil_portfolio.csv")


def test_oil_portfolio_engine_total():
    e = evaluate(from_rows(ROWS), POOLED, G)
    assert abs(e["total_cost"] - 50525.5431) < 0.001
    assert abs(e["total_spend"] - 14056.0) < 1e-6


def test_oil_portfolio_feasible_under_2850_cap():
    pkg = from_rows(ROWS)
    e = evaluate(pkg, POOLED, G)
    assert (e["spend"] <= 2850 + 1e-9).all() and e["post2031"] == 0
    assert not identical_overlap(pkg)
    assert placement_problems(ROWS[~ROWS.kind.isin(["factory", "drone"])], G) == []


def test_oil_saving_vs_recommended():
    assert 51207.7075 - evaluate(from_rows(ROWS), POOLED, G)["total_cost"] > 680
