"""Defence-healthcare trade-off runner: exact frontier, marginal value, valuation of healthcare money (extension).

Usage (from the worktree root):
    python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py frontier --Hs 1000 900 800 --time-limit 600
    python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py valuation --vs 1.25 1.5 2.0 --time-limit 600
    python3 -I src/analysis/healthcare_tradeoff/run_tradeoff.py summary
Options: --tier tier2|tier1 (default tier2), --force (re-solve points already on disk).

Each solved point is written to results/healthcare_tradeoff/points/ as soon as it finishes, so runs can be split
across processes and resumed. Warm starts: every solution already on disk (any H), the recommended portfolio and the
greedy benchmark, each repaired to the point's cap and locally improved; the cheapest is passed to HiGHS.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import os
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "analysis.healthcare_tradeoff"

import numpy as np
import pandas as pd

from analysis.healthcare_tradeoff import core as C
from analysis.milp import choice_set as CS
from analysis.milp.engine_bridge import POOLED, YEARS, load

POINTS = C.RESULTS / "points"                 # tier 2 (main reading)
POINTS_BY_TIER = {"tier2": POINTS, "tier1": C.RESULTS / "points_tier1",   # tier 1: the greedy's own menu (companion)
                  "polish": C.RESULTS / "points_polish"}                    # incumbent polishing (restricted menu)
POLISH_SET = C.RESULTS / "polish_choice_set.json"


def polish_choice_set(G) -> CS.ChoiceSet:
    """Tier 2 restricted to the items used by any saved solution (frozen in polish_choice_set.json). Solving on this
    small menu is a heuristic for better incumbents only: its optimum is an upper bound for tier 2, never a bound below."""
    base = CS.tier2(G)
    keep = {k: set(v) for k, v in json.loads(POLISH_SET.read_text()).items()}
    items = {k: [it for it in base.items[k] if it.name in keep.get(k, set())] for k in base.items}
    return dataclasses.replace(base, name="tier2_restricted_to_used_items", items=items)


def freeze_polish_set(G) -> dict:
    """Collect the items (by name) used in every saved tier-1 / tier-2 solution."""
    base = CS.tier2(G)
    used: dict[str, set] = {k: set() for k in base.items}
    for t in ("tier1", "tier2"):
        for f in POINTS_BY_TIER[t].glob("*.json"):
            d = json.loads(f.read_text())
            pkg = C.DC.pkg_from_assignment(C.assignment_from_json(d["assignment"]), TIERS[t](G))
            for (k, j, _y, _f) in C.DC.assignment_from_pkg(pkg, base)["b"]:
                used[k].add(base.items[k][j].name)
    out = {k: sorted(v) for k, v in used.items()}
    POLISH_SET.write_text(json.dumps(out, indent=1))
    return out


TIERS = {"tier1": CS.tier1, "tier2": CS.tier2, "polish": polish_choice_set}
V_GRID = (1.0, 1.25, 1.5, 2.0)


def _point_path(tier: str, H: float | None = None, v: float | None = None) -> Path:
    return POINTS_BY_TIER[tier] / (f"H{int(H):04d}.json" if v is None else f"v{v:.2f}.json")


def _write_atomic(path: Path, obj: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2, default=str))
    os.replace(tmp, path)


def _saved_solutions(cs) -> list[tuple[str, dict]]:
    """Solutions already on disk, re-expressed as binaries of `cs` (via the engine package)."""
    out = []
    for f in sorted(f for d in POINTS_BY_TIER.values() for f in d.glob("*.json")):
        d = json.loads(f.read_text())
        a = C.assignment_from_json(d["assignment"])
        pkg = C.DC.pkg_from_assignment(a, TIERS[d["tier"]](_G_CACHE[0]))
        out.append((f"{d['tier']} {d['label']}", C._try_assignment(pkg, cs)))
    return out


_G_CACHE: list = []


_BASE: dict = {}


def _warm_candidates(cs, G) -> list[tuple[str, dict]]:
    if cs.name not in _BASE:                       # the greedy run takes ~15 s, so compute these once
        _BASE[cs.name] = [("recommended (MILP H=1000)", C.recommended_assignment(cs, G)),
                          ("greedy benchmark", C.greedy_assignment(cs, G))]
    cands = list(_BASE[cs.name])
    if not _G_CACHE:
        _G_CACHE.append(G)
    return cands + _saved_solutions(cs)


def run_points(jobs: list[tuple[float, float]], tier: str, time_limit: float, force: bool) -> None:
    """Solve (H, v) pairs in order; v = 1 is a frontier point."""
    POINTS_BY_TIER[tier].mkdir(parents=True, exist_ok=True)
    G, P = load()
    p = P[POOLED]
    cs = TIERS[tier](G)
    for H, v in jobs:
        path = _point_path(tier, H if v == 1.0 else None, None if v == 1.0 else v)
        if path.exists() and not force:
            print(f"skip {path.name} (exists)")
            continue
        label = f"H={int(H)}" if v == 1.0 else f"v={v:.2f}"
        r = C.solve_point(label, cs, p, G, H, v, _warm_candidates(cs, G), time_limit, tier,
                          log_path=path.parent / f"{path.stem}_highs.log")
        _write_atomic(path, r.to_json())
        s = r.solver
        print(json.dumps(dict(label=label, tier=tier, objective=round(s["objective"], 4), bound=round(s["dual_bound"], 4),
                              gap=round(s["gap_abs"], 4), secs=round(s["wall_seconds"], 1), status=s["highs_model_status"],
                              healthcare=r.engine["healthcare_total"], diff=r.milp_minus_engine,
                              ok=r.feasibility["all_ok"], warm=r.warm_start)), flush=True)


# ---------------------------------------------------------------------------------------------------- summary
def _all_points() -> list[dict]:
    """Every saved solve (tier 2, tier 1, polish; frontier and valuation)."""
    out = []
    for t, d in POINTS_BY_TIER.items():
        for f in sorted(d.glob("*.json")):
            x = json.loads(f.read_text())
            x["source"] = f"{t} {x['label']}"
            out.append(x)
    return out


def _fits(d: dict, cap: float) -> bool:
    return max(d["engine"]["annual_spend"]) <= cap + 1e-9


def _valued(d: dict, v: float) -> float:
    return d["engine"]["total_cost"] + (v - 1.0) * d["engine"]["healthcare_total"]


def frontier_table(allpts: list[dict], G, p) -> tuple[pd.DataFrame, dict]:
    """Best known portfolio per H (any saved solution that fits the cap 1500 + H; a solution found for a smaller H always
    fits) with the tier-2 solver's lower bound. Returns the table and {H: chosen point}."""
    t2 = {int(d["H"]): d for d in allpts if d["tier"] == "tier2" and d["v"] == 1.0}
    t1 = {int(d["H"]): d for d in allpts if d["tier"] == "tier1" and d["v"] == 1.0}
    rows, chosen = [], {}
    for H in sorted(t2):
        cap = C.cap_for(H)
        best = min((d for d in allpts if _fits(d, cap)), key=lambda d: d["engine"]["total_cost"])
        chosen[H] = best
        e, s = best["engine"], t2[H]["solver"]
        cs = TIERS[best["tier"]](G)
        a = C.assignment_from_json(best["assignment"])
        pkg = C.DC.pkg_from_assignment(a, cs)
        en = C.engine_numbers(pkg, p, G)                                   # re-evaluated here, not copied
        feas = C.feasibility(pkg, p, G, cap)
        counts = C.kind_counts(C.composition_rows(a, cs))
        row = dict(H_annual_limit=H, annual_cap=cap, best_source=best["source"],
                   total_cost=round(en["total_cost"], 4), spend=round(en["total_spend"], 4), expected_loss=round(en["total_el"], 4),
                   healthcare_redirected_5yr=round(en["healthcare_total"], 4),
                   **{f"healthcare_{y}": round(h, 2) for y, h in zip(YEARS, en["annual_healthcare"])},
                   defence_budget_used_5yr=round(en["defence_budget_used"], 2),
                   best_milp_minus_engine=best["milp_minus_engine"], feasible_all_checks=feas["all_ok"],
                   tier2_incumbent=round(t2[H]["engine"]["total_cost"], 4), tier2_dual_bound=s["dual_bound"],
                   tier2_gap_abs=s["gap_abs"], tier2_status=s["highs_model_status"], tier2_seconds=round(s["wall_seconds"], 1),
                   tier2_nodes=s["nodes"], tier2_warm_start=t2[H]["warm_start"],
                   tier1_optimum=round(t1[H]["engine"]["total_cost"], 4) if H in t1 else np.nan,
                   tier1_gap_abs=t1[H]["solver"]["gap_abs"] if H in t1 else np.nan,
                   tier1_seconds=round(t1[H]["solver"]["wall_seconds"], 1) if H in t1 else np.nan,
                   **{f"n_{k}": n for k, n in counts.items()})
        rows.append(row)
    df = pd.DataFrame(rows)
    # Valuation bound: if B_v is a proven lower bound of min C + (v-1) R (cap 2,500), every portfolio feasible at H has
    # R <= 5H, so C >= B_v - (v-1) * 5H. Valid for every H, from each tier-2 valuation solve.
    vb = {d["v"]: d["solver"]["dual_bound"] for d in allpts if d["tier"] == "tier2" and d["v"] != 1.0}
    df["valuation_bound"] = [max([b - (v - 1) * 5 * H for v, b in vb.items()], default=-np.inf) for H in df.H_annual_limit]
    # f(H) is non-increasing, so a bound at H' >= H is also a bound at H: valid bound = max of bounds to the right
    df["lower_bound"] = np.maximum(df.tier2_dual_bound, df.valuation_bound)[::-1].cummax()[::-1]
    df["gap_abs"] = df.total_cost - df.lower_bound
    df["gap_rel_pct"] = 100 * df.gap_abs / df.total_cost
    df["proven_optimal"] = df.gap_abs <= 0.01
    return df, chosen


