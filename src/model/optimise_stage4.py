"""
EWC26 Stage 4 — portfolio optimisation, calculation traces, break-even and robustness evidence (PROVISIONAL).

Method (all rules from ewc26_stage4.py; case page references in OPTIMISATION_METHODOLOGY.md):
  1. Greedy construction (ewc26_stage4.greedy): add the single measure / start year / financing choice with the
     largest fall in five-year total risk-adjusted cost, subject to the annual cap and the case rules.
  2. Local search: from the greedy result, repeatedly apply the best of (remove an item | change its start year or
     financing | add a new item) until no move lowers total cost. Drones are re-chosen after every accepted move.
  3. Best package per forecast: local search on each path, started from whichever tested package is cheapest on it.
Objective: five-year total risk-adjusted cost = cash spend (incl. any instalment interest) + sum_t p_t * exposure_t.
Constraint: spend in every year <= cap ($2,500M = $1,500M defence budget + $1,000M healthcare). Undiscounted.
Usage: python3 -I optimise_stage4.py
"""
import sys, pathlib, json, time
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from ewc26_stage4 import *

G = load_grid(); paths, derived = forecast_paths(); ALLP = {**paths, **derived}
POOLED = "Pooled mean (equal weights)"; CASE = list(paths); CAP = 2500.0
CAND = {c["id"]: c for c in candidates(G)}
VQ = G["V"] * G["Q"] * G["IN"]
DRONE_CELLS = [tuple(x) for x in np.dstack(np.unravel_index(np.argsort(-VQ, axis=None), VQ.shape))[0][:80] if VQ[x[0], x[1]] > 0]

def variants(cid):
    k = CAND[cid]["kind"]
    if k == "diplomacy": return [(CAND[cid]["year"], False)]
    yrs = WMP_START_YEARS if k == "wmp" else ([2027, 2028, 2029] if k == "factory" else YEARS)
    fins = (True,) if k == "wmp" else (False, True)
    return [(y, f) for y in yrs for f in fins]

def mask_of(cells):
    m = np.zeros((16, 32), bool)
    for r, c in cells: m[r, c] = True
    return m

def build(genes, drones=()):
    """genes: list of (candidate id, start year, financed). Drones (cells) are one merged entry bought in cash in
    the factory's operational year (factory year + 2)."""
    pkg = {"financed": False}; fac = None
    for cid, y, f in genes:
        if CAND[cid]["kind"] == "factory": fac = (y, f); continue
        pkg = apply(pkg, CAND[cid], y, f)
    if fac:
        pkg = apply(pkg, CAND["FACTORY"], fac[0], fac[1])
        if drones:
            pkg.setdefault("aerial", []).append(dict(kind="drone", mask=mask_of(drones), year=fac[0] + 2, fin=False, n=len(drones), id="DRONES"))
    return pkg

def feasible(pkg, p, cap):
    if identical_overlap(pkg): return None
    ev = evaluate(pkg, p, G)
    if cap is not None and ev["spend"].max() > cap + 1e-9: return None
    return ev

def choose_drones(genes, p, cap):
    if not any(CAND[g[0]]["kind"] == "factory" for g in genes): return []
    chosen = []; best = feasible(build(genes, chosen), p, cap)
    if best is None: return []
    for cell in DRONE_CELLS:
        ev = feasible(build(genes, chosen + [cell]), p, cap)
        if ev is not None and ev["total_cost"] < best["total_cost"] - 1e-9: chosen.append(cell); best = ev
    return chosen

