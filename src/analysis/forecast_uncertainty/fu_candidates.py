"""Candidate portfolio set for the forecast-uncertainty analysis.

Members (before deduplication):
  * do nothing;
  * the recommended portfolio, ``greedy(pooled, G, cap=2500)``;
  * greedy portfolios for each of the five stakeholder paths and for the median / min / max envelopes;
  * greedy portfolios for N_WEIGHT_SAMPLES weight vectors w on the 4-simplex, where the forecast is p = w @ P.

Greedy runs are independent, so they are run in a 2-process pool. Two portfolios with identical (S, L) have
identical cost under every forecast, so they are merged (their "sources" lists are concatenated).
"""
from __future__ import annotations

import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from fu_engine import (CAP, POOLED, STAKEHOLDERS, SHORT, CostFunction, all_paths, cost_function_from_pkg,
                       do_nothing, greedy, load_grid, stakeholder_matrix)

SEED = 20261222
N_WEIGHT_SAMPLES = {1.0: 24, 0.5: 12}        # Dirichlet(alpha) draws used to *generate* candidates
RECOMMENDED = "Recommended (greedy on pooled)"

_G: dict | None = None


def _init_worker() -> None:
    global _G
    _G = load_grid()


def _run_greedy(job: tuple[str, list[float]]) -> tuple[str, dict, float]:
    name, p = job
    t0 = time.time()
    pkg, steps = greedy(np.array(p), _G, cap=CAP)
    cf = cost_function_from_pkg(name, pkg, _G, steps)
    return name, cf.to_dict(), time.time() - t0


def generation_weights(seed: int = SEED) -> list[tuple[str, np.ndarray]]:
    """Deterministic weight vectors used to generate extra candidates."""
    rng = np.random.default_rng(seed)
    out = []
    for alpha, n in N_WEIGHT_SAMPLES.items():
        W = rng.dirichlet(np.full(len(STAKEHOLDERS), alpha), size=n)
        out += [(f"w~Dir({alpha:g}) #{i + 1}", w) for i, w in enumerate(W)]
    return out


def greedy_jobs() -> list[tuple[str, list[float]]]:
    paths = all_paths()
    P = stakeholder_matrix()
    jobs = [(RECOMMENDED, paths[POOLED].tolist())]
    jobs += [(f"Greedy on {SHORT[s]}", paths[s].tolist()) for s in STAKEHOLDERS]
    jobs += [(f"Greedy on {n}", paths[n].tolist()) for n in ("Median of five", "Low envelope (min)",
                                                             "High envelope (max)")]
    jobs += [(f"Greedy on {lab}", (w @ P).tolist()) for lab, w in generation_weights()]
    return jobs


def deduplicate(cfs: list[CostFunction], tol: float = 1e-6) -> list[CostFunction]:
    """Merge portfolios whose spend and L vectors agree to within tol ($M)."""
    out: list[CostFunction] = []
    for cf in cfs:
        for u in out:
            if abs(u.spend_total - cf.spend_total) < tol and np.allclose(u.L, cf.L, atol=tol):
                u.sources += cf.sources
                break
        else:
            out.append(cf)
    return out


def build_candidates(processes: int = 2, log=print) -> tuple[list[CostFunction], list[dict]]:
    """Run every greedy job; return the deduplicated candidate list (do nothing first, recommended second)
    and a per-run log."""
    G = load_grid()
    jobs = greedy_jobs()
    t0 = time.time()
    with Pool(processes, initializer=_init_worker) as pool:
        results = pool.map(_run_greedy, jobs, chunksize=1)
    runs, cfs = [], [do_nothing(G)]
    for name, d, secs in results:
        cf = CostFunction.from_dict(d)
        cf.sources = [name]
        cfs.append(cf)
        runs.append({"run": name, "seconds": round(secs, 2), "spend_total_M": round(cf.spend_total, 2),
                     "n_measures": len(cf.genes), "n_drones": len(cf.drones)})
    log(f"{len(jobs)} greedy runs in {time.time() - t0:.0f}s")
    uniq = deduplicate(cfs)
    for i, cf in enumerate(uniq):          # stable, readable names
        cf.name = "Do nothing" if i == 0 else (RECOMMENDED if RECOMMENDED in cf.sources else f"P{i:02d}")
    return uniq, runs


def save_candidates(cfs: list[CostFunction], path: Path) -> None:
    json.dump([cf.to_dict() for cf in cfs], open(path, "w"), indent=1)


def load_candidates(path: Path) -> list[CostFunction]:
    return [CostFunction.from_dict(d) for d in json.load(open(path))]