def marginal_table(fr: pd.DataFrame) -> pd.DataFrame:
    """Finite-difference marginal values between neighbouring frontier points, with the range allowed by the gaps."""
    rows = []
    for (_, a), (_, b) in zip(fr.iloc[:-1].iterrows(), fr.iloc[1:].iterrows()):
        dR = b.healthcare_redirected_5yr - a.healthcare_redirected_5yr
        dC, dEL, dS = b.total_cost - a.total_cost, b.expected_loss - a.expected_loss, b.spend - a.spend
        dcap = 5 * (b.H_annual_limit - a.H_annual_limit)
        # true optimum f lies in [lower_bound, total_cost] at each point
        lo, hi = (a.lower_bound - b.total_cost) / dcap, (a.total_cost - b.lower_bound) / dcap
        rows.append(dict(segment=f"{a.H_annual_limit}->{b.H_annual_limit}", H_from=a.H_annual_limit, H_to=b.H_annual_limit,
                         extra_healthcare_redirected_5yr=dR, extra_spend=dS, change_expected_loss=dEL, change_total_cost=dC,
                         loss_avoided_per_1_healthcare=(-dEL / dR) if dR > 1e-9 else np.nan,
                         net_saving_per_1_healthcare=(-dC / dR) if dR > 1e-9 else np.nan,
                         net_saving_per_1_annual_cap=-dC / dcap,
                         net_saving_per_1_annual_cap_min=max(lo, 0.0), net_saving_per_1_annual_cap_max=hi))
    return pd.DataFrame(rows)


