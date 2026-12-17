"""Produce all Stage 4 outputs (PROVISIONAL). Usage: python3 -I run_stage4.py"""
import json, time
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from ewc26_stage4 import *

OUT.mkdir(exist_ok=True)
G = load_grid(); A = G["atlas"]
paths, derived = forecast_paths(); ALLP = {**paths, **derived}
X = float((G["V"] * G["Q"]).sum())
S = {"label": PROV, "conditional_exposure_given_war_$M": round(X, 1)}

# 0 tests --------------------------------------------------------------------------------
T = run_tests(G); assert all(t["passed"] for t in T), [t for t in T if not t["passed"]]
pd.DataFrame(T).to_csv(OUT / "00_model_tests.csv", index=False)

# 1 forecasts ----------------------------------------------------------------------------
rows = []
for name, p in ALLP.items():
    rows.append({"path": name, "type": "case stakeholder" if name in paths else "derived (analytical)",
                 **{str(y): round(100 * v, 2) for y, v in zip(YEARS, p)},
                 "sum of annual p (%) = expected war-starts x100": round(100 * p.sum(), 2),
                 "mean annual p (%)": round(100 * p.mean(), 2),
                 "P(at least one war-start 2027-31) (%) [info only]": round(100 * (1 - np.prod(1 - p)), 1),
                 "trend": "falling" if p[-1] < p[0] else ("rising" if p[-1] > p[0] else "flat")})
F1 = pd.DataFrame(rows); F1.to_csv(OUT / "01_forecast_paths_and_stats.csv", index=False)
arr = np.vstack(list(paths.values()))
F1b = pd.DataFrame({"year": YEARS, "min %": 100 * arr.min(0), "max %": 100 * arr.max(0), "range pp": 100 * (arr.max(0) - arr.min(0)),
                    "mean %": 100 * arr.mean(0), "std pp": 100 * arr.std(0), "max/min ratio": arr.max(0) / arr.min(0)})
F1b.to_csv(OUT / "01b_forecast_disagreement_by_year.csv", index=False)

# 2 baseline expected loss ---------------------------------------------------------------
rows = []
for name, p in ALLP.items():
    e = evaluate({}, p, G)
    rows.append({"path": name, **{str(y): round(v, 1) for y, v in zip(YEARS, e["el"])}, "five-year EL $M": round(e["total_el"], 1), "status": PROV})
B = pd.DataFrame(rows); B.to_csv(OUT / "02_baseline_expected_loss_PROVISIONAL.csv", index=False)

# 3 exposure decomposition ---------------------------------------------------------------
a = A[A["FINAL Country inclusion"] != "Outside"].copy()
a["V"] = a["Value used in provisional exposure ($M)"].fillna(0); a["q"] = a.damage_probability_if_war_pct / 100; a["Vq"] = a.V * a.q
d1 = a.groupby("FINAL Land type", dropna=False).agg(regions=("Region", "count"), value_M=("V", "sum"), exposure_M=("Vq", "sum")).sort_values("exposure_M", ascending=False)
d2 = a.groupby("FINAL Threat zone").agg(regions=("Region", "count"), value_M=("V", "sum"), exposure_M=("Vq", "sum")).sort_values("exposure_M", ascending=False)
d3 = a.groupby("Threat classification status").agg(regions=("Region", "count"), exposure_M=("Vq", "sum"))
for d in (d1, d2, d3): d["share_of_exposure_%"] = (100 * d.exposure_M / X).round(2)
with open(OUT / "03_exposure_decomposition_PROVISIONAL.csv", "w") as fh:
    fh.write("# by land type\n"); d1.to_csv(fh); fh.write("# by threat zone\n"); d2.to_csv(fh); fh.write("# by threat classification status\n"); d3.to_csv(fh)
top = a.sort_values("Vq", ascending=False).head(30)[["Region", "FINAL Land type", "V", "FINAL Threat zone", "q", "Vq", "Land classification status", "Threat classification status"]]
top.to_csv(OUT / "03b_top30_regions_by_exposure_PROVISIONAL.csv", index=False)
S["exposure_by_land_type"] = d1.exposure_M.round(1).to_dict(); S["exposure_by_threat_zone"] = d2.exposure_M.round(1).to_dict()
S["top10_share_%"] = round(100 * top.Vq.head(10).sum() / X, 1)

