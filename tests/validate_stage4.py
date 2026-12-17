"""Independent re-computation checks on Stage 4 outputs (does not use the evaluate() engine)."""
import sys, pathlib, json, re, hashlib; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import pandas as pd, numpy as np
O = HERE / "outputs"; I = HERE / "inputs"; T = []
def t(n, ok, d=""): T.append({"check": n, "passed": bool(ok), "detail": d})
A = pd.read_csv(I / "ewc26_atlas_PROVISIONAL_model_input_v3.csv"); ip = A[A["FINAL Country inclusion"] != "Outside"]
X = float((ip["Value used in provisional exposure ($M)"].fillna(0) * ip.damage_probability_if_war_pct / 100).sum())
fc = pd.read_csv(I / "annual_war_forecasts.csv"); P = fc.pivot(index="year", columns="stakeholder", values="war_probability_pct") / 100
t("case p.12 forecasts reproduced exactly", P.loc[2027].to_dict() == {"Defence Industry Executive": .60, "Intelligence Director": .07, "Minister of Finance": .15, "The General": .25, "The Public": .05} and P.loc[2031].to_dict() == {"Defence Industry Executive": .40, "Intelligence Director": .37, "Minister of Finance": .11, "The General": .10, "The Public": .02})
t("conditional exposure = 74,970 (Stage 3 v3)", abs(X - 74970) < 1e-6, f"{X}")
B = pd.read_csv(O / "02_baseline_expected_loss_PROVISIONAL.csv").set_index("path")
t("baseline 5-yr EL = X * sum(p) for each stakeholder", all(abs(B.loc[s, "five-year EL $M"] - X * P[s].sum()) < 0.1 for s in P.columns))
D = pd.read_csv(O / "04_diplomacy_by_year_PROVISIONAL.csv")
t("diplomacy net = 0.15*p*X - 1000 (multiplicative 15%, not 15pp)", np.allclose(D["net benefit $M"], 0.15 * D["p %"] / 100 * X - 1000, atol=0.2))
W = pd.read_csv(O / "05_western_mountain_pass_PROVISIONAL.csv"); w = W[(W.path == "The General") & (W.start == 2027) & W.financing.str.startswith("3")].iloc[0]
pg = P["The General"].values; f = np.array([.95, .90, .85, .85, .85])
t("WMP EL avoided = X*sum p(1-f) with f=.95/.90/.85 (General, 2027)", abs(w["EL avoided $M"] - X * (pg * (1 - f)).sum()) < 0.2, f"{w['EL avoided $M']}")
t("WMP instalments: $3,300M in 2027-29, net = avoided - 3300", w["spend in horizon $M"] == 3300 and abs(w["net benefit $M"] - (w["EL avoided $M"] - 3300)) < 0.2)
# independent fiscal recomputation of constrained portfolios
S = pd.read_csv(O / "15_budget_constrained_portfolios_PROVISIONAL.csv"); F = pd.read_csv(O / "17_budget_constrained_fiscal_PROVISIONAL.csv")
COST = {"Fighter": (1500, 300), "AD battery": (400, 50), "Tank company": (300, 20), "Radar": (300, 50), "Hardening": (300, 0)}
ok = True; worst = 0
for (path, cap), g in S.groupby(["designed on path", "budget cap"]):
    spend = {y: 0.0 for y in range(2027, 2032)}
    for _, r in g.iterrows():
        m, y, fin = r.measure, int(r.start_year), r.financing
        if m.startswith("Diplomacy"): spend[y] += 1000; continue
        if m.startswith("Western Mountain Pass"):
            if fin == "instalments":
                for k in range(3):
                    if y + k <= 2031: spend[y + k] += 1100
            else: spend[y] += 3000
            continue
        if m.startswith("Drone factory"):
            n = int(re.search(r"— (\d+) drones", m).group(1)); pc, oc = 600, 0
            if fin == "instalments":
                for yy in range(y, 2032): spend[yy] += 660 / (2031 - y + 1)
            else: spend[y] += 600
            if y + 2 <= 2031: spend[y + 2] += 20 * n
            continue
        pc, oc = next(v for k, v in COST.items() if m.startswith(k))
        for yy in range(y, 2032):
            spend[yy] += oc + ((pc * 1.1 / (2031 - y + 1)) if fin == "instalments" else (pc if yy == y else 0))
    key = f"{path} | {cap}"
    got = F[F.portfolio == key].set_index("year")["spend $M"]
    diff = max(abs(got[y] - spend[y]) for y in spend); worst = max(worst, diff); ok &= diff < 0.11
    ok &= max(spend.values()) <= float(re.search(r"\$([\d,]+)M", cap).group(1).replace(",", "")) + 1e-6