def h_star_from_frontier(fr: pd.DataFrame, v: float) -> dict:
    """Best frontier point for valued objective C + (v - 1) R (restricted to the uniform-cap grid)."""
    val = fr.total_cost + (v - 1) * fr.healthcare_redirected_5yr
    i = int(val.idxmin())
    return dict(v=v, H_annual_limit=int(fr.H_annual_limit[i]), healthcare_redirected_5yr=float(fr.healthcare_redirected_5yr[i]),
                valued_objective=float(val[i]), total_cost=float(fr.total_cost[i]))


def valuation_table(allpts: list[dict], fr: pd.DataFrame) -> tuple[list[dict], dict]:
    """H*(v): best known solution of min spend + loss + (v - 1) * healthcare (cap 2,500), with the tier-2 bound."""
    t2v = {d["v"]: d for d in allpts if d["tier"] == "tier2" and d["v"] != 1.0}
    h1000 = fr[fr.H_annual_limit == 1000].iloc[0]
    out, chosen = [], {}
    for v in V_GRID:
        best = min((d for d in allpts if _fits(d, C.cap_for(1000))), key=lambda d: _valued(d, v))
        chosen[v] = best
        e = best["engine"]
        bound = h1000.lower_bound if v == 1.0 else (t2v[v]["solver"]["dual_bound"] if v in t2v else np.nan)
        run = t2v.get(v)
        out.append(dict(v=v, best_source=best["source"], healthcare_redirected_5yr=e["healthcare_total"],
                        healthcare_per_year_avg=e["healthcare_total"] / 5,
                        **{f"healthcare_{y}": h for y, h in zip(YEARS, e["annual_healthcare"])},
                        total_cost=e["total_cost"], spend=e["total_spend"], expected_loss=e["total_el"],
                        valued_objective=_valued(best, v), lower_bound=bound, gap_abs=_valued(best, v) - bound,
                        tier2_seconds=run["solver"]["wall_seconds"] if run else h1000.tier2_seconds,
                        tier2_status=run["solver"]["highs_model_status"] if run else h1000.tier2_status,
                        frontier_grid_H=h_star_from_frontier(fr, v)["H_annual_limit"],
                        frontier_grid_healthcare_5yr=h_star_from_frontier(fr, v)["healthcare_redirected_5yr"]))
    return out, chosen


