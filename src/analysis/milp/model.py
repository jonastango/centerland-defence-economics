"""MILP formulation of the engine's `evaluate()` objective (five-year spend + expected loss) under the annual cap.

Linearisation (see docs/maths/milp.md for the full derivation):

1. Placement binaries b[k, j, y, f] = 1 if item j of kind k is bought in year y with financing f.
   Identical protection may not overlap (engine `identical_overlap`): for every grid cell and every kind,
   sum of b over all windows covering that cell, all years and financings <= 1.
2. For every in-country cell i with V*q > 0 and every year t, a set of protection states
   sigma = (aerial level e in {0, .3, .4, .5, .6}) x (tank yes/no) x (hardened yes/no), with continuous weights
   x[i,t,sigma] >= 0, sum_sigma x = 1. The residual damage of a state is the constant
   c = V_i q_i (1 - e) (0.65 if tank) (0.5 if hardened), so the cell-year exposure sum_sigma c x is linear.
   States are only allowed if the placements provide them:
       sum_{sigma: e >= .3} x <= D + AD + F
       sum_{sigma: e >= .4} x <= AD + F + DR
       sum_{sigma: e >= .5} x <= F + ADR
       sum_{sigma: e >= .6} x <= FR
       sum_{sigma: tank} x <= TANK,  sum_{sigma: hard} x <= HARD
   where AD, F, TANK, HARD, R (radar) are sums of active placement binaries covering the cell and
   DR <= D, DR <= R (etc.) are products with radar. Because the objective is minimised and the residual factor is
   monotone in each protection, the optimum puts all weight on the best state the placements allow, which is
   exactly the engine's max() over aerial systems followed by the tank and hardening multipliers.
3. The WMP factor (one of four start options) multiplies a year's exposure: disaggregated exposure
   E_t = sum_s E_ts, E_ts <= U u_s, Y_t = sum_s w(t, s) E_ts.
4. Diplomacy: loss_t = p_t (Y_t - 0.15 Z_t) with Z_t = dip_t * Y_t, linearised exactly by McCormick
   (Z <= Y, Z <= U dip, Z >= Y - U (1 - dip), Z >= 0).
5. Cash per year from the engine's `catalogue_cash` / `wmp_payments`; cash_t <= cap.

Constants restated from `evaluate()` (the agreement tests prove they match): effectiveness AD .40, fighter .50,
drone .30, radar +.10, tank x0.65, hardening x0.5, diplomacy x0.85, item purchase/operating costs.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

import numpy as np
import pulp

from .choice_set import KINDS_WINDOWED, ChoiceSet
from .engine_bridge import E, YEARS

COST = {"ad": (400.0, 50.0), "fighter": (1500.0, 300.0), "tank": (300.0, 20.0), "radar": (300.0, 50.0),
        "hardening": (300.0, 0.0), "drone": (20.0, 0.0), "factory": (600.0, 0.0)}
AER_EFF = {"drone": 0.30, "ad": 0.40, "fighter": 0.50}
RADAR_BOOST, TANK_FACTOR, HARD_FACTOR, DIP_FACTOR, DIP_COST = 0.10, 0.65, 0.5, 0.85, 1000.0
LEVELS = (0.0, 0.3, 0.4, 0.5, 0.6)
WMP_OPTIONS = (None, *E.WMP_START_YEARS)


def wmp_factor(t: int, s: int | None) -> float:
    """Engine `wmp_factor`, with the no-WMP case handled here (the engine function needs a start year)."""
    return 1.0 if s is None else E.wmp_factor(t, s)


def cash_vector(kind: str, year: int, fin: bool) -> list[float]:
    """Per-year cash of one purchase, from the engine's validated schedule functions."""
    if kind == "wmp":
        d = E.wmp_payments(year, fin)
        if d.get("post-2031", 0):
            raise ValueError("WMP payments after 2031 are outside the model horizon")
    else:
        d = E.catalogue_cash(*COST[kind], year, fin)
    return [float(d.get(y, 0.0)) for y in YEARS]


