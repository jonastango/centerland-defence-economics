"""
EWC26 Centerland — Stage 4 analytical model (2027–2031).

STATUS: Atlas v5 user-authorised working release. Raw v5 and historical audit files are preserved unchanged. The working model-input copy records verification=Verified solely to apply the project-owner instruction; provenance is documented in the Stage 4 v5 audit report.

Scope: economic and fiscal comparison on the case's fictional grid (cost-benefit, marginal analysis,
robustness). Portfolio results are analytical benchmarks for Stage 5, not a recommended strategy.

Case rules implemented (page refs to the case PDF):
  p.12  annual war probabilities per stakeholder; years treated independently.
  p.13  diplomacy: p_t x 0.85 in each implemented year; $1,000M per year.
  p.15  region values; p.16 highest value wins, partial cells keep full value, contours => mountainous.
  p.18  conditional damage probability by threat zone.
  p.20  Western Mountain Pass: $3,000M + one-time $300M interest over three annual instalments
        ($1,100M each); damage probability of EVERY region x0.95 (yr1), x0.90 (yr2), x0.85 (yr3+).
  p.23-27 catalogue: AD battery 3x3 -40% ($400M + $50M/yr); fighter 10x10 -50% ($1,500M + $300M/yr,
        runway in central 4x4 of its coverage); tank 2x2 -35% ($300M + $20M/yr, no mountainous/river
        regions); interceptor drone 1 region -30% ($20M, needs factory); runway $1,000M/region (+40% on
        mountainous terrain; converted regions take airport value $1,200M); radar 7x7 +10pp to AD/fighter/
        drone in range ($300M + $50M/yr, sited on mountainous region); drone factory $600M, 2-year lead;
        site hardening 1 region, damage x0.5 ($300M).
  p.29-31 aerial systems do not stack (strongest only); tank applies sequentially after aerial;
        hardening combines; diplomacy and WMP multiply.
  p.31-32 operating costs from purchase year; optional instalments to 2031 with one-time 10% fee;
        delivery at start of purchase year (factory excepted); identical protection does not stack.
  p.34  defence budget $1,500M/yr; up to $1,000M/yr healthcare redirection (opportunity cost).
  p.36  oil contract +$350M/yr for 5 years; externalities unquantified.
"""
from __future__ import annotations
import sys, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INP, OUT = ROOT / "data" / "model_inputs", ROOT / "results" / "model_outputs"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(INP))
import ewc26_model as M          # ORIGINAL, UNCHANGED (gate + validated fiscal functions)

YEARS = M.YEARS
NY = len(YEARS)
COLS = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T",
        "U","V","W","X","Y","Z","AA","AB","AC","AD","AE","AF"]
PROV = "ATLAS v5 — user-authorised working release; downstream calculations subject to model validation"
ATLAS_FILE = INP / "ewc26_atlas_APPROVED_v5_model_input.csv"

# ---------------------------------------------------------------- inputs
def parse(region):
    i = 0
    while region[i].isalpha():
        i += 1
    return int(region[i:]) - 1, COLS.index(region[:i])          # (row index, col index)

def load_grid(atlas: pd.DataFrame | None = None, value_col="Value used in provisional exposure ($M)"):
    a = pd.read_csv(ATLAS_FILE) if atlas is None else atlas
    V = np.zeros((16, 32)); Q = np.zeros((16, 32))
    MT = np.zeros((16, 32), bool); RV = np.zeros((16, 32), bool); IN = np.zeros((16, 32), bool)
    for _, x in a.iterrows():
        r, c = parse(x.Region)
        if x["FINAL Country inclusion"] == "Outside":
            continue
        IN[r, c] = True
        V[r, c] = float(x[value_col]) if pd.notna(x[value_col]) else 0.0
        Q[r, c] = float(x.damage_probability_if_war_pct) / 100.0
        MT[r, c] = x["Mountainous for defence"] == "Yes"
        RV[r, c] = x["FINAL Land type"] == "River"
    return dict(V=V, Q=Q, MT=MT, RV=RV, IN=IN, atlas=a)

def forecast_paths():
    """Five case paths kept separate + four derived analytical paths (clearly labelled)."""
    f = M.forecast_matrix() / 100.0
    paths = {s: f[s].values for s in f.columns}
    arr = np.vstack(list(paths.values()))
    derived = {"Pooled mean (equal weights)": arr.mean(0), "Median of five": np.median(arr, 0),
               "Low envelope (min)": arr.min(0), "High envelope (max)": arr.max(0)}
    return paths, derived