t("constrained portfolios: annual spend recomputed independently from item list matches outputs and respects cap", ok, f"max abs diff ${worst:.3f}M")
R = pd.read_csv(O / "16_budget_constrained_robustness_PROVISIONAL.csv")
t("total cost = spend + expected loss in every robustness row", np.allclose(R["total risk-adjusted cost $M"], R["spend $M"] + R["expected loss $M"], atol=0.2))
dn = R[R.portfolio == "Do nothing"].set_index("evaluated on path")
t("'Do nothing' cost equals baseline EL", all(abs(dn.loc[s, "total risk-adjusted cost $M"] - B.loc[s, "five-year EL $M"]) < 0.2 for s in P.columns))
PC = pd.read_csv(O / "07_procurement_and_financing_schedules.csv")
ad = PC[(PC.asset == "Air-defence battery") & (PC["purchase year"] == 2027)].set_index("financing")
t("p.31-32 AD 2027: cash total $650M; instalments $88M+$50M x5 = $690M", ad.loc["cash", "total 2027-31 $M"] == 650 and abs(ad.loc["instalments (+10% once)", "total 2027-31 $M"] - 690) < 1e-6)
wp = PC[(PC.asset == "Western Mountain Pass fortification") & (PC["purchase year"] == 2027) & PC.financing.str.startswith("3")].iloc[0]
t("WMP schedule 2027: 1100/1100/1100/0/0", [wp[str(y)] for y in range(2027, 2032)] == [1100, 1100, 1100, 0, 0])
SN = pd.read_csv(O / "14_sensitivities_PROVISIONAL.csv").set_index("sensitivity")
t("instalment-financed benchmark costs more than cash benchmark (10% fee)", SN.loc["Benchmark (pooled) financed by instalments", "benchmark (pooled) total cost $M"] > SN.loc["Base (atlas v3)", "benchmark (pooled) total cost $M"])
FG = pd.read_csv(O / "12_fiscal_sensitivity_grid.csv"); fg = FG[(FG.portfolio != "Do nothing") & (FG["healthcare redirect $M/yr"] == 0) & (~FG["oil reopened"])]
t("fiscal grid: instalments spend > cash spend for every benchmark", all(g.set_index("financing").loc["instalments", "five-year spend $M"] > g.set_index("financing").loc["cash", "five-year spend $M"] for _, g in fg.groupby("portfolio")))
orig = (I / "ewc26_model.py").read_bytes()
t("original ewc26_model.py byte-identical to uploaded original", hashlib.sha256(orig).hexdigest() == "3da064f8647f2f899a3c63b02ae12a1ef6291f3a4969ecbd1c134f94dbe99168")
sys.path.insert(0, str(I)); import ewc26_model as M
try: M.baseline_expected_loss(20, A); blocked = False
except ValueError: blocked = True
t("original gate still refuses provisional atlas", blocked)
bad = []
for p in O.glob("*.csv"):
    txt = p.read_text().replace("no row labelled Verified", "")
    if re.search(r"(?<!NOT )\bVerified\b", txt.replace("Provisional — NOT verified", "")): bad.append(p.name)
