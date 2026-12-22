"""Risk measures on simulated samples: VaR, CVaR (expected shortfall), Monte Carlo errors."""
from __future__ import annotations

import numpy as np

Z99 = 2.5758293035489004   # two-sided 99% normal quantile


def var_cvar(x: np.ndarray, alpha: float) -> tuple[float, float]:
    """Value at Risk and Conditional VaR of a loss sample at level ``alpha`` (e.g. 0.95).

    VaR_alpha = the alpha-quantile (lower quantile, "inverted_cdf") of the empirical distribution.
    CVaR_alpha = VaR + E[(X - VaR)^+] / (1 - alpha)  (Rockafellar-Uryasev).  This equals the mean of
    the worst (1 - alpha) share of outcomes and stays correct when the distribution has atoms
    (e.g. a large probability of exactly zero loss).  CVaR >= VaR always.
    """
    v = float(np.quantile(x, alpha, method="inverted_cdf"))
    c = v + float(np.maximum(x - v, 0.0).mean()) / (1.0 - alpha)
    return v, c


def mean_se(x: np.ndarray) -> tuple[float, float]:
    """Sample mean and its standard error s / sqrt(n)."""
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(x.size))


def batch_se(x: np.ndarray, stat, n_batches: int = 50) -> float:
    """Standard error of a statistic by batch means: compute it on independent batches, SE = sd/sqrt(B)."""
    vals = np.array([stat(b) for b in np.array_split(x, n_batches)])
    return float(vals.std(ddof=1) / np.sqrt(n_batches))


def summarise(cost: np.ndarray, levels=(0.90, 0.95, 0.99)) -> dict[str, float]:
    """Distribution summary of a five-year total-cost sample ($M)."""
    m, se = mean_se(cost)
    out = {"mean": m, "mean_se": se, "sd": float(cost.std(ddof=1)), "min": float(cost.min()),
           "max": float(cost.max())}
    for pct in (1, 5, 10, 25, 50, 75, 90, 95, 99):
        out[f"p{pct}"] = float(np.quantile(cost, pct / 100, method="inverted_cdf"))
    for a in levels:
        v, c = var_cvar(cost, a)
        tag = int(round(a * 100))
        out[f"VaR{tag}"], out[f"CVaR{tag}"] = v, c
        out[f"CVaR{tag}_se"] = batch_se(cost, lambda b, a=a: var_cvar(b, a)[1])
    return out