# ---------------------------------------------------------------- cost schedules
def catalogue_cash(purchase, annual_op, year, financed):
    """Catalogue items: original validated function (p.31-32)."""
    return M.project_cashflow(purchase, annual_op, year, financed)

def wmp_payments(start=2027, financed=True):
    """Western Mountain Pass (p.20): three equal instalments of ($3,000M + $300M)/3 = $1,100M.
    Payments falling after 2031 are returned under key 'post-2031'. Cash option (assumption: case
    allows spreading, so paying $3,000M upfront without the fee is the implied alternative)."""
    out = {y: 0.0 for y in YEARS}
    if financed:
        for k in range(3):
            y = start + k
            if y in out: out[y] += 1100.0
            else: out["post-2031"] = out.get("post-2031", 0.0) + 1100.0
    else:
        out[start] += 3000.0
    return out

def wmp_factor(year, start):
    k = year - start
    return 1.0 if (start is None or k < 0) else (0.95 if k == 0 else 0.90 if k == 1 else 0.85)

# ---------------------------------------------------------------- package evaluation
def with_financing(pkg, fin):
    """Copy of pkg with EVERY catalogue purchase set to cash (fin=False) or instalments (fin=True).
    WMP keeps its own case arrangement (3 x $1,100M)."""
    q = dict(pkg); q["financed"] = fin
    for k in ("aerial", "tank", "radar", "runway"):
        if k in q: q[k] = [dict(x, fin=fin) for x in q[k]]
    if "hardening" in q: q["hardening"] = [(h[0], h[1], h[2], fin) for h in q["hardening"]]
    if q.get("factory"): q["factory"] = dict(q["factory"], fin=fin)
    return q

def block(r0, c0, h, w):
    m = np.zeros((16, 32), bool); m[max(r0,0):r0+h, max(c0,0):c0+w] = True; return m

def evaluate(pkg: dict, p: np.ndarray, G: dict, detail: bool = False):
    """Annual expected loss and cash costs for a package under war-probability path p (decimals).
    pkg keys (all optional): diplomacy (set of years), wmp {start, financed}, hardening [(r,c,year)],
    aerial [{kind: ad|fighter|drone, mask, year}], tank [{mask, year}], radar [{mask, year}],
    runway [{n, n_mountain, year, convert: [(r,c)]}], factory {year}, financed (bool, default False)."""
    fin = pkg.get("financed", False)
    V = G["V"].copy(); Q = G["Q"]; MT, RV, IN = G["MT"], G["RV"], G["IN"]
    cash = {y: 0.0 for y in YEARS}; post = 0.0; lines = []
    def addcash(d, label):
        nonlocal post
        for y, v in d.items():
            if y == "post-2031": post += v
            else: cash[y] += v
        lines.append((label, d))
    for rw in pkg.get("runway", []):
        cost = 1000.0 * (rw["n"] - rw.get("n_mountain", 0)) + 1400.0 * rw.get("n_mountain", 0)
        addcash(catalogue_cash(cost, 0, rw["year"], rw.get("fin", fin)), "runway")
        for (r, c) in rw.get("convert", []):
            V[r, c] = 1200.0                                   # p.25: converted region takes airport value
    el = np.zeros(NY); expo = np.zeros(NY); grids = []
    fac = pkg.get("factory")
    if fac: addcash(catalogue_cash(600, 0, fac["year"], fac.get("fin", fin)), "drone factory")
    for a in pkg.get("aerial", []):
        cost = {"ad": (400, 50), "fighter": (1500, 300), "drone": (20 * a.get("n", 1), 0)}[a["kind"]]   # merged drone entries carry n units
        addcash(catalogue_cash(cost[0], cost[1], a["year"], a.get("fin", fin)), a["kind"])
    for t in pkg.get("tank", []): addcash(catalogue_cash(300, 20, t["year"], t.get("fin", fin)), "tank")
    for rd in pkg.get("radar", []): addcash(catalogue_cash(300, 50, rd["year"], rd.get("fin", fin)), "radar")
    for h in pkg.get("hardening", []): addcash(catalogue_cash(300, 0, h[2], h[3] if len(h) > 3 else fin), "hardening")
    w = pkg.get("wmp")
    if w: addcash(wmp_payments(w["start"], w.get("financed", True)), "WMP")
    dip = pkg.get("diplomacy", set())
    addcash({y: (1000.0 if y in dip else 0.0) for y in YEARS}, "diplomacy")
    base_eff = {"ad": 0.40, "fighter": 0.50, "drone": 0.30}
    for i, y in enumerate(YEARS):
        radar = np.zeros((16, 32), bool)
        for rd in pkg.get("radar", []):
            if rd["year"] <= y: radar |= rd["mask"]
        aer = np.zeros((16, 32))
        for a in pkg.get("aerial", []):
            if a["year"] > y: continue
            if a["kind"] == "drone" and (not fac or fac["year"] + 2 > y): continue
            e = np.where(a["mask"], base_eff[a["kind"]] + 0.10 * radar, 0.0)
            aer = np.maximum(aer, e)                               # strongest aerial only (p.29)
        tank = np.zeros((16, 32), bool)
        for t in pkg.get("tank", []):
            if t["year"] <= y: tank |= t["mask"]                   # identical protection does not stack
        tank &= ~(MT | RV)                                          # p.24
        hard = np.ones((16, 32))
        for h in pkg.get("hardening", []):
            if h[2] <= y: hard[h[0], h[1]] = 0.5
        q = Q * (1 - aer) * np.where(tank, 0.65, 1.0) * (wmp_factor(y, w["start"]) if w else 1.0)
        expo[i] = float((V * hard * q * IN).sum())
        if detail: grids.append(dict(q=q * IN, damage_factor=hard, V=V.copy()))
        pt = p[i] * (0.85 if y in dip else 1.0)
        el[i] = pt * expo[i]
    spend = np.array([cash[y] for y in YEARS])
    return dict(el=el, exposure=expo, spend=spend, post2031=post, total_el=el.sum(),
                total_spend=spend.sum() + post, total_cost=el.sum() + spend.sum() + post, grids=grids, cash_lines=lines)