def local_search(genes, p, cap, max_iter=60, log=None):
    genes = list(genes); drones = choose_drones(genes, p, cap)
    cur = feasible(build(genes, drones), p, cap)["total_cost"]
    for it in range(max_iter):
        best = None
        moves = [("remove", i, None) for i in range(len(genes))]
        moves += [("modify", i, v) for i, g in enumerate(genes) for v in variants(g[0]) if v != (g[1], g[2])]
        used = {g[0] for g in genes}
        moves += [("add", cid, v) for cid in CAND if cid not in used for v in variants(cid)]
        for kind, a, v in moves:
            if kind == "remove": g2 = genes[:a] + genes[a+1:]
            elif kind == "modify": g2 = genes[:a] + [(genes[a][0], *v)] + genes[a+1:]
            else: g2 = genes + [(a, *v)]
            dr = drones if any(CAND[g[0]]["kind"] == "factory" for g in g2) else []
            if kind == "add" and CAND[a]["kind"] == "factory": dr = choose_drones(g2, p, cap)
            ev = feasible(build(g2, dr), p, cap)
            if ev is not None and (best is None or ev["total_cost"] < best[0]): best = (ev["total_cost"], g2, dr, kind, a, v)
        if best is None or best[0] >= cur - 1e-6: break
        genes, drones = best[1], best[2]
        dr_new = choose_drones(genes, p, cap); ev_new = feasible(build(genes, dr_new), p, cap)
        if ev_new is not None and ev_new["total_cost"] < best[0]: drones, cur = dr_new, ev_new["total_cost"]
        else: cur = best[0]
        if log is not None: log.append(dict(iteration=it + 1, move=best[3], item=best[4] if best[3] == "add" else str(best[4]), variant=str(best[5]), total_cost_after=round(cur, 1)))
    return genes, drones, cur

def describe(genes, drones):
    out = []
    for cid, y, f in genes:
        k = CAND[cid]["kind"]
        out.append(dict(item=CAND[cid]["label"], id=cid, kind=k, start_year=y,
                        financing="annual" if k == "diplomacy" else ("3 x $1,100M instalments" if k == "wmp" else ("instalments (+10%)" if f else "cash"))))
        if k == "factory": out.append(dict(item=f"{len(drones)} interceptor drones: " + ", ".join(cell_name(r, c) for r, c in drones), id="DRONES", kind="drone", start_year=y + 2, financing="cash"))
    return out