# 4 diplomacy ----------------------------------------------------------------------------
pstar = 1000 / (0.15 * X)
rows = []
for name, p in ALLP.items():
    for i, y in enumerate(YEARS):
        ben = 0.15 * p[i] * X
        rows.append({"path": name, "year": y, "p %": round(100 * p[i], 2), "EL avoided $M (no other measures)": round(ben, 1), "cost $M": 1000, "net benefit $M": round(ben - 1000, 1), "worthwhile alone": ben > 1000})
D = pd.DataFrame(rows); D.to_csv(OUT / "04_diplomacy_by_year_PROVISIONAL.csv", index=False)
S["diplomacy_breakeven_p_%_unprotected"] = round(100 * pstar, 2)

# 5 Western Mountain Pass ----------------------------------------------------------------
rows = []
for name, p in ALLP.items():
    base = evaluate({}, p, G)
    for start in YEARS:
        for fin in (True, False):
            e = evaluate({"wmp": dict(start=start, financed=fin)}, p, G)
            rows.append({"path": name, "start": start, "financing": "3 x $1,100M instalments" if fin else "cash $3,000M (assumed alternative)",
                         "spend in horizon $M": e["spend"].sum(), "post-2031 $M": e["post2031"], "EL avoided $M": round(base["total_el"] - e["total_el"], 1),
                         "net benefit $M": round(base["total_cost"] - e["total_cost"], 1)})
WM = pd.DataFrame(rows); WM.to_csv(OUT / "05_western_mountain_pass_PROVISIONAL.csv", index=False)
wmp_avoid_per_unit_p = sum(X * (1 - wmp_factor(y, 2027)) for y in YEARS)
S["wmp_breakeven_constant_p_%_(2027,instalments)"] = round(100 * 3300 / wmp_avoid_per_unit_p, 2)

# 6 standalone measure benchmarks --------------------------------------------------------
def standalone(name, p):
    res = []
    base = evaluate({}, p, G)
    def rec(measure, pkg, note=""):
        e = evaluate(pkg, p, G)
        dEL = base["total_el"] - e["total_el"]
        unit = evaluate(pkg, np.ones(NY), G); u0 = evaluate({}, np.ones(NY), G)
        avoid_per_p = u0["total_el"] - unit["total_el"]
        be = e["total_spend"] / avoid_per_p if avoid_per_p > 0 else np.inf
        res.append({"path": name, "measure": measure, "spend $M": round(e["total_spend"], 1), "EL avoided $M": round(dEL, 1), "net benefit $M": round(dEL - e["total_spend"], 1),
                    "benefit/cost": round(dEL / e["total_spend"], 3) if e["total_spend"] else None, "break-even constant annual p %": round(100 * be, 2), "note": note})
    rec("Diplomacy all five years", {"diplomacy": set(YEARS)})
    rec("Western Mountain Pass 2027 (instalments)", {"wmp": dict(start=2027, financed=True)})
    w = windows(G, 3, 3, require=lambda r0, c0: G["IN"][r0+1, c0+1])[0]
    rec(f"Best AD battery 2027 {win_name(w[1], w[2], 3, 3)}", {"aerial": [dict(kind="ad", mask=block(w[1], w[2], 3, 3), year=2027)]}, "cash; best 3x3 by V*q")
    f = windows(G, 10, 10, require=fighter_capital_ok)[0]
    rec(f"Best fighter squadron 2027 {win_name(f[1], f[2], 10, 10)}", {"aerial": [dict(kind="fighter", mask=block(f[1], f[2], 10, 10), year=2027)]}, "Capital Airport runway in central 4x4; conversion cost assumed $0 (p.25 'quickly adapted')")
    elig = ~(G["MT"] | G["RV"])
    tk = windows(G, 2, 2, require=lambda r0, c0: elig[r0:r0+2, c0:c0+2].all() and G["IN"][r0:r0+2, c0:c0+2].any())[0]
    rec(f"Best tank company 2027 {win_name(tk[1], tk[2], 2, 2)}", {"tank": [dict(mask=block(tk[1], tk[2], 2, 2), year=2027)]})
    VQ = G["V"] * G["Q"] * G["IN"]; sp = p.sum()
    hard = [(r, c) for r in range(16) for c in range(32) if 0.5 * VQ[r, c] * sp > 300]
    rec(f"Site hardening on all {len(hard)} regions where 0.5*V*q*sum(p) > $300M", {"hardening": [(r, c, 2027) for r, c in hard]}, ", ".join(cell_name(r, c) for r, c in hard))
    sp3 = p[2:].sum(); dr = [(r, c) for r in range(16) for c in range(32) if 0.3 * VQ[r, c] * sp3 > 20]
    rec(f"Drone factory 2027 + {len(dr)} drones (2029) where 0.3*V*q*sum(p29-31) > $20M", {"factory": dict(year=2027), "aerial": [dict(kind="drone", mask=block(r, c, 1, 1), year=2029) for r, c in dr]})
    return res
