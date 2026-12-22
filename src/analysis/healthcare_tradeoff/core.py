"""Core of the defence-healthcare trade-off analysis.

Case facts used (encoded in run.py and the engine, restated here only as the two budget numbers):
  * annual defence budget          D = $1,500M
  * redirectable healthcare money  up to $1,000M a year  -> annual cash cap = D + H, H in [0, 1000]

Healthcare money actually redirected in year t is h_t = max(0, cash_t - D); over five years R = sum_t h_t.

Two optimisation problems, both built on the unchanged Workstream A MILP:
  1. Frontier:   min spend + expected loss            s.t. cash_t <= 1500 + H   (for a grid of H)
  2. Valuation:  min spend + expected loss + (v - 1) * sum_t h_t,   h_t >= cash_t - 1500, h_t >= 0,
                 cash_t <= 2500.  (Extension, not a case rule: each $1 of healthcare is worth v dollars of value.)
For v >= 1 the minimiser sets h_t = max(0, cash_t - 1500) exactly, so problem 2 is an exact MILP.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
import numpy as np
import pandas as pd
import pulp

from analysis.milp import choice_set as CS
from analysis.milp import decode as DC
from analysis.milp import model as MD
from analysis.milp import solve as SV
from analysis.milp.engine_bridge import ROOT, E, YEARS

import sys
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
import portfolios  # noqa: E402  (canonical recommended / greedy portfolios, placement rules)

DEFENCE_BUDGET = 1500.0
HEALTH_MAX = 1000.0
RESULTS = ROOT / "results" / "healthcare_tradeoff"
REF_RECOMMENDED_TOTAL = 51207.71   # MILP-proven optimum at H = 1000 (results/milp, run.py check)
TOL = 0.01                         # $M, required MILP-engine agreement

Assignment = dict


# ---------------------------------------------------------------------------------------------------- models
def cap_for(H: float) -> float:
    """Annual cash cap when up to H $M a year may be redirected from healthcare."""
    if not 0 <= H <= HEALTH_MAX:
        raise ValueError(f"H must be in [0, {HEALTH_MAX}]")
    return DEFENCE_BUDGET + float(H)


def build_frontier_model(cs: CS.ChoiceSet, p, G: dict, H: float, tighten: bool = True) -> MD.MilpModel:
    """Workstream A model with annual cap 1500 + H (builder unchanged; `cap` is its existing parameter)."""
    m = MD.build_model(cs, p, G, cap=cap_for(H))
    if tighten:
        MD.tighten(m)   # LP bounds computed under this cap: still valid lower bounds, only cut fractional points
    return m


def add_healthcare_valuation(m: MD.MilpModel, v: float) -> dict:
    """Add h_t >= cash_t - 1500, h_t >= 0 and the term (v - 1) * sum h_t to the objective. Returns {year: h_t}."""
    if v < 1:
        raise ValueError("v < 1 would reward redirecting healthcare money; the linearisation needs v >= 1")
    h = {}
    for t in YEARS:
        h[t] = m.prob.add_variable(f"health_{t}", 0, HEALTH_MAX)
        m.prob += h[t] >= m.cash[t] - DEFENCE_BUDGET, f"health_def_{t}"
    m.prob.setObjective(m.prob.objective + (v - 1.0) * pulp.lpSum(h.values()))
    m.stats["healthcare_value_v"] = v
    return h


# ---------------------------------------------------------------------------------------------------- engine side
def healthcare_redirected(spend) -> np.ndarray:
    """Annual healthcare money redirected: cash above the defence budget."""
    return np.clip(np.asarray(spend, float) - DEFENCE_BUDGET, 0, None)


def engine_numbers(pkg: dict, p, G: dict, v: float = 1.0) -> dict:
    """Engine evaluation of a package plus the healthcare quantities and the valued objective."""
    ev = E.evaluate(pkg, p, G)
    h = healthcare_redirected(ev["spend"])
    return dict(total_cost=float(ev["total_cost"]), total_spend=float(ev["total_spend"]), total_el=float(ev["total_el"]),
                annual_spend=[float(x) for x in ev["spend"]], annual_el=[float(x) for x in ev["el"]],
                annual_healthcare=[float(x) for x in h], healthcare_total=float(h.sum()),
                defence_budget_used=float(np.minimum(ev["spend"], DEFENCE_BUDGET).sum()),
                post2031=float(ev.get("post2031", 0.0)), valued_objective=float(ev["total_cost"] + (v - 1.0) * h.sum()))


def _rows(pkg: dict) -> pd.DataFrame:
    return pd.DataFrame(DC.describe(pkg), columns=["kind", "where", "year", "financing"])


def feasibility(pkg: dict, p, G: dict, cap: float) -> dict:
    """Every check the task asks for, using engine / portfolios functions only."""
    rows = _rows(pkg)
    placed = rows[rows.kind.isin(["ad", "fighter", "tank", "radar", "hardening"])]
    probs = portfolios.placement_problems(placed, G)
    rep = DC.feasibility_report(pkg, p, G, cap)          # identical_overlap, cap, post-2031, siting, drone rules
    rep["placement_problems"] = probs
    rep["placement_ok"] = not probs
    rep["all_ok"] = all(v for k, v in rep.items() if isinstance(v, bool))
    return rep


# ---------------------------------------------------------------------------------------------------- warm starts
def _without(a: Assignment, kind: str, key) -> Assignment:
    b = set(a["b"])
    fac, wmp, dip = a["fac"], a["wmp"], set(a["dip"])
    if kind == "b":
        b.discard(key)
    elif kind == "fac":                         # a factory takes its drones with it
        fac = None
        b = {k for k in b if k[0] != "drone"}
    elif kind == "wmp":
        wmp = None
    elif kind == "dip":
        dip.discard(key)
    return dict(b=b, fac=fac, wmp=wmp, dip=dip)


def _moves(a: Assignment, m: MD.MilpModel):
    """Neighbouring assignments: drop one decision, or switch one item between cash and instalments."""
    for k in a["b"]:
        yield _without(a, "b", k)
        flip = (k[0], k[1], k[2], not k[3])
        if flip in m.b and flip not in a["b"]:
            b = (set(a["b"]) - {k}) | {flip}
            yield dict(a, b=b)
    if a["fac"] is not None:
        yield _without(a, "fac", None)
    if a["wmp"] is not None:
        yield _without(a, "wmp", None)
    for y in a["dip"]:
        yield _without(a, "dip", y)


def repair_to_cap(a: Assignment, m: MD.MilpModel, p, G: dict, cap: float, v: float = 1.0) -> Assignment:
    """Make an assignment feasible for a tighter cap: repeatedly apply the move with the smallest rise in the
    (valued) engine objective per $M of cap overflow removed. A heuristic, used only to give HiGHS a feasible
    starting incumbent; optimality comes from the MILP."""
    cs = m.cs

    def score(x):
        en = engine_numbers(DC.pkg_from_assignment(x, cs), p, G, v)
        return en["valued_objective"], float(np.clip(np.array(en["annual_spend"]) - cap, 0, None).sum())

    obj, over = score(a)
    while over > 1e-9:
        best, best_s = None, None
        for x in _moves(a, m):
            o2, ov2 = score(x)
            if ov2 < over - 1e-9:
                s = (o2 - obj) / (over - ov2)
                if best_s is None or s < best_s:
                    best, best_s, bo, bov = x, s, o2, ov2
        if best is None:
            raise RuntimeError("repair failed: no move reduces the cap overflow")
        a, obj, over = best, bo, bov
    return a


def local_descent(a: Assignment, m: MD.MilpModel, p, G: dict, cap: float, v: float = 1.0) -> Assignment:
    """First-improvement descent over drop / refinance moves on the valued engine objective (cap kept)."""
    cs = m.cs

    def val(x):
        en = engine_numbers(DC.pkg_from_assignment(x, cs), p, G, v)
        return en["valued_objective"] if max(en["annual_spend"]) <= cap + 1e-9 else np.inf

    cur = val(a)
    improved = True
    while improved:
        improved = False
        for x in _moves(a, m):
            vx = val(x)
            if vx < cur - 1e-9:
                a, cur, improved = x, vx, True
                break
    return a


def best_warm(cands: list[tuple[str, Assignment]], m: MD.MilpModel, p, G: dict, cap: float, v: float = 1.0
              ) -> tuple[str, Assignment, float]:
    """Cheapest cap-feasible candidate (valued engine objective)."""
    best = None
    for name, a in cands:
        if DC.in_model(a, m):
            continue
        en = engine_numbers(DC.pkg_from_assignment(a, m.cs), p, G, v)
        if max(en["annual_spend"]) <= cap + 1e-9 and (best is None or en["valued_objective"] < best[2]):
            best = (name, a, en["valued_objective"])
    if best is None:
        raise RuntimeError("no feasible warm start")
    return best


# ---------------------------------------------------------------------------------------------------- solve one point
@dataclass
class PointResult:
    """One solved problem (frontier point or valuation), decoded and checked against the engine."""
    label: str
    H: float | None
    v: float
    cap: float
    tier: str
    assignment: Assignment
    solver: dict
    engine: dict
    feasibility: dict
    milp_minus_engine: float
    warm_start: str
    warm_objective: float
    build_seconds: float

    def to_json(self) -> dict:
        d = self.__dict__.copy()
        a = self.assignment
        d["assignment"] = dict(b=sorted([list(k) for k in a["b"]]), fac=a["fac"], wmp=a["wmp"], dip=sorted(a["dip"]))
        return d


def assignment_from_json(d: dict) -> Assignment:
    return dict(b={(k, int(j), int(y), bool(f)) for k, j, y, f in d["b"]}, fac=tuple(d["fac"]) if d["fac"] else None,
                wmp=tuple(d["wmp"]) if d["wmp"] else None, dip=set(d["dip"]))


def solve_point(label: str, cs: CS.ChoiceSet, p, G: dict, H: float, v: float,
                warm_candidates: list[tuple[str, Assignment]], time_limit: float, tier: str,
                log_path=None) -> PointResult:
    """Build (cap 1500 + H, optional valuation v), pick / repair a warm start, solve, decode, validate."""
    cap = cap_for(H)
    t0 = time.time()
    m = build_frontier_model(cs, p, G, H)
    if v != 1.0:
        add_healthcare_valuation(m, v)
    build_s = time.time() - t0
    # make every candidate feasible for this cap (repair), then improve it locally on the objective being solved
    fixed = []
    for name, a in warm_candidates:
        if a is None or DC.in_model(a, m):
            continue
        a2 = repair_to_cap(a, m, p, G, cap, v)
        a2 = local_descent(a2, m, p, G, cap, v)
        fixed.append((name + (" (repaired)" if a2 != a else ""), a2))
    wname, wa, wobj = best_warm(fixed, m, p, G, cap, v)
    res = SV.solve(m, time_limit=time_limit, warm=wa, log_path=log_path)
    a = DC.assignment_from_solution(m)
    pkg = DC.pkg_from_assignment(a, cs)
    en = engine_numbers(pkg, p, G, v)
    feas = feasibility(pkg, p, G, cap)
    return PointResult(label=label, H=H, v=v, cap=cap, tier=tier, assignment=a, solver=res, engine=en,
                       feasibility=feas, milp_minus_engine=res["objective"] - en["valued_objective"],
                       warm_start=wname, warm_objective=wobj, build_seconds=build_s)


# ---------------------------------------------------------------------------------------------------- composition
def composition_rows(a: Assignment, cs: CS.ChoiceSet) -> pd.DataFrame:
    """Decision rows (kind, where, year, financing) of an assignment."""
    return _rows(DC.pkg_from_assignment(a, cs))


def kind_counts(rows: pd.DataFrame) -> dict[str, int]:
    order = ["fighter", "ad", "tank", "radar", "hardening", "factory", "drone", "wmp", "diplomacy"]
    return {k: int((rows.kind == k).sum()) for k in order}


def _try_assignment(pkg: dict, cs: CS.ChoiceSet) -> Assignment | None:
    try:
        return DC.assignment_from_pkg(pkg, cs)
    except KeyError:                 # uses a placement outside this choice set (e.g. recommended in tier 1)
        return None


def recommended_assignment(cs: CS.ChoiceSet, G: dict) -> Assignment | None:
    """Recommended portfolio as binaries of `cs` (None if not representable)."""
    return _try_assignment(portfolios.recommended(G), cs)


def greedy_assignment(cs: CS.ChoiceSet, G: dict) -> Assignment | None:
    """Greedy benchmark as binaries of `cs` (None if not representable)."""
    return _try_assignment(portfolios.greedy_benchmark(G), cs)