@dataclass
class MilpModel:
    """Container for the PuLP problem and its variable dictionaries."""
    cs: ChoiceSet
    p: np.ndarray
    cap: float | None
    prob: pulp.LpProblem
    b: dict = field(default_factory=dict)       # (kind, j, y, f) -> binary   (windowed items, hardening, drones)
    fac: dict = field(default_factory=dict)     # (y, f) -> binary
    wmp: dict = field(default_factory=dict)     # (s, f) -> binary
    dip: dict = field(default_factory=dict)     # y -> binary
    cash: dict = field(default_factory=dict)    # y -> LpAffineExpression
    loss: dict = field(default_factory=dict)    # y -> LpAffineExpression
    x: dict = field(default_factory=dict)       # (i, t, sigma) -> continuous
    E: dict = field(default_factory=dict)       # t -> exposure before WMP/diplomacy (expression)
    Es: dict = field(default_factory=dict)      # t -> {wmp option: continuous}
    u: dict = field(default_factory=dict)       # wmp option -> expression (1 if that option chosen)
    Y: dict = field(default_factory=dict)       # t -> exposure after WMP (expression)
    Z: dict = field(default_factory=dict)       # t -> continuous, = dip_t * Y_t
    stats: dict = field(default_factory=dict)

    def binaries(self) -> list[pulp.LpVariable]:
        return [*self.b.values(), *self.fac.values(), *self.wmp.values(), *self.dip.values()]


def _cover_index(items) -> dict[tuple[int, int], list[int]]:
    cov: dict[tuple[int, int], list[int]] = {}
    for j, it in enumerate(items):
        for cell in it.cells:
            cov.setdefault(cell, []).append(j)
    return cov


