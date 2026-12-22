"""Solver runner (HiGHS through PuLP) and fixed-portfolio evaluation of the MILP objective."""
from __future__ import annotations

import time
from pathlib import Path

import pulp

from .decode import Assignment
from .model import MilpModel


def _set_fixed(m: MilpModel, a: Assignment | None) -> None:
    """Fix every binary to the assignment (a=None restores the free 0/1 bounds)."""
    if a is None:
        for v in m.binaries():
            v.lowBound, v.upBound = 0, 1
        return
    on = set()
    on |= {m.b[k].name for k in a["b"]}
    if a["fac"] is not None:
        on.add(m.fac[a["fac"]].name)
    if a["wmp"] is not None:
        on.add(m.wmp[a["wmp"]].name)
    on |= {m.dip[y].name for y in a["dip"]}
    for v in m.binaries():
        val = 1 if v.name in on else 0
        v.lowBound = v.upBound = val


def evaluate_fixed(m: MilpModel, a: Assignment, keep_values: bool = False) -> dict:
    """MILP objective of a given portfolio: fix all binaries and solve the remaining LP in the continuous
    state/auxiliary variables. Returns status and objective (None if infeasible, e.g. cap broken)."""
    _set_fixed(m, a)
    try:
        stats = m.prob.solve(pulp.HiGHS(msg=False, threads=1))
        st = stats.status.name
        obj = pulp.value(m.prob.objective) if st == "Optimal" else None
        cash = [pulp.value(e) for e in m.cash.values()] if obj is not None else None
        loss = [pulp.value(e) for e in m.loss.values()] if obj is not None else None
    finally:
        if not keep_values:
            _set_fixed(m, None)
    return dict(status=st, objective=obj, cash=cash, loss=loss)


def solve(m: MilpModel, time_limit: float = 900.0, gap_rel: float = 1e-9, gap_abs: float = 0.005,
          warm: Assignment | None = None, log_path: Path | None = None) -> dict:
    """Solve the MILP. If `warm` is given, its full solution (binaries + optimal continuous values from a fixed
    solve) is passed to HiGHS as the initial incumbent. Returns solver statistics."""
    warm_obj = None
    if warm is not None:
        warm_obj = evaluate_fixed(m, warm, keep_values=True)["objective"]
        _set_fixed(m, None)
    solver = pulp.HiGHS(msg=False, threads=1, timeLimit=time_limit, gapRel=gap_rel, gapAbs=gap_abs,
                        warmStart=warm is not None, logPath=str(log_path) if log_path else None,
                        random_seed=0)
    t0 = time.time()
    stats = m.prob.solve(solver)
    wall = time.time() - t0
    info = m.prob.solverModel.getInfo()
    obj = pulp.value(m.prob.objective)
    bound = float(info.mip_dual_bound)
    return dict(status=stats.status.name, pulp_best_bound=stats.best_bound, highs_model_status=str(m.prob.solverModel.getModelStatus()),
                objective=obj, dual_bound=bound, gap_abs=obj - bound, gap_rel=(obj - bound) / abs(obj),
                highs_mip_gap=float(info.mip_gap), nodes=int(info.mip_node_count), wall_seconds=wall,
                time_limit=time_limit, warm_start_objective=warm_obj)