MB = pd.DataFrame([r for n, p in ALLP.items() for r in standalone(n, p)]); MB.to_csv(OUT / "06_standalone_measure_benchmarks_PROVISIONAL.csv", index=False)

# 7 procurement cost schedules -----------------------------------------------------------
rows = []
cat = pd.read_csv(INP / "catalogue_financial_inputs.csv")
for _, x in cat.iterrows():
    if x.asset in ("Regional diplomacy initiative", "Western Mountain Pass fortification"): continue
    for y in YEARS:
        for fin in (False, True):
            cf = catalogue_cash(float(x.purchase_cost_m), float(x.annual_operating_cost_m), y, fin)
            rows.append({"asset": x.asset, "purchase year": y, "financing": "instalments (+10% once)" if fin else "cash",
                         **{str(k): round(v, 2) for k, v in cf.items()}, "total 2027-31 $M": round(sum(cf.values()), 2),
                         "interest $M": round(0.1 * x.purchase_cost_m, 2) if fin else 0.0,
                         "note": "operational from 2 years after purchase" if x.asset == "Drone factory" else ""})
for start in YEARS:
    for fin in (True, False):
        cf = wmp_payments(start, fin)
        rows.append({"asset": "Western Mountain Pass fortification", "purchase year": start, "financing": "3 instalments of $1,100M" if fin else "cash $3,000M (assumed)",
                     **{str(k): v for k, v in cf.items() if k != "post-2031"}, "total 2027-31 $M": sum(v for k, v in cf.items() if k != "post-2031"),
                     "interest $M": 300.0 if fin else 0.0, "note": f"post-2031 payment ${cf.get('post-2031', 0):,.0f}M" if cf.get("post-2031") else ""})
for y in YEARS:
    rows.append({"asset": "Regional diplomacy initiative", "purchase year": y, "financing": "annual", **{str(k): (1000.0 if k == y else 0.0) for k in YEARS}, "total 2027-31 $M": 1000.0, "interest $M": 0.0, "note": "per implemented year"})
for n_m in (0, 1, 2, 3):
    rows.append({"asset": f"New 3-region runway ({n_m} on mountainous terrain)", "purchase year": 2027, "financing": "cash", "2027": 3000 + 400 * n_m, "total 2027-31 $M": 3000 + 400 * n_m, "interest $M": 0.0, "note": "regions take airport value $1,200M"})
PC = pd.DataFrame(rows); PC.to_csv(OUT / "07_procurement_and_financing_schedules.csv", index=False)

# 8 benchmark portfolios (greedy) per path + robustness ----------------------------------
t0 = time.time(); PORT = {}; STEPS = []
design = list(paths) + ["Pooled mean (equal weights)"]
for name in design:
    pkg, ch = greedy(ALLP[name], G)
    PORT[name] = pkg
    for c in ch: STEPS.append({"designed on path": name, **c})