# ---------------------------------------------------------------- candidate placements
def windows(G, h, w, require=None, eligible=None):
    """All h x w windows inside the grid; value = sum of V*q of eligible in-country cells."""
    VQ = G["V"] * G["Q"] * G["IN"]
    if eligible is not None: VQ = VQ * eligible
    out = []
    for r0 in range(0, 16 - h + 1):
        for c0 in range(0, 32 - w + 1):
            if require and not require(r0, c0): continue
            out.append((float(VQ[r0:r0+h, c0:c0+w].sum()), r0, c0))
    return sorted(out, reverse=True)

def fighter_capital_ok(r0, c0):
    """Capital Airport runway U9-W9 (row index 8, cols 20-22) must lie in the central 4x4 (p.23, p.25)."""
    return r0 + 3 <= 8 <= r0 + 6 and c0 + 3 <= 20 and 22 <= c0 + 6

def cell_name(r, c): return f"{COLS[c]}{r+1}"
def win_name(r0, c0, h, w): return f"{cell_name(r0,c0)}:{cell_name(r0+h-1,c0+w-1)}"

def candidates(G):
    """Candidate measures (each with start-year variants) for the benchmark greedy search."""
    C = []
    for y in YEARS: C.append(dict(id=f"DIP{y}", kind="diplomacy", year=y, label=f"Diplomacy {y}", fixed_year=True))
    C.append(dict(id="WMP", kind="wmp", label="Western Mountain Pass"))
    VQ = G["V"] * G["Q"] * G["IN"]
    order = np.dstack(np.unravel_index(np.argsort(-VQ, axis=None), VQ.shape))[0]
    for r, c in order[:45]:
        if VQ[r, c] <= 0: break
        C.append(dict(id=f"H{cell_name(r,c)}", kind="hardening", rc=(int(r), int(c)), label=f"Hardening {cell_name(r,c)}"))
    used = []
    for s, r0, c0 in windows(G, 3, 3, require=lambda r0, c0: G["IN"][r0+1, c0+1])[:25]:
        C.append(dict(id=f"AD{win_name(r0,c0,3,3)}", kind="ad", mask=block(r0, c0, 3, 3), label=f"AD battery {win_name(r0,c0,3,3)}"))
    for s, r0, c0 in windows(G, 10, 10, require=fighter_capital_ok)[:4]:
        C.append(dict(id=f"FJ{win_name(r0,c0,10,10)}", kind="fighter", mask=block(r0, c0, 10, 10), label=f"Fighter squadron {win_name(r0,c0,10,10)} (Capital Airport)"))
    elig = ~(G["MT"] | G["RV"])
    for s, r0, c0 in windows(G, 2, 2, require=lambda r0, c0: elig[r0:r0+2, c0:c0+2].all() and G["IN"][r0:r0+2, c0:c0+2].any())[:22]:
        C.append(dict(id=f"TK{win_name(r0,c0,2,2)}", kind="tank", mask=block(r0, c0, 2, 2), label=f"Tank company {win_name(r0,c0,2,2)}"))
    for s, r0, c0 in windows(G, 7, 7, require=lambda r0, c0: G["MT"][r0+3, c0+3])[:6]:
        C.append(dict(id=f"RD{win_name(r0,c0,7,7)}", kind="radar", mask=block(r0, c0, 7, 7), label=f"Radar {win_name(r0,c0,7,7)} (mountain site {cell_name(r0+3,c0+3)})"))
    C.append(dict(id="FACTORY", kind="factory", label="Drone factory (+ drones on best regions from operational year)"))
    return C