def build_model(cs: ChoiceSet, p: np.ndarray, G: dict, cap: float | None = 2500.0) -> MilpModel:
    """Build the MILP for choice set `cs`, war-probability path `p` (decimals per year) and grid `G`."""
    prob = pulp.LpProblem(f"centerland_{cs.name}", pulp.LpMinimize)
    m = MilpModel(cs=cs, p=np.asarray(p, float), cap=cap, prob=prob)
    cash_terms: dict[int, list] = {y: [] for y in YEARS}

    def add_cash(var, kind, y, f):
        for t, v in zip(YEARS, cash_vector(kind, y, f)):
            if v:
                cash_terms[t].append((var, v))

    # 1. decision binaries ------------------------------------------------------------------------------
    kinds = (*KINDS_WINDOWED, "hardening", "drone")
    for k in kinds:
        variants = cs.drone_variants() if k == "drone" else cs.item_variants
        for j, _it in enumerate(cs.items[k]):
            for y, f in variants:
                v = prob.add_variable(f"b_{k}_{j}_{y}_{int(f)}", cat="Binary")
                m.b[(k, j, y, f)] = v
                add_cash(v, k, y, f)
    for y, f in cs.factory_variants:
        m.fac[(y, f)] = v = prob.add_variable(f"fac_{y}_{int(f)}", cat="Binary")
        add_cash(v, "factory", y, f)
    for s, f in cs.wmp_variants:
        m.wmp[(s, f)] = v = prob.add_variable(f"wmp_{s}_{int(f)}", cat="Binary")
        add_cash(v, "wmp", s, f)
    for y in cs.diplomacy_years:
        m.dip[y] = v = prob.add_variable(f"dip_{y}", cat="Binary")
        cash_terms[y].append((v, DIP_COST))
    prob += pulp.lpSum(m.fac.values()) <= 1, "one_factory"
    prob += pulp.lpSum(m.wmp.values()) <= 1, "one_wmp"

    # 2. identical protection may not overlap (engine identical_overlap; any year, whole grid) -------------
    by_item: dict[tuple[str, int], list] = {}
    for (k, j, y, f), v in m.b.items():
        by_item.setdefault((k, j), []).append(v)
    cover = {k: _cover_index(cs.items[k]) for k in kinds}
    n_overlap = 0
    for k in kinds:
        for cell, js in cover[k].items():
            vs = [v for j in js for v in by_item.get((k, j), [])]
            if len(vs) >= 2:
                prob += pulp.lpSum(vs) <= 1, f"nooverlap_{k}_{cell[0]}_{cell[1]}"
                n_overlap += 1

    # drones need a factory. "greedy": bought exactly in factory year + 2; "after_factory": bought in a year
    # >= factory year + 2; "engine_any": any year once a factory exists (activity still needs factory + 2).
    for (k, j, y, f), v in m.b.items():
        if k != "drone" or cs.drone_mode == "engine_any":
            continue
        ok = (lambda fy: fy + 2 == y) if cs.drone_mode == "greedy" else (lambda fy: fy + 2 <= y)
        prob += v <= pulp.lpSum(fv for (fy, _ff), fv in m.fac.items() if ok(fy)), f"drone_fac_{j}_{y}_{int(f)}"
    if cs.drone_mode == "engine_any":
        any_fac = pulp.lpSum(m.fac.values())
        for j in range(len(cs.items["drone"])):
            prob += pulp.lpSum(by_item.get(("drone", j), [])) <= any_fac, f"drone_needs_factory_{j}"

    item_vars: dict[tuple[str, int], list] = {}
    for (k, j, y, f), v in m.b.items():
        item_vars.setdefault((k, j), []).append((y, v))

    def active(k: str, cell: tuple[int, int], t: int) -> list:
        """Binaries of kind k covering `cell` that are already bought (hence delivered) by year t."""
        return [v for j in cover[k].get(cell, []) for y, v in item_vars.get((k, j), []) if y <= t]

    fac_op = {t: pulp.lpSum(v for (y, f), v in m.fac.items() if y + 2 <= t) for t in YEARS}

    # 3. protection states per in-country cell and year ---------------------------------------------------
    V, Q, IN, MT, RV = G["V"], G["Q"], G["IN"], G["MT"], G["RV"]
    vq = V * Q * IN
    U = float(vq.sum())
    exposure = {t: [] for t in YEARS}
    n_states = n_aux = 0
    for r, c in zip(*np.nonzero(vq > 0)):
        cell = (int(r), int(c))
        can = {k: bool(cover[k].get(cell)) for k in kinds}
        can_tank = can["tank"] and not (MT[cell] or RV[cell])
        lv_ok = {0.0: True,
                 0.3: can["drone"] or can["ad"] or can["fighter"],
                 0.4: can["ad"] or can["fighter"] or (can["drone"] and can["radar"]),
                 0.5: can["fighter"] or (can["ad"] and can["radar"]),
                 0.6: can["fighter"] and can["radar"]}
        levels = [e for e in LEVELS if lv_ok[e]]
        states = list(itertools.product(levels, (False, True) if can_tank else (False,),
                                        (False, True) if can["hardening"] else (False,)))
        for t in YEARS:
            act = {k: active(k, cell, t) for k in kinds if can[k]}
            if can["drone"]:
                D = prob.add_variable(f"D_{r}_{c}_{t}", 0, 1)
                prob += D <= pulp.lpSum(act["drone"]), f"Dbuy_{r}_{c}_{t}"
                prob += D <= fac_op[t], f"Dfac_{r}_{c}_{t}"
                n_aux += 1
            R = pulp.lpSum(act["radar"]) if can["radar"] else None

            def prod_with_radar(name, expr):
                nonlocal n_aux, prob
                z = prob.add_variable(f"{name}_{r}_{c}_{t}", 0, 1)
                prob += z <= expr, f"{name}a_{r}_{c}_{t}"
                prob += z <= R, f"{name}b_{r}_{c}_{t}"
                n_aux += 1
                return z

            ADs = pulp.lpSum(act["ad"]) if can["ad"] else 0
            Fs = pulp.lpSum(act["fighter"]) if can["fighter"] else 0
            Ds = D if can["drone"] else 0
            avail = {0.3: Ds + ADs + Fs,
                     0.4: ADs + Fs + (prod_with_radar("DR", D) if can["drone"] and can["radar"] else 0),
                     0.5: Fs + (prod_with_radar("ADR", ADs) if can["ad"] and can["radar"] else 0),
                     0.6: prod_with_radar("FR", Fs) if can["fighter"] and can["radar"] else 0}
            xs = {}
            for sg in states:
                e, tk, hd = sg
                xs[sg] = v = prob.add_variable(f"x_{r}_{c}_{t}_{int(e*10)}{int(tk)}{int(hd)}", 0)
                m.x[(cell, t, sg)] = v
                coef = float(vq[cell]) * (1 - e) * (TANK_FACTOR if tk else 1.0) * (HARD_FACTOR if hd else 1.0)
                exposure[t].append((v, coef))
            n_states += len(xs)
            prob += pulp.lpSum(xs.values()) == 1, f"onestate_{r}_{c}_{t}"
            for e in levels[1:]:
                prob += pulp.lpSum(v for sg, v in xs.items() if sg[0] >= e - 1e-9) <= avail[e], f"lvl{int(e*10)}_{r}_{c}_{t}"
            if can_tank:
                prob += pulp.lpSum(v for sg, v in xs.items() if sg[1]) <= pulp.lpSum(act["tank"]), f"tank_{r}_{c}_{t}"
            if can["hardening"]:
                prob += pulp.lpSum(v for sg, v in xs.items() if sg[2]) <= pulp.lpSum(act["hardening"]), f"hard_{r}_{c}_{t}"

    # 4. WMP factor (disaggregated) and 5. diplomacy (McCormick) -----------------------------------------
    u = {s: pulp.lpSum(v for (ss, f), v in m.wmp.items() if ss == s) for s in WMP_OPTIONS if s is not None}
    u[None] = 1 - pulp.lpSum(m.wmp.values())
    for i, t in enumerate(YEARS):
        Et = pulp.lpSum(coef * v for v, coef in exposure[t])
        Es = {s: prob.add_variable(f"E_{t}_{s}", 0) for s in WMP_OPTIONS}
        prob += pulp.lpSum(Es.values()) == Et, f"Esplit_{t}"
        for s, v in Es.items():
            prob += v <= U * u[s], f"Ewmp_{t}_{s}"
        Y = pulp.lpSum(wmp_factor(t, s) * v for s, v in Es.items())
        Z = prob.add_variable(f"Z_{t}", 0)
        d = m.dip.get(t, 0)
        prob += Z <= Y, f"mcc1_{t}"
        prob += Z <= U * d, f"mcc2_{t}"
        prob += Z >= Y - U * (1 - d), f"mcc3_{t}"
        m.loss[t] = float(m.p[i]) * (Y - (1 - DIP_FACTOR) * Z)
        m.E[t], m.Es[t], m.Y[t], m.Z[t] = Et, Es, Y, Z
    m.u = u

    # 6. cash, cap and objective ---------------------------------------------------------------------------
    for t in YEARS:
        m.cash[t] = pulp.lpSum(coef * v for v, coef in cash_terms[t])
        if cap is not None:
            prob += m.cash[t] <= cap, f"cap_{t}"
    prob += pulp.lpSum(m.cash.values()) + pulp.lpSum(m.loss.values()), "total_cost"
    m.stats = dict(binaries=len(m.binaries()), continuous=len(prob.variables()) - len(m.binaries()),
                   constraints=len(prob.constraints()), state_vars=n_states, aux_vars=n_aux,
                   overlap_rows=n_overlap, items={k: len(v) for k, v in cs.items.items()}, big_M=U)
    return m