pd.DataFrame(STEPS).to_csv(OUT / "08_benchmark_portfolios_greedy_PROVISIONAL.csv", index=False)
rows = []; fis = []
for dname, pkg in {"Do nothing": {}, **{f"Benchmark designed on: {k}": v for k, v in PORT.items()}}.items():
    for ename, p in ALLP.items():
        e = evaluate(pkg, p, G)
        rows.append({"portfolio": dname, "evaluated on path": ename, "spend $M": round(e["total_spend"], 1), "expected loss $M": round(e["total_el"], 1), "total risk-adjusted cost $M": round(e["total_cost"], 1)})
    e = evaluate(pkg, ALLP["Pooled mean (equal weights)"], G); ef = evaluate(with_financing(pkg, True), ALLP["Pooled mean (equal weights)"], G)
    for lab, ee in (("cash", e), ("instalments", ef)):
        for oil in (False, True):
            for i, y in enumerate(YEARS):
                spend = ee["spend"][i]; avail = 1500 + (350 if oil else 0)
                need = max(0.0, spend - avail); hc = min(1000.0, need)
                fis.append({"portfolio": dname, "financing": lab, "oil reopened": oil, "year": y, "spend $M": round(spend, 1), "defence budget $M": 1500, "oil revenue $M": 350 if oil else 0,
                            "gap after budget+oil $M": round(need, 1), "healthcare redirect needed $M (opportunity cost)": round(hc, 1),
                            "additional funding beyond healthcare $M": round(need - hc, 1), "unused defence budget $M": round(max(0.0, avail - spend), 1)})
R = pd.DataFrame(rows)
R["regret $M"] = R["total risk-adjusted cost $M"] - R.groupby("evaluated on path")["total risk-adjusted cost $M"].transform("min")
R.to_csv(OUT / "09_robustness_cost_and_regret_PROVISIONAL.csv", index=False)
FS = pd.DataFrame(fis); FS.to_csv(OUT / "10_fiscal_schedules_by_portfolio_PROVISIONAL.csv", index=False)
mr = R[R["evaluated on path"].isin(list(paths))].groupby("portfolio")["regret $M"].max().sort_values()
S["max_regret_over_five_case_paths_$M"] = mr.round(1).to_dict()
S["greedy_runtime_s"] = round(time.time() - t0, 1)

# 9 fiscal baseline + sensitivity grid ---------------------------------------------------
fb = M.fiscal_scenario_table()                    # original function: no-policy template
fb.to_csv(OUT / "11_fiscal_baseline_no_policy.csv", index=False)
grid = []
for dname, pkg in {"Do nothing": {}, **{f"Benchmark designed on: {k}": v for k, v in PORT.items()}}.items():
    for fin in (False, True):
        e = evaluate(with_financing(pkg, fin), ALLP["Pooled mean (equal weights)"], G)
        for hc in (0, 250, 500, 750, 1000):
            for oil in (False, True):
                gaps = np.maximum(0, e["spend"] - (1500 + hc + (350 if oil else 0)))
                grid.append({"portfolio": dname, "financing": "instalments" if fin else "cash", "healthcare redirect $M/yr": hc, "oil reopened": oil,
                             "five-year spend $M": round(e["total_spend"], 1), "peak-year spend $M": round(e["spend"].max(), 1), "CV of annual spend": round(e["spend"].std() / e["spend"].mean(), 3) if e["spend"].mean() else 0,
                             "years with unfunded gap": int((gaps > 0).sum()), "total unfunded gap $M": round(gaps.sum(), 1),
                             "healthcare opportunity cost $M (5 yr, if redirect used)": round(sum(min(hc, max(0, s - 1500 - (350 if oil else 0))) for s in e["spend"]), 1)})
pd.DataFrame(grid).to_csv(OUT / "12_fiscal_sensitivity_grid.csv", index=False)

# 10 oil decision ------------------------------------------------------------------------
oil = pd.DataFrame([{"item": "Contract revenue", "per year $M": 350, "five-year $M": 1750, "status": "case fact (p.36)"},
                    {"item": "Interaction with war probability or regional damage in the case model", "per year $M": 0, "five-year $M": 0, "status": "none specified in case — decision is separable from defence portfolio"},
                    {"item": "Environmental externality", "per year $M": None, "five-year $M": None, "status": "not quantified in case"},
                    {"item": "Political cost: reversing 83% referendum (2025)", "per year $M": None, "five-year $M": None, "status": "not quantified in case"},
                    {"item": "Break-even: accept only if unquantified costs < $350M/yr ($1,750M over 5 years)", "per year $M": 350, "five-year $M": 1750, "status": "analytical threshold"}])