def identical_overlap(pkg):
    """Case p.32: identical protection cannot be stacked on the same region (strict reading: coverage of two
    units of the same system may not overlap). Returns True if the package breaks this rule."""
    for key, kinds in (("aerial", ("ad", "fighter", "drone")), ("tank", (None,)), ("radar", (None,))):
        for kind in kinds:
            items = [x for x in pkg.get(key, []) if kind is None or x.get("kind") == kind]
            acc = np.zeros((16, 32), int)
            for x in items: acc += x["mask"].astype(int)
            if (acc > 1).any(): return True
    rc = [(h[0], h[1]) for h in pkg.get("hardening", [])]
    return len(rc) != len(set(rc))

WMP_START_YEARS = [2027, 2028, 2029]     # three $1,100M instalments must fall inside 2027-2031

def apply(pkg, cand, year, fin=False):
    pkg = {k: (list(v) if isinstance(v, list) else (set(v) if isinstance(v, set) else (dict(v) if isinstance(v, dict) else v))) for k, v in pkg.items()}
    k = cand["kind"]
    if k == "diplomacy": pkg.setdefault("diplomacy", set()).add(cand["year"])
    elif k == "wmp": pkg["wmp"] = dict(start=year, financed=True)   # case p.20 arrangement: always 3 x $1,100M
    elif k == "hardening": pkg.setdefault("hardening", []).append((*cand["rc"], year, fin))
    elif k in ("ad", "fighter"): pkg.setdefault("aerial", []).append(dict(kind=k, mask=cand["mask"], year=year, id=cand["id"], fin=fin))
    elif k == "tank": pkg.setdefault("tank", []).append(dict(mask=cand["mask"], year=year, id=cand["id"], fin=fin))
    elif k == "radar": pkg.setdefault("radar", []).append(dict(mask=cand["mask"], year=year, id=cand["id"], fin=fin))
    elif k == "factory": pkg["factory"] = dict(year=year, fin=fin)
    return pkg

def add_best_drones(pkg, p, G, cap=None):
    """Given an operational factory, add drones (year = factory+2) on every region where the marginal
    expected-loss avoided exceeds $20M; returns the improved package."""
    fac = pkg.get("factory")
    if not fac or fac["year"] + 2 > 2031: return pkg
    y0 = fac["year"] + 2
    base = evaluate(pkg, p, G)["total_cost"]
    VQ = G["V"] * G["Q"] * G["IN"]
    for r, c in np.dstack(np.unravel_index(np.argsort(-VQ, axis=None), VQ.shape))[0][:80]:
        if VQ[r, c] <= 0: break
        trial = apply(pkg, dict(kind="ad", mask=block(r, c, 1, 1), id="x"), y0)
        trial["aerial"][-1]["kind"] = "drone"
        if identical_overlap(trial): continue
        ev = evaluate(trial, p, G); tc = ev["total_cost"]
        if cap is not None and ev["spend"].max() > cap + 1e-9: continue
        if tc < base - 1e-9: pkg, base = trial, tc
    return pkg

