"""The recommended portfolio (MILP optimum) is pinned, feasible and cheaper than the greedy benchmark."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "src" / "model")]
import numpy as np
from ewc26_stage4 import load_grid, forecast_paths, evaluate, identical_overlap
from portfolios import recommended, recommended_rows, placement_problems

G = load_grid()
POOLED = forecast_paths()[1]["Pooled mean (equal weights)"]


def test_recommended_total_and_spend_pinned():
    e = evaluate(recommended(G), POOLED, G)
    assert abs(e["total_cost"] - 51207.7075) < 0.001
    assert abs(e["total_spend"] - 12450.0) < 1e-6
    assert np.allclose(e["spend"], [2490.0] * 5)


def test_recommended_is_feasible():
    e = evaluate(recommended(G), POOLED, G)
    assert (e["spend"] <= 2500 + 1e-9).all() and e["post2031"] == 0
    assert not identical_overlap(recommended(G))
    assert placement_problems(recommended_rows(), G) == []


def test_recommended_beats_greedy_benchmark():
    assert evaluate(recommended(G), POOLED, G)["total_cost"] < 54988.55 - 3780