def compositions(chosen: list[tuple[str, dict]], G) -> tuple[pd.DataFrame, pd.DataFrame]:
    long = []
    for name, d in chosen:
        r = C.composition_rows(C.assignment_from_json(d["assignment"]), TIERS[d["tier"]](G))
        r.insert(0, "point", name)
        long.append(r)
    lg = pd.concat(long, ignore_index=True)
    lg["code"] = lg.year.astype(str) + " " + lg.financing.str.replace("instalments", "inst")
    mat = lg.pivot_table(index=["kind", "where"], columns="point", values="code", aggfunc=lambda s: "; ".join(s), sort=False).fillna("")
    mat = mat[[n for n, _ in chosen]]
    mat.insert(0, "n_points_using", (mat != "").sum(axis=1))
    return lg.drop(columns="code"), mat.reset_index().sort_values(["kind", "n_points_using"], ascending=[True, False])


def plot(fr: pd.DataFrame, mg: pd.DataFrame, val: list[dict], greedy: dict, path_frontier: Path, path_marginal: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, orange, violet, ink, ink2 = "#257de0", "#f47230", "#6a4ce2", "#191919", "#666666"
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": ink2, "axes.labelcolor": ink, "xtick.color": ink2, "ytick.color": ink2})

    fig, ax = plt.subplots(figsize=(8.5, 5.4), dpi=150)
    x, y = fr.healthcare_redirected_5yr / 1000, fr.total_cost / 1000
    ax.plot(x, y, color=blue, lw=2, marker="o", ms=6, mec="white", mew=1.5, zorder=3,
            label="Best portfolio found for annual cap 1,500 + H (H = 0, 100, ..., 1000)")
    ax.plot(x, fr.lower_bound / 1000, color=blue, lw=1.2, ls="--", zorder=2,
            label="Proven lower bound for the annual-cap problem")
    for xi, yi, H in zip(x, y, fr.H_annual_limit):
        if H in (0, 500, 1000):
            ax.annotate(f"H = {H}", (xi, yi), textcoords="offset points", xytext=(6, 8), color=ink2, fontsize=9)
    cur = fr[fr.H_annual_limit == 1000].iloc[0]
    ax.scatter([cur.healthcare_redirected_5yr / 1000], [cur.total_cost / 1000], s=150, facecolor="none", edgecolor=orange, lw=2.2,
               zorder=4, label=f"Recommended (MILP optimum): \\${cur.total_cost:,.2f}M, redirects \\${cur.healthcare_redirected_5yr:,.0f}M")
    ax.scatter([greedy["healthcare_total"] / 1000], [greedy["total_cost"] / 1000], s=70, marker="s", color=violet, edgecolor="white",
               lw=1.5, zorder=4, label=f"Greedy benchmark: \\${greedy['total_cost']:,.2f}M, redirects \\${greedy['healthcare_total']:,.0f}M")
    for d in val:
        if d["v"] == 1.0:
            continue
        ax.scatter([d["healthcare_redirected_5yr"] / 1000], [d["total_cost"] / 1000], s=60, marker="D", facecolor="white", edgecolor=ink, lw=1.3, zorder=5)
        same = d["healthcare_redirected_5yr"] == cur.healthcare_redirected_5yr
        ax.annotate(f"v = {d['v']:g}" + (" (same portfolio as v = 1)" if same else ""),
                    (d["healthcare_redirected_5yr"] / 1000, d["total_cost"] / 1000), textcoords="offset points",
                    xytext=(-12, -5) if same else (8, -14), ha="right" if same else "left", color=ink, fontsize=9)
    ax.scatter([], [], s=60, marker="D", facecolor="white", edgecolor=ink, label="Optimum if \\$1 of healthcare is worth \\$v, any annual split (extension)")
    ax.set_xlabel("Healthcare money redirected to defence, 2027–2031 total ($bn)")
    ax.set_ylabel("Minimum total risk-adjusted cost\n(spend + expected war loss, $bn)")
    ax.set_title("Defence–healthcare trade-off: MILP efficient frontier (pooled forecast)", color=ink, loc="left")
    ax.grid(True, color="#e6e6e6", lw=0.8)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    fig.tight_layout()
    fig.savefig(path_frontier)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.5, 4.2), dpi=150)
    lab = mg.segment
    ax.bar(range(len(mg)), mg.loss_avoided_per_1_healthcare, color=blue, width=0.7, zorder=3,
           label="Expected loss avoided per \\$1 redirected (best portfolios found)")
    ax.axhline(1.0, color=orange, lw=2, zorder=4, label="Break-even at face value: \\$1 avoided per \\$1 redirected")
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.set_xticks(range(len(mg)), [f"{s}" for s in lab], rotation=0, fontsize=8)
    ax.set_xlabel("Segment of the annual healthcare limit H ($M a year)")
    ax.set_ylabel("Expected war loss avoided\nper extra $1 of healthcare redirected")
    ax.set_title("Marginal defence value of healthcare money (frontier slopes)", color=ink, loc="left")
    ax.grid(True, axis="y", color="#e6e6e6", lw=0.8, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path_marginal)
    plt.close(fig)