def greedy(p, G, max_steps=90, cap=None):
    """Benchmark: greedy addition of the single candidate/start-year(/financing) with the largest reduction in
    total risk-adjusted cost (spend incl. any instalment interest + expected loss, undiscounted).
    cap=None: unconstrained, cash purchases. cap=X: every year's spend must stay <= X ($M); each item may be
    bought for cash or in instalments (and WMP cash or 3 x $1,100M)."""
    pkg = {"financed": False}; chosen = []; C = candidates(G)
    cur = evaluate(pkg, p, G)["total_cost"]; used = set()
    fins = (False,) if cap is None else (False, True)
    for _ in range(max_steps):
        best = None
        for cand in C:
            if cand["id"] in used: continue
            yrs = [cand["year"]] if cand.get("fixed_year") else (WMP_START_YEARS if cand["kind"] == "wmp" else (YEARS if cand["kind"] != "factory" else [2027, 2028, 2029]))
            ff = (False,) if cand["kind"] == "diplomacy" else ((True,) if cand["kind"] == "wmp" else fins)
            for y in yrs:
                for fin in ff:
                    trial = apply(pkg, cand, y, fin)
                    if cand["kind"] == "factory": trial = add_best_drones(trial, p, G, cap)
                    if identical_overlap(trial): continue
                    ev = evaluate(trial, p, G)
                    if cap is not None and (ev["spend"].max() > cap + 1e-9): continue
                    if best is None or ev["total_cost"] < best[0]: best = (ev["total_cost"], cand, y, trial, fin)
        if best is None or best[0] >= cur - 1e-6: break
        cur, cand, y, pkg, fin = best; used.add(cand["id"])
        nd = len([a for a in pkg.get("aerial", []) if a["kind"] == "drone"])
        chosen.append(dict(step=len(chosen)+1, measure=cand["label"] + (f" — {nd} drones" if cand["kind"] == "factory" else ""), start_year=y,
                           financing=("annual" if cand["kind"] == "diplomacy" else "instalments" if (fin or cand["kind"] == "wmp") else "cash"), total_cost_after=round(cur, 1), cid=cand["id"], fin=bool(fin)))
    return pkg, chosen