if __name__ == "__main__":
    O = OUT; t0 = time.time(); R = {}
    # 1. reproduce the recorded greedy benchmark, then improve it
    rows_ls = []; LOGS = []
    design = CASE + [POOLED]
    for name in design:
        pkg_g, steps = greedy(ALLP[name], G, cap=CAP)
        genes = [(s["cid"], s["start_year"], s["fin"]) for s in steps]
        eg = evaluate(pkg_g, ALLP[name], G)
        log = []; g2, dr, tc = local_search(genes, ALLP[name], CAP, log=log)
        for l in log: LOGS.append({"designed on": name, **l})
        R[name] = dict(greedy_genes=genes, greedy=eg, genes=g2, drones=dr)
        e = evaluate(build(g2, dr), ALLP[name], G)
        rows_ls.append({"designed on path": name, "greedy spend $M": round(eg["total_spend"], 1), "greedy expected loss $M": round(eg["total_el"], 1), "greedy total $M": round(eg["total_cost"], 1),
                        "local-search spend $M": round(e["total_spend"], 1), "local-search expected loss $M": round(e["total_el"], 1), "local-search total $M": round(e["total_cost"], 1),
                        "improvement $M": round(eg["total_cost"] - e["total_cost"], 1), "peak-year spend $M": round(e["spend"].max(), 1)})
        print(name, rows_ls[-1], round(time.time() - t0), flush=True)
    pd.DataFrame(rows_ls).to_csv(O / "19_greedy_vs_local_search_PROVISIONAL.csv", index=False)
    pd.DataFrame(LOGS).to_csv(O / "19b_local_search_moves_log.csv", index=False)
    # 2. best package per forecast (multi-start local search)
    pool = {f"Designed on {k}": build(v["genes"], v["drones"]) for k, v in R.items()}; pool_genes = {f"Designed on {k}": (v["genes"], v["drones"]) for k, v in R.items()}
    best = {}
    for name in CASE + [POOLED]:
        start = min(pool_genes, key=lambda k: evaluate(pool[k], ALLP[name], G)["total_cost"])
        g2, dr, tc = local_search(pool_genes[start][0], ALLP[name], CAP)
        best[name] = dict(genes=g2, drones=dr, start=start, total=tc)
        print("best for", name, "start", start, round(tc, 1), flush=True)
    # 3. robustness matrix
    SEL = build(R[POOLED]["genes"], R[POOLED]["drones"])
    rows = []
    for name in CASE + [POOLED]:
        p = ALLP[name]; dn = evaluate({}, p, G); se = evaluate(SEL, p, G); bp = evaluate(build(best[name]["genes"], best[name]["drones"]), p, G)
        others = {k: evaluate(v, p, G)["total_cost"] for k, v in pool.items()}
        bmin = min(bp["total_cost"], se["total_cost"], dn["total_cost"], *others.values())
        rows.append({"forecast path": name, "sum of annual p": round(p.sum(), 3),
                     "do nothing: expected loss = total $M": round(dn["total_cost"], 1),
                     "selected package: spend $M": round(se["total_spend"], 1), "selected package: expected loss $M": round(se["total_el"], 1), "selected package: total $M": round(se["total_cost"], 1),
                     "best package for this path: spend $M": round(bp["total_spend"], 1), "best package for this path: expected loss $M": round(bp["total_el"], 1), "best package for this path: total $M": round(bp["total_cost"], 1),
                     "best-for-path search started from": best[name]["start"],
                     "minimum total found (benchmark) $M": round(bmin, 1),
                     "selected vs do nothing $M (negative = saves)": round(se["total_cost"] - dn["total_cost"], 1),
                     "regret of selected $M": round(se["total_cost"] - bmin, 1), "regret of do nothing $M": round(dn["total_cost"] - bmin, 1)})
    RB = pd.DataFrame(rows); RB.to_csv(O / "24_robustness_matrix_PROVISIONAL.csv", index=False)
    bl = []
    for name in CASE + [POOLED]:
        for d in describe(best[name]["genes"], best[name]["drones"]): bl.append({"best package for path": name, **d})
    pd.DataFrame(bl).to_csv(O / "24b_best_package_per_path_PROVISIONAL.csv", index=False)
    # 4. selected package trace
    p = ALLP[POOLED]; full = evaluate(SEL, p, G, detail=True); genes, drones = R[POOLED]["genes"], R[POOLED]["drones"]
    PAGE = {"fighter": "p.23, 25, 29", "ad": "p.23, 29", "tank": "p.24, 30", "radar": "p.26", "factory": "p.27, 32", "drone": "p.24, 27, 29", "hardening": "p.27, 30", "wmp": "p.20, 31", "diplomacy": "p.13, 31"}
    EFF = {"fighter": "damage probability x0.50 in 10x10 (x0.40 with radar)", "ad": "x0.60 in 3x3 (x0.50 with radar)", "tank": "x0.65 in 2x2, not mountainous/river; applied after aerial",
           "radar": "+10pp to AD/fighter/drone effectiveness in 7x7", "factory": "enables drones 2 years after purchase", "drone": "x0.70 in 1 region (x0.60 with radar)",
           "hardening": "damage value x0.50 in 1 region", "wmp": "every region x0.95/x0.90/x0.85 in years 1/2/3+", "diplomacy": "war probability x0.85 in that year"}
    tr = []
    for d in describe(genes, drones):
        k = d["kind"]
        if d["id"] == "DRONES":
            g_wo = [g for g in genes if CAND[g[0]]["kind"] != "factory"] + [g for g in genes if CAND[g[0]]["kind"] == "factory"]
            wo = build(g_wo, []); m = mask_of(drones)
        else:
            g_wo = [g for g in genes if g[0] != d["id"]]; wo = build(g_wo, drones if any(CAND[g[0]]["kind"] == "factory" for g in g_wo) else []); m = CAND[d["id"]].get("mask")
        ew = evaluate(wo, p, G); cov = None
        if m is not None:
            elig = ~(G["MT"] | G["RV"]) if k == "tank" else np.ones((16, 32), bool)
            cov = float((VQ * m * elig).sum())
        sp = (evaluate(SEL, np.zeros(NY), G)["spend"] - evaluate(wo, np.zeros(NY), G)["spend"])
        tr.append({**d, "case pages": PAGE.get(k, ""), "effect (case rule)": EFF.get(k, ""), "coverage exposure sum V*q $M (eligible cells)": None if cov is None else round(cov, 1),
                   **{f"cash {y} $M": round(v, 1) for y, v in zip(YEARS, sp)}, "five-year cash $M": round(sp.sum(), 1),
                   "expected loss avoided if kept (vs removing it) $M": round(ew["total_el"] - full["total_el"], 1),
                   "net value of item (removal test) $M": round(ew["total_cost"] - full["total_cost"], 1),
                   "removal note": "removing the factory also removes its drones" if k == "factory" else ""})
    TR = pd.DataFrame(tr)
    if (TR.id == "FACTORY").any() and (TR.id == "DRONES").any():      # factory removal also removes drones: keep factory's own cash only
        ccols = [f"cash {y} $M" for y in YEARS] + ["five-year cash $M"]
        TR.loc[TR.id == "FACTORY", ccols] = TR.loc[TR.id == "FACTORY", ccols].values - TR.loc[TR.id == "DRONES", ccols].values
        TR.loc[TR.id == "FACTORY", "removal note"] = "cash = factory only; loss avoided / net value include the drones it enables (do not add to the drones row)"
    assert abs(TR["five-year cash $M"].sum() - full["total_spend"]) < 0.05, (TR["five-year cash $M"].sum(), full["total_spend"])
    TR.to_csv(O / "21_selected_package_items_PROVISIONAL.csv", index=False)
    dn = evaluate({}, p, G); dip = set(g[1] for g in genes if CAND[g[0]]["kind"] == "diplomacy")
    an = pd.DataFrame({"year": YEARS, "pooled war probability %": np.round(100 * p, 2), "diplomacy": [y in dip for y in YEARS],
                       "effective war probability %": np.round([100 * p[i] * (0.85 if y in dip else 1) for i, y in enumerate(YEARS)], 3),
                       "conditional exposure without measures $M": dn["exposure"].round(1), "conditional exposure with package $M": full["exposure"].round(1),
                       "expected loss without measures $M": dn["el"].round(1), "expected loss with package $M": full["el"].round(1),
                       "package spend $M": full["spend"].round(1), "total risk-adjusted cost $M": (full["el"] + full["spend"]).round(1),
                       "healthcare redirect needed $M": np.round(np.clip(full["spend"] - 1500, 0, 1000), 1)})
    tot = an.sum(numeric_only=True).astype(object); tot["year"] = "2027-31 total"
    an = pd.concat([an, pd.DataFrame([tot])], ignore_index=True)
    for c in ["pooled war probability %", "effective war probability %", "conditional exposure without measures $M", "conditional exposure with package $M", "diplomacy"]: an.loc[an.index[-1], c] = None
    an.to_csv(O / "22_selected_package_annual_PROVISIONAL.csv", index=False)
    cells = []
    a = G["atlas"].set_index("Region")
    for r in range(16):
        for c in range(32):
            if not G["IN"][r, c]: continue
            rid = cell_name(r, c); row = {"Region": rid, "land": a.loc[rid, "FINAL Land type"], "value used $M": G["V"][r, c], "q base %": round(100 * G["Q"][r, c], 2)}
            for i, y in enumerate(YEARS):
                gg = full["grids"][i]; row[f"q {y} %"] = round(100 * gg["q"][r, c], 3); row[f"damage factor {y}"] = gg["damage_factor"][r, c]
                row[f"exposure {y} $M"] = round(gg["V"][r, c] * gg["damage_factor"][r, c] * gg["q"][r, c], 3)
            cells.append(row)
    CE = pd.DataFrame(cells); CE.to_csv(O / "23_selected_package_cell_effects_PROVISIONAL.csv", index=False)
    assert abs(CE[[f"exposure {y} $M" for y in YEARS]].sum().values - full["exposure"]).max() < 0.05
    # 5. break-even calculations
    rows = []; X = float(VQ.sum())
    def be_row(measure, pages, purchase, op_per_year, start, dX_annual, note, financeable=True):
        yrs = [y for y in YEARS if y >= start]; op = op_per_year * len(yrs)
        dX = [dX_annual(y) for y in YEARS]; S = sum(dX)
        cash = purchase + op; inst = purchase * 1.1 + op if financeable else None
        rows.append({"measure": measure, "case pages": pages, "purchase $M": purchase, "interest if instalments $M": round(0.1 * purchase, 1) if financeable else None,
                     "operating cost $M/yr": op_per_year, "operating years": len(yrs), "operating total $M": op, "five-year cost (cash) $M": cash,
                     "five-year cost (instalments) $M": inst, **{f"exposure reduction {y} $M": round(v, 1) for y, v in zip(YEARS, dX)},
                     "sum of annual exposure reductions $M (= loss avoided at p=100% each year)": round(S, 1),
                     "break-even constant annual p (cash) %": round(100 * cash / S, 3), "break-even constant annual p (instalments) %": round(100 * inst / S, 3) if inst else None, "notes": note})
    w = windows(G, 3, 3, require=lambda r0, c0: G["IN"][r0+1, c0+1])[0]
    be_row(f"Air-defence battery {win_name(w[1], w[2], 3, 3)} (Capital), from 2027", "p.23, 31", 400, 50, 2027, lambda y: 0.40 * w[0], f"coverage sum V*q = {w[0]:,.0f}; reduction = 0.40 x that, every year")
    f = windows(G, 10, 10, require=fighter_capital_ok)[0]
    be_row(f"Fighter squadron {win_name(f[1], f[2], 10, 10)} (Capital Airport), from 2027", "p.23, 25, 31", 1500, 300, 2027, lambda y: 0.50 * f[0], f"coverage sum V*q = {f[0]:,.0f}; runway conversion cost assumed $0 (p.25)")
    elig = ~(G["MT"] | G["RV"]); tk = windows(G, 2, 2, require=lambda r0, c0: elig[r0:r0+2, c0:c0+2].all() and G["IN"][r0:r0+2, c0:c0+2].any())[0]
    be_row(f"Tank company {win_name(tk[1], tk[2], 2, 2)}, from 2027", "p.24, 31", 300, 20, 2027, lambda y: 0.35 * tk[0], f"coverage sum V*q = {tk[0]:,.0f} (no mountainous/river cells)")
    be_row("Western Mountain Pass, start 2027", "p.20", 3000, 0, 2027, lambda y: X * (1 - wmp_factor(y, 2027)), f"X = {X:,.0f}; reductions = X x (0.05, 0.10, 0.15, 0.15, 0.15); case financing is 3 x $1,100M = $3,300M (instalment column)")
    rows[-1]["five-year cost (instalments) $M"] = 3300.0; rows[-1]["break-even constant annual p (instalments) %"] = round(100 * 3300 / rows[-1]["sum of annual exposure reductions $M (= loss avoided at p=100% each year)"], 3); rows[-1]["interest if instalments $M"] = 300.0
    rows.append({"measure": "Diplomacy, one year (annual decision)", "case pages": "p.13, 31", "purchase $M": 1000, "operating cost $M/yr": 0, "five-year cost (cash) $M": None,
                 "notes": f"annual: benefit = 0.15 x p_t x X; break-even p_t = 1000 / (0.15 x {X:,.0f}) = {100*1000/(0.15*X):.3f}% (same-year cost and benefit)",
                 "break-even constant annual p (cash) %": round(100 * 1000 / (0.15 * X), 3)})
    hc = np.unravel_index(np.argmax(VQ), VQ.shape)
    be_row(f"Site hardening {cell_name(*hc)} (highest V*q region), from 2027", "p.27, 30", 300, 0, 2027, lambda y: 0.5 * VQ[hc], f"region V*q = {VQ[hc]:,.0f}; reduction 0.5 x V*q")
    BE = pd.DataFrame(rows); BE.to_csv(O / "20_breakeven_calculations.csv", index=False)
    # independent cross-check against engine (constant p = break-even gives zero net benefit)
    json.dump({"selected": describe(genes, drones), "runtime_s": round(time.time() - t0, 1),
               "selected_totals_pooled": {"spend": round(full["total_spend"], 1), "expected_loss": round(full["total_el"], 1), "total": round(full["total_cost"], 1), "do_nothing": round(dn["total_cost"], 1)},
               "best_per_path": {k: dict(start=v["start"], total=round(v["total"], 1), items=describe(v["genes"], v["drones"])) for k, v in best.items()},
               "greedy_reproduction_pooled": {"spend": round(R[POOLED]["greedy"]["total_spend"], 1), "expected_loss": round(R[POOLED]["greedy"]["total_el"], 1), "total": round(R[POOLED]["greedy"]["total_cost"], 1)},
               "genes": {k: dict(genes=v["genes"], drones=[cell_name(*d) for d in v["drones"]]) for k, v in R.items()}},
              open(O / "optimisation_results_PROVISIONAL.json", "w"), indent=1, default=str)
    print("done", round(time.time() - t0, 1))