def run_summary() -> dict:
    G, P = load()
    p = P[POOLED]
    allpts = _all_points()
    fr, chosen = frontier_table(allpts, G, p)
    mg = marginal_table(fr)
    val, vchosen = valuation_table(allpts, fr)
    fr.to_csv(C.RESULTS / "frontier.csv", index=False)
    mg.to_csv(C.RESULTS / "marginal_value.csv", index=False)
    pd.DataFrame(val).to_csv(C.RESULTS / "valuation_h_star.csv", index=False)
    lg, mat = compositions([(f"H={H}", d) for H, d in sorted(chosen.items())] +
                           [(f"v={v:g}", d) for v, d in vchosen.items() if v != 1.0], G)
    lg.to_csv(C.RESULTS / "compositions_long.csv", index=False)
    mat.to_csv(C.RESULTS / "composition_matrix.csv", index=False)
    greedy = C.engine_numbers(C.portfolios.greedy_benchmark(G), p, G)
    plot(fr, mg, val, greedy, C.RESULTS / "frontier.png", C.RESULTS / "marginal_value.png")
    cur = fr[fr.H_annual_limit == 1000].iloc[0]
    top = mg.iloc[-1]
    below = mg[mg.net_saving_per_1_annual_cap < 0.0]
    solves = [d for d in allpts]
    summary = dict(
        case_facts=dict(defence_budget_annual=C.DEFENCE_BUDGET, healthcare_redirectable_annual=C.HEALTH_MAX,
                        annual_cap_at_H_1000=C.DEFENCE_BUDGET + C.HEALTH_MAX),
        forecast=POOLED, objective="spend + expected war loss (case objective); valuation rows add (v-1) x healthcare redirected",
        reproduces_recommended=bool(abs(cur.total_cost - C.REF_RECOMMENDED_TOTAL) < 0.01),
        recommended_H1000=dict(total_cost=float(cur.total_cost), healthcare_total=float(cur.healthcare_redirected_5yr),
                               share_of_available=float(cur.healthcare_redirected_5yr) / (5 * C.HEALTH_MAX)),
        greedy_benchmark=dict(total_cost=greedy["total_cost"], healthcare_total=greedy["healthcare_total"]),
        frontier=fr[["H_annual_limit", "total_cost", "spend", "expected_loss", "healthcare_redirected_5yr", "lower_bound", "gap_abs",
                     "proven_optimal", "best_source", "tier2_seconds", "tier2_status", "tier1_optimum"]].to_dict("records"),
        frontier_monotone_non_increasing=bool((fr.total_cost.diff().dropna() <= 1e-6).all()),
        all_points_feasible=bool(fr.feasible_all_checks.all()),
        max_abs_milp_minus_engine=float(max(abs(d["milp_minus_engine"]) for d in solves)),
        total_value_of_healthcare_money_to_defence=dict(
            cost_at_H0=float(fr.total_cost.iloc[0]), cost_at_H1000=float(cur.total_cost),
            saving=float(fr.total_cost.iloc[0] - cur.total_cost), healthcare_used=float(cur.healthcare_redirected_5yr),
            average_net_saving_per_1=float((fr.total_cost.iloc[0] - cur.total_cost) / cur.healthcare_redirected_5yr),
            average_loss_avoided_per_1=float((fr.expected_loss.iloc[0] - cur.expected_loss) / cur.healthcare_redirected_5yr)),
        marginal=mg.to_dict("records"),
        shadow_price_at_H1000=dict(segment=top.segment, loss_avoided_per_1_healthcare=top.loss_avoided_per_1_healthcare,
                                   net_saving_per_1_healthcare=top.net_saving_per_1_healthcare,
                                   net_saving_per_1_annual_cap=top.net_saving_per_1_annual_cap,
                                   range_allowed_by_gaps=[top.net_saving_per_1_annual_cap_min, top.net_saving_per_1_annual_cap_max],
                                   note="At exactly H=1000 the cap is slack by $10M a year (spend 2,490), so one more $1 of cap is worth "
                                        "0 locally; the finite-difference slope over the last segment is reported."),
        first_segment_with_net_saving_below_0=(below.iloc[0].segment if len(below) else None),
        valuation_extension=val,
        solves=[dict(source=d["source"], seconds=d["solver"]["wall_seconds"], objective=d["solver"]["objective"],
                     dual_bound=d["solver"]["dual_bound"], status=d["solver"]["highs_model_status"]) for d in solves],
        no_payments_after_2031=bool(all(d["engine"]["post2031"] == 0 for d in solves)),
        total_solve_seconds=float(sum(d["solver"]["wall_seconds"] for d in solves)),
    )
    (C.RESULTS / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    pd.set_option("display.width", 250)
    print(fr[["H_annual_limit", "total_cost", "expected_loss", "healthcare_redirected_5yr", "lower_bound", "gap_abs", "best_source",
              "tier1_optimum", "feasible_all_checks", "best_milp_minus_engine"]].to_string())
    print(mg.to_string())
    print(pd.DataFrame(val).to_string())
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["frontier", "valuation", "summary", "freeze_polish"])
    ap.add_argument("--Hs", type=float, nargs="*", default=[1000, 900, 800, 700, 600, 500, 400, 300, 200, 100, 0])
    ap.add_argument("--vs", type=float, nargs="*", default=[v for v in V_GRID if v != 1.0])
    ap.add_argument("--time-limit", type=float, default=600.0)
    ap.add_argument("--tier", default="tier2", choices=list(TIERS))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.what == "frontier":
        run_points([(H, 1.0) for H in a.Hs], a.tier, a.time_limit, a.force)
    elif a.what == "valuation":
        run_points([(C.HEALTH_MAX, v) for v in a.vs], a.tier, a.time_limit, a.force)
    elif a.what == "freeze_polish":
        G, _ = load()
        print({k: len(v) for k, v in freeze_polish_set(G).items()})
    else:
        run_summary()


if __name__ == "__main__":
    main()