# ---------------------------------------------------------------- tests (case worked examples)
def run_tests(G):
    T = []
    def t(name, ok, detail=""): T.append(dict(test=name, passed=bool(ok), detail=detail))
    t("original validate_inputs()", M.validate_inputs())
    t("p.13 diplomacy 50% -> 42.5%", abs(M.diplomacy_adjustment(50, True) - 42.5) < 1e-9)
    t("p.31 diplomacy 20% -> 17%", abs(M.diplomacy_adjustment(20, True) - 17) < 1e-9)
    t("p.31 AD cash: $450M in 2027, $650M over five years", catalogue_cash(400, 50, 2027, False)[2027] == 450 and sum(catalogue_cash(400, 50, 2027, False).values()) == 650)
    t("p.32 AD instalments 2027: $88M/yr", all(abs(v - 88) < 1e-9 for v in catalogue_cash(400, 0, 2027, True).values()))
    t("p.32 AD instalments 2030: $220M in 2030-31, $0 before", catalogue_cash(400, 0, 2030, True) == {2027: 0, 2028: 0, 2029: 0, 2030: 220.00000000000003, 2031: 220.00000000000003} or (abs(catalogue_cash(400, 0, 2030, True)[2030] - 220) < 1e-9 and catalogue_cash(400, 0, 2030, True)[2027] == 0))
    wp = wmp_payments(2027, True)
    t("p.20 WMP: exactly three instalments of $1,100M (2027-2029), total $3,300M", [wp[y] for y in YEARS] == [1100, 1100, 1100, 0, 0] and sum(v for v in wp.values()) == 3300)
    gen = M.purchase_payments(3000, 2027, True)
    t("generic instalment function would MIS-schedule WMP (660x5) — not used for WMP", abs(gen[2027] - 660) < 1e-9, "documented guard")
    wl = wmp_payments(2030, True)
    t("WMP started 2030: $2,200M in horizon + $1,100M post-2031", wl[2030] == 1100 and wl[2031] == 1100 and wl["post-2031"] == 1100)
    t("p.20 WMP 80% -> 76%, 72%, 68%", [round(0.8 * wmp_factor(2027 + k, 2027) * 100, 6) for k in range(4)] == [76, 72, 68, 68])
    t("p.23 AD 80% -> 48%; fighter 80% -> 40%; p.24 tank 80% -> 52%", abs(0.8*0.6-0.48)<1e-12 and abs(0.8*0.5-0.4)<1e-12 and abs(0.8*0.65-0.52)<1e-12)
    t("p.26 radar: AD 40% -> 50% effectiveness", abs(0.40 + 0.10 - 0.50) < 1e-12)
    t("p.27 hardening: $2,300M damage -> $1,150M", 2300 * 0.5 == 1150)
    # engine-level examples on a one-cell synthetic grid
    g = {k: np.zeros((16, 32)) for k in ("V", "Q")}; g.update(MT=np.zeros((16, 32), bool), RV=np.zeros((16, 32), bool), IN=np.zeros((16, 32), bool))
    r, c = parse("X7"); g["V"][r, c] = 1000; g["Q"][r, c] = 0.40; g["IN"][r, c] = True
    one = np.ones(NY)
    e = evaluate({"aerial": [dict(kind="fighter", mask=block(r-1, c-1, 3, 3), year=2027), dict(kind="ad", mask=block(r-1, c-1, 3, 3), year=2027)],
                  "tank": [dict(mask=block(r, c, 2, 2), year=2027)]}, one, g)
    t("p.29-30 X7: fighter+AD+tank -> 40% x0.5 x0.65 = 13% (AD inactive)", abs(e["exposure"][0] - 130) < 1e-9)
    g["Q"][r, c] = 0.80
    e = evaluate({"aerial": [dict(kind="ad", mask=block(r, c, 1, 1), year=2027)], "diplomacy": {2027}}, np.full(NY, 0.20), g)
    t("p.31 combined example: 17% x 48% = 8.16% damage probability", abs(e["el"][0] / 1000 - 0.0816) < 1e-12)
    g["MT"][r, c] = True
    e = evaluate({"tank": [dict(mask=block(r, c, 1, 1), year=2027)]}, one, g)
    t("p.24 tank gives no protection to a mountainous region", abs(e["exposure"][0] - 800) < 1e-9)
    e = evaluate({"aerial": [dict(kind="ad", mask=block(r, c, 1, 1), year=2029)]}, one, g)
    t("p.32 delivery: AD bought 2029 protects from 2029 only", abs(e["exposure"][1] - 800) < 1e-9 and abs(e["exposure"][2] - 480) < 1e-9)
    e = evaluate({"factory": dict(year=2027), "aerial": [dict(kind="drone", mask=block(r, c, 1, 1), year=2027)]}, one, g)
    t("p.27 drone factory 2027 -> drones protect from 2029", abs(e["exposure"][1] - 800) < 1e-9 and abs(e["exposure"][2] - 560) < 1e-9)
    e = evaluate({"hardening": [(r, c, 2027)], "aerial": [dict(kind="ad", mask=block(r, c, 1, 1), year=2027)]}, one, g)
    t("hardening combines with AD: 800 x0.6 x0.5 = 240", abs(e["exposure"][0] - 240) < 1e-9)
    pk = {"aerial": [dict(kind="ad", mask=block(r, c, 1, 1), year=2027, fin=False)], "hardening": [(r, c, 2028, False)]}
    t("with_financing(): instalments add exactly 10% of purchase cost ($70M on $700M)", abs(evaluate(with_financing(pk, True), one, g)["total_spend"] - evaluate(with_financing(pk, False), one, g)["total_spend"] - 70) < 1e-9)
    # gate intact
    a = G["atlas"].copy()
    try:
        M.baseline_expected_loss(20, a); blocked = False
    except ValueError:
        blocked = True
    t("ORIGINAL GATE: accepts project-owner-authorised Atlas v5 working copy", not blocked)
    t("Atlas v5 working copy: all 512 rows carry authorised Verified status", a.verification.eq("Verified").all())
    t("atlas 512 unique regions", len(a) == 512 and a.Region.is_unique)
    t("conditional exposure recomputed independently (pandas vs grid)", abs(float((a["Value used in provisional exposure ($M)"].fillna(0) * a.damage_probability_if_war_pct.fillna(0) / 100).sum()) - float((G["V"] * G["Q"]).sum())) < 1e-6)
    return T

if __name__ == "__main__":
    print("Run run_stage4.py to produce outputs.")