oil.to_csv(OUT / "13_oil_refinery_decision_frame.csv", index=False)

# 11 sensitivities -----------------------------------------------------------------------
sens = []
pm = ALLP["Pooled mean (equal weights)"]; ref = PORT["Pooled mean (equal weights)"]
def atlas_variant(mod):
    a2 = A.copy(); mod(a2); return load_grid(a2)
def m1(a2): a2.loc[a2.Region.isin(["C15", "F6", "G8"]), "Value used in provisional exposure ($M)"] = 200.0
def m2(a2): a2.loc[a2.Region.isin(["B7", "I2"]), "Value used in provisional exposure ($M)"] = 50.0
def m3(a2):
    rng = a2["Threat plausible range"].astype(str)
    for i in a2.index[a2["Threat classification status"] == "Imputed assumption"]:
        a2.loc[i, "damage_probability_if_war_pct"] = min(int(v) for v in __import__("re").findall(r"\((\d+)%\)", rng[i]))
def m4(a2):
    for i in a2.index[a2["Threat classification status"] == "Imputed assumption"]: a2.loc[i, "damage_probability_if_war_pct"] = 80
for lab, mod in (("Stage 3 alt: C15/F6/G8 Rural (user obs)", m1), ("Stage 3 alt: B7/I2 Mountain (pixel reading)", m2),
                 ("Imputed threats at low end of range", m3), ("Imputed threats all Very High (80%) — stress", m4)):
    Gv = atlas_variant(mod)
    sens.append({"sensitivity": lab, "conditional exposure $M": round(float((Gv["V"] * Gv["Q"]).sum()), 1),
                 "baseline EL pooled $M": round(evaluate({}, pm, Gv)["total_el"], 1), "benchmark (pooled) total cost $M": round(evaluate(ref, pm, Gv)["total_cost"], 1)})
sens.insert(0, {"sensitivity": "Base (atlas v3)", "conditional exposure $M": round(X, 1), "baseline EL pooled $M": round(evaluate({}, pm, G)["total_el"], 1), "benchmark (pooled) total cost $M": round(evaluate(ref, pm, G)["total_cost"], 1)})
for k in (0.5, 1.5, 2.0):
    e0 = evaluate({}, pm * k, G); e1 = evaluate(ref, pm * k, G)
    sens.append({"sensitivity": f"War probability x{k} (pooled path), benchmark fixed", "conditional exposure $M": round(X, 1), "baseline EL pooled $M": round(e0["total_el"], 1), "benchmark (pooled) total cost $M": round(e1["total_cost"], 1)})
e1 = evaluate(with_financing(ref, True), pm, G)
sens.append({"sensitivity": "Benchmark (pooled) financed by instalments", "conditional exposure $M": round(X, 1), "baseline EL pooled $M": round(evaluate({}, pm, G)["total_el"], 1), "benchmark (pooled) total cost $M": round(e1["total_cost"], 1)})
pd.DataFrame(sens).to_csv(OUT / "14_sensitivities_PROVISIONAL.csv", index=False)

# summary ----------------------------------------------------------------------------------
S["baseline_EL_five_year_$M"] = B.set_index("path")["five-year EL $M"].to_dict()
S["benchmark_totals_on_own_path"] = {k: {kk: round(float(v), 1) for kk, v in zip(("spend", "EL", "total"), (evaluate(PORT[k], ALLP[k], G)["total_spend"], evaluate(PORT[k], ALLP[k], G)["total_el"], evaluate(PORT[k], ALLP[k], G)["total_cost"]))} for k in PORT}
S["tests_passed"] = f"{sum(t['passed'] for t in T)}/{len(T)}"
json.dump(S, open(OUT / "stage4_summary_PROVISIONAL.json", "w"), indent=2, default=str)
print(json.dumps(S, indent=1, default=str)[:6000])