t("no Stage 4 output labels anything 'Verified'", not bad, ", ".join(bad))
t("B7 and I2 carry no land type / value in model input", A.set_index("Region").loc[["B7", "I2"], "economic_value_m"].isna().all())
# ---- optimisation evidence (outputs 19-25), recomputed from the atlas / item lists, not from the engine
G19 = pd.read_csv(O / "19_greedy_vs_local_search_PROVISIONAL.csv").set_index("designed on path"); POOL = "Pooled mean (equal weights)"
R16 = pd.read_csv(O / "16_budget_constrained_robustness_PROVISIONAL.csv")
rec = R16[(R16.portfolio.str.startswith(POOL + " | cap $2,500")) & (R16["evaluated on path"] == POOL)].iloc[0]
t("greedy benchmark reproduced on re-run: spend $10,880M, EL $44,251.1M, total $55,131.1M", G19.loc[POOL, "greedy spend $M"] == 10880 and abs(G19.loc[POOL, "greedy expected loss $M"] - 44251.1) < 0.05 and abs(rec["total risk-adjusted cost $M"] - 55131.1) < 0.05)
t("local search finds no improving move for the selected (pooled) package", abs(G19.loc[POOL, "improvement $M"]) < 0.05)
t("local search never worsens any greedy package", (G19["improvement $M"] >= -1e-6).all())
IT = pd.read_csv(O / "21_selected_package_items_PROVISIONAL.csv"); AN = pd.read_csv(O / "22_selected_package_annual_PROVISIONAL.csv")
yrs = [str(y) for y in range(2027, 2032)]
t("selected package: item cash rows sum to $10,880M and to annual spend", abs(IT["five-year cash $M"].sum() - 10880) < 0.05 and np.allclose(IT[[f"cash {y} $M" for y in yrs]].sum().values, AN["package spend $M"].iloc[:5].values, atol=0.05))
sel_spend = F[F.portfolio.str.startswith(POOL + " | cap $2,500")].set_index("year")["spend $M"]
t("selected package annual spend identical across outputs 17 and 22, all <= $2,500M", np.allclose(sel_spend.values, AN["package spend $M"].iloc[:5].values, atol=0.05) and (sel_spend <= 2500).all())
pe = AN["effective war probability %"].iloc[:5].values / 100; ex = AN["conditional exposure with package $M"].iloc[:5].values
t("annual EL = effective p x protected exposure, summing to $44,251M", np.allclose(pe * ex, AN["expected loss with package $M"].iloc[:5].values, atol=0.1) and abs((pe * ex).sum() - 44251.1) < 0.2)
t("diplomacy years apply x0.85 to pooled p", np.allclose(AN["effective war probability %"].iloc[:5].astype(float).values, np.where(AN["diplomacy"].iloc[:5].astype(str) == "True", 0.85, 1) * AN["pooled war probability %"].iloc[:5].astype(float).values, atol=1e-3))
CE = pd.read_csv(O / "23_selected_package_cell_effects_PROVISIONAL.csv")
t("cell-level effects (333 cells) sum to annual protected exposure", len(CE) == 333 and np.allclose(CE[[f"exposure {y} $M" for y in yrs]].sum().values, ex, atol=0.5))
# break-even recomputed from the atlas
Ai = A.set_index("Region"); VQi = (Ai["Value used in provisional exposure ($M)"].fillna(0) * Ai.damage_probability_if_war_pct.fillna(0) / 100)
def blk(a, b):
    import re as _re
    c0, r0 = _re.match(r"([A-Z]+)(\d+)", a).groups(); c1, r1 = _re.match(r"([A-Z]+)(\d+)", b).groups()
    C = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","AA","AB","AC","AD","AE","AF"]
    return [f"{C[c]}{r}" for c in range(C.index(c0), C.index(c1) + 1) for r in range(int(r0), int(r1) + 1)]