def tighten(m: MilpModel) -> dict:
    """Optional strengthening with valid lower bounds (does not change the set of integer solutions).

    For each year t, L_E[t] = min E_t and L_Y[t] = min Y_t over the LP relaxation (which contains every feasible
    portfolio, so these are valid lower bounds). Then add
        E_ts >= L_E[t] * u_s                 (perspective lower bound of the WMP disaggregation)
        Z_t  <= Y_t - L_Y[t] * (1 - dip_t)   (the fourth McCormick inequality, using the lower bound of Y_t)
    Both hold at every integer point; they only cut off fractional LP points (e.g. "half a diplomacy year that
    still saves 15% of the whole year's loss"), so the LP bound rises and branch-and-bound has less to do."""
    prob = m.prob
    obj = prob.objective
    LE, LY = {}, {}
    for t in YEARS:
        for target, store in ((m.E[t], LE), (m.Y[t], LY)):
            prob.setObjective(target)
            prob.solve(pulp.HiGHS(msg=False, mip=False, threads=1))
            store[t] = max(0.0, float(pulp.value(prob.objective)) - 1e-6)   # tiny safety margin for LP tolerance
    prob.setObjective(obj)
    for t in YEARS:
        for s, v in m.Es[t].items():
            prob += v >= LE[t] * m.u[s], f"Elow_{t}_{s}"
        d = m.dip.get(t, 0)
        prob += m.Z[t] <= m.Y[t] - LY[t] * (1 - d), f"mcc4_{t}"
    m.stats.update(tightened=True, L_E=LE, L_Y=LY, constraints=len(prob.constraints()))
    return dict(L_E=LE, L_Y=LY)
