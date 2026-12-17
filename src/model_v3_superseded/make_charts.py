"""Static report charts (PNG) from Stage 4 outputs. Palette: validated default categorical slots 1-5 on white."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
O = pathlib.Path(__file__).resolve().parent / "outputs"; CH = O / "charts"; CH.mkdir(exist_ok=True)
SER = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]; TXT = "#191919"; TXT2 = "#666666"; GRID = "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2, "axes.spines.top": False, "axes.spines.right": False})
def finish(ax, title, sub, fn):
    ax.set_title(title, loc="left", color=TXT, fontsize=12, fontweight="bold", pad=22); ax.text(0, 1.02, sub, transform=ax.transAxes, color=TXT2, fontsize=9)
    ax.grid(axis="y" if ax.get_ylim() else "x", color=GRID, lw=0.8); ax.set_axisbelow(True); plt.tight_layout(); plt.savefig(CH / fn, dpi=180); plt.close()
f = pd.read_csv(O / "01_forecast_paths_and_stats.csv"); yrs = ["2027", "2028", "2029", "2030", "2031"]
fig, ax = plt.subplots(figsize=(8, 4.5))
for i, (_, r) in enumerate(f[f.type == "case stakeholder"].iterrows()):
    ax.plot(yrs, r[yrs].astype(float), color=SER[i], lw=2, marker="o", ms=4, label=r.path)
pm = f[f.path == "Pooled mean (equal weights)"].iloc[0]
ax.plot(yrs, pm[yrs].astype(float), color=TXT, lw=2, ls="--", label="Pooled mean (equal weights)")
ax.set_ylabel("Annual probability of war (%)"); ax.legend(frameon=False, fontsize=8.5, ncol=2, loc="upper right"); ax.set_ylim(0, 65)
finish(ax, "Stakeholder war-probability paths diverge most in 2027 and 2031", "Case p.12; pooled mean is an analytical reference, not a case figure", "c1_forecast_paths.png")
d = pd.read_csv(O / "03_exposure_decomposition_PROVISIONAL.csv", comment="#", nrows=11)
d = d[d.exposure_M > 0].sort_values("exposure_M")
fig, ax = plt.subplots(figsize=(8, 4.2)); ax.barh(d["FINAL Land type"], d.exposure_M / 1000, color=SER[0], height=0.6)
for y, v in enumerate(d.exposure_M / 1000): ax.text(v + 0.3, y, f"${v:,.1f}B", va="center", color=TXT, fontsize=9)
ax.set_xlabel("Conditional damage exposure given war ($B)"); ax.grid(axis="x", color=GRID)
finish(ax, "Industrial areas, cities and the Capital carry 74% of exposure", "PROVISIONAL — atlas v3, Σ V×q = $74,970M; not an expected loss", "c2_exposure_by_land_type.png")
r = pd.read_csv(O / "16_budget_constrained_robustness_PROVISIONAL.csv")
case = ["The Public", "Minister of Finance", "The General", "Intelligence Director", "Defence Industry Executive", "Pooled mean (equal weights)"]
dn = r[r.portfolio == "Do nothing"].set_index("evaluated on path").loc[case, "total risk-adjusted cost $M"] / 1000
bm = r[r.portfolio.str.startswith("Pooled mean (equal weights) | cap $2,500")].set_index("evaluated on path").loc[case, "total risk-adjusted cost $M"] / 1000
fig, ax = plt.subplots(figsize=(8.5, 4.6)); y = np.arange(len(case)); h = 0.36
ax.barh(y + h/2 + 0.01, dn, h, color=SER[1], label="Do nothing (expected loss only)"); ax.barh(y - h/2 - 0.01, bm, h, color=SER[0], label="Pooled-path benchmark, $2.5B/yr cap (spend + expected loss)")
for yy, a, b in zip(y, dn, bm): ax.text(a + 1, yy + h/2, f"${a:,.1f}B", va="center", fontsize=8.5, color=TXT); ax.text(b + 1, yy - h/2, f"${b:,.1f}B", va="center", fontsize=8.5, color=TXT)
ax.set_yticks(y); ax.set_yticklabels(case); ax.set_xlabel("Five-year total risk-adjusted cost ($B, undiscounted)"); ax.legend(frameon=False, fontsize=8.5, loc="lower right"); ax.grid(axis="x", color=GRID)
finish(ax, "One budget-feasible benchmark lowers cost on every path but The Public's", "PROVISIONAL analytical benchmark for Stage 5 — not a recommended strategy", "c3_constrained_benchmark_robustness.png")
fs = pd.read_csv(O / "17_budget_constrained_fiscal_PROVISIONAL.csv"); fs = fs[fs.portfolio.str.startswith("Pooled mean (equal weights) | cap $2,500")]
fig, ax = plt.subplots(figsize=(8, 4)); ax.bar(fs.year.astype(str), fs["spend $M"], color=SER[0], width=0.55)
for i, v in enumerate(fs["spend $M"]): ax.text(i, v - 120, f"${v:,.0f}M".replace("$", r"\$"), ha="center", fontsize=9, color="white", fontweight="bold")
for lvl, lab in ((1500, "Defence budget $1,500M"), (2500, "+ full healthcare redirect $2,500M")):
    ax.hlines(lvl, -0.5, 4.33, color=TXT2, lw=1, ls="--"); ax.text(4.38, lvl, lab.replace("$", r"\$").replace(" $", "\n$").replace("redirect ", "redirect\n"), ha="left", va="center", fontsize=8, color=TXT2)
ax.set_ylabel("Annual spend ($M)"); ax.set_ylim(0, 2900); ax.set_xlim(-0.5, 5.4)
finish(ax, "The capped benchmark front-loads spending into 2027-2029", r"Pooled-path benchmark: healthcare redirect ~\$950-990M/yr in 2027-29 (~\$600M with oil)", "c4_constrained_benchmark_annual_spend.png")
print(sorted(p.name for p in CH.iterdir()))