BE = pd.read_csv(O / "20_breakeven_calculations.csv")
S_ad = VQi.reindex(blk("V5", "X7")).fillna(0).sum(); S_fj = VQi.reindex(blk("Q3", "Z12")).fillna(0).sum(); S_tk = VQi.reindex(blk("F10", "G11")).fillna(0).sum()
exp_be = {"Air-defence": 650 / (5 * 0.40 * S_ad), "Fighter": 3000 / (5 * 0.50 * S_fj), "Tank": 400 / (5 * 0.35 * S_tk), "Western": 3300 / (X * 0.60), "Diplomacy": 1000 / (0.15 * X)}
got = {k: BE[BE.measure.str.startswith(k)].iloc[0] for k in exp_be}
t("break-evens recomputed from atlas cells: AD 3.05%, fighter 3.71%, tank 4.02%, WMP 7.34% (3 x $1,100M), diplomacy 8.89%/yr",
  abs(100 * exp_be["Air-defence"] - got["Air-defence"]["break-even constant annual p (cash) %"]) < 1e-3 and abs(100 * exp_be["Fighter"] - got["Fighter"]["break-even constant annual p (cash) %"]) < 1e-3
  and abs(100 * exp_be["Tank"] - got["Tank"]["break-even constant annual p (cash) %"]) < 1e-3 and abs(100 * exp_be["Western"] - got["Western"]["break-even constant annual p (instalments) %"]) < 1e-3
  and abs(100 * exp_be["Diplomacy"] - got["Diplomacy"]["break-even constant annual p (cash) %"]) < 1e-3,
  ", ".join(f"{k} {100*v:.3f}%" for k, v in exp_be.items()))
t("break-even periods consistent: five-year cost / five-year sum of annual exposure reductions (diplomacy: one year / one year)",
  all(abs(r["five-year cost (cash) $M"] / r["sum of annual exposure reductions $M (= loss avoided at p=100% each year)"] * 100 - r["break-even constant annual p (cash) %"]) < 1e-3 for _, r in BE.dropna(subset=["five-year cost (cash) $M"]).iterrows()))
RB = pd.read_csv(O / "24_robustness_matrix_PROVISIONAL.csv").set_index("forecast path")
t("robustness: do-nothing totals = X * sum(p) for all five paths", all(abs(RB.loc[s, "do nothing: expected loss = total $M"] - X * P[s].sum()) < 0.1 for s in P.columns))
t("robustness: totals = spend + EL; regret = total - minimum found; selected identical to output 16",
  np.allclose(RB["selected package: total $M"], RB["selected package: spend $M"] + RB["selected package: expected loss $M"], atol=0.2)
  and np.allclose(RB["regret of selected $M"], RB["selected package: total $M"] - RB["minimum total found (benchmark) $M"], atol=0.2)
  and all(abs(RB.loc[s, "selected package: total $M"] - R16[(R16.portfolio.str.startswith(POOL + " | cap $2,500")) & (R16["evaluated on path"] == s)]["total risk-adjusted cost $M"].iloc[0]) < 0.2 for s in P.columns))
t("robustness: selected beats do nothing on 4 of 5 paths; Public +$5,702M; max regret $5,776M (Public)",
  (RB.loc[list(P.columns), "selected vs do nothing $M (negative = saves)"] < 0).sum() == 4 and abs(RB.loc["The Public", "selected vs do nothing $M (negative = saves)"] - 5702.2) < 0.2
  and abs(RB.loc[list(P.columns), "regret of selected $M"].max() - 5775.7) < 0.2)
FE = json.load(open(O / "25_feasibility_checks.json"))
t("feasibility: factory site exists, runway in central 4x4, no identical overlap, cap respected, tanks off mountain/river",
  FE["drone_factory_feasible_sites"] > 0 and FE["fighter_runway_U9_V9_W9_in_central_4x4"] and not FE["identical_overlap"] and FE["cap_respected"] and FE["tanks_cover_no_mountain_or_river"])
LR = json.load(open(HERE / "legacy_reconciliation" / "stage4_provisional_atlas_sensitivity_v3.json"))
t("legacy package reconciled: v3 base $74,970M; superseded v2 $74,980M; difference = B7 + I2 (2 x $50M x 10%)", LR["base_conditional_exposure_m"] == 74970 and LR["superseded_v2_base_m"] == 74980)
json.dump({"checks": T, "all_passed": all(x["passed"] for x in T)}, open(O / "18_independent_validation.json", "w"), indent=2)
for x in T: print("PASS" if x["passed"] else "FAIL", x["check"], x["detail"])
print(f"STAGE 4 INDEPENDENT: {sum(x['passed'] for x in T)}/{len(T)} checks passed"); sys.exit(0 if all(x["passed"] for x in T) else 1)
