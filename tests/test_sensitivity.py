"""Tests for Workstream D (sensitivity): the parameter-exposed wrapper must equal the audited engine at
the case parameters, the vectorised fast path must equal the wrapper, and the analyses must behave
as the maths says (monotone in effectiveness, 0 % discounting = undiscounted, analytic break-even)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from analysis.sensitivity import breakeven  # noqa: E402
from analysis.sensitivity.fast import FixedPortfolioModel  # noqa: E402
from analysis.sensitivity.model_access import ENGINE_EVALUATE, REFERENCE, S4, context  # noqa: E402
from analysis.sensitivity.wrapper import (DEFAULTS, engine_evaluate_patched, evaluate_params,  # noqa: E402
                                          greedy_params, params, saving, with_effectiveness_multiplier)

TOL = 0.01   # $M, per docs/STAGE11_PLAN.md rule 3


@pytest.fixture(scope="module")
def ctx():
    return context()


def random_portfolios(G, n: int = 12, seed: int = 7) -> list[dict]:
    """Random packages drawn from the engine's own candidates (every measure kind, random years and
    financing), plus drones and a runway conversion, so every branch of the loss loop is exercised."""
    rng = np.random.default_rng(seed)
    C = S4.candidates(G)
    out = []
    for _ in range(n):
        pkg = {"financed": False}
        for j in rng.choice(len(C), size=8, replace=False):
            c = C[j]
            y = c.get("year") if c.get("fixed_year") else int(rng.choice(S4.WMP_START_YEARS if c["kind"] in ("wmp", "factory") else S4.YEARS))
            pkg = S4.apply(pkg, c, y, bool(rng.integers(2)))
        if "factory" in pkg:
            for (r, col) in [(8, 20), (7, 21), (9, 22)]:
                pkg.setdefault("aerial", []).append(dict(kind="drone", mask=S4.block(r, col, 1, 1), year=2029, fin=False))
        if rng.integers(2):
            pkg["runway"] = [dict(n=1, n_mountain=0, year=2028, convert=[(5, 10)])]
        out.append(pkg)
    return out


# ---------------------------------------------------------------- wrapper == engine
@pytest.mark.parametrize("which", ["recommended", "do_nothing"])
def test_wrapper_equals_evaluate_at_defaults(ctx, which):
    pkg = ctx.pkg if which == "recommended" else {}
    e = ENGINE_EVALUATE(pkg, ctx.p, ctx.G)
    for force in (True, False):          # full re-computed loop and the exact engine shortcut
        w = evaluate_params(pkg, ctx.p, ctx.G, force_full=force)
        assert abs(w["total_cost"] - e["total_cost"]) < TOL
        assert np.allclose(w["el"], e["el"], atol=TOL) and np.allclose(w["spend"], e["spend"], atol=TOL)


def test_reference_figures_reproduced(ctx):
    e = evaluate_params(ctx.pkg, ctx.p, ctx.G, force_full=True)
    assert abs(evaluate_params({}, ctx.p, ctx.G, force_full=True)["total_cost"] - REFERENCE["baseline_el"]) < TOL
    assert abs(e["total_spend"] - REFERENCE["spend"]) < TOL
    assert abs(e["total_cost"] - REFERENCE["portfolio_total"]) < TOL
    assert np.allclose(e["spend"], REFERENCE["annual_spend"])


def test_wrapper_equals_evaluate_on_random_portfolios(ctx):
    for pkg in random_portfolios(ctx.G):
        for p in (ctx.p, ctx.paths["The Public"], ctx.paths["Defence Industry Executive"]):
            e = ENGINE_EVALUATE(pkg, p, ctx.G)["total_cost"]
            assert abs(evaluate_params(pkg, p, ctx.G, force_full=True)["total_cost"] - e) < TOL


def test_shortcut_equals_full_loop_under_scales(ctx):
    P = params(war_scale=1.7, value_scale=0.9, cost_scale=1.1, discount_rate=0.05)
    for pkg in [ctx.pkg, *random_portfolios(ctx.G, n=4, seed=3)]:
        a = evaluate_params(pkg, ctx.p, ctx.G, P)["total_cost"]
        b = evaluate_params(pkg, ctx.p, ctx.G, P, force_full=True)["total_cost"]
        assert abs(a - b) < TOL


def test_fast_path_equals_wrapper_at_random_parameters(ctx):
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    rng = np.random.default_rng(11)
    n = 25
    X = {k: (rng.uniform(0, 0.1, n) if k == "discount_rate" else DEFAULTS[k] * rng.uniform(0.6, 1.4, n))
         for k in DEFAULTS}
    got = F.evaluate(X)["saving"]
    for j in range(n):
        assert abs(got[j] - saving(ctx.pkg, ctx.p, ctx.G, {k: X[k][j] for k in DEFAULTS})) < TOL


# ---------------------------------------------------------------- behaviour
def test_saving_decreases_monotonically_as_effectiveness_decreases(ctx):
    ms = np.linspace(1.2, 0.0, 25)
    s = [saving(ctx.pkg, ctx.p, ctx.G, with_effectiveness_multiplier(params(), m)) for m in ms]
    assert all(b < a for a, b in zip(s, s[1:]))
    assert abs(s[-1] + REFERENCE["spend"]) < TOL          # m = 0: protection does nothing, saving = -spend


@pytest.mark.parametrize("key", ["eff_fighter", "eff_drone", "radar_bonus", "tank_reduction", "diplomacy_reduction"])
def test_saving_monotone_in_each_effectiveness_parameter(ctx, key):
    vals = np.linspace(DEFAULTS[key] * 1.2, 0.0, 9)
    s = [saving(ctx.pkg, ctx.p, ctx.G, params(**{key: v})) for v in vals]
    assert all(b < a for a, b in zip(s, s[1:]))


def test_zero_discount_reproduces_undiscounted(ctx):
    for pkg in ({}, ctx.pkg):
        e = ENGINE_EVALUATE(pkg, ctx.p, ctx.G)
        w = evaluate_params(pkg, ctx.p, ctx.G, params(discount_rate=0.0), force_full=True)
        assert abs(w["total_cost"] - e["total_cost"]) < TOL
        assert abs(w["total_spend"] - e["total_spend"]) < TOL and abs(w["total_el"] - e["total_el"]) < TOL
    F = FixedPortfolioModel(ctx.pkg, ctx.p, ctx.G)
    r = F.evaluate({"discount_rate": np.zeros(1)})
    assert abs(r["saving"][0] - (REFERENCE["baseline_el"] - REFERENCE["portfolio_total"])) < TOL


def test_discounting_reduces_present_values(ctx):
    a = evaluate_params(ctx.pkg, ctx.p, ctx.G, params(discount_rate=0.035))
    assert a["total_spend"] < REFERENCE["spend"] and a["total_el"] < REFERENCE["portfolio_el"]


def test_patched_greedy_at_defaults_reproduces_recommendation(ctx):
    pkg, steps = greedy_params(ctx.p, ctx.G, params())
    assert [s["cid"] for s in steps] == [s["cid"] for s in ctx.steps]
    assert abs(ENGINE_EVALUATE(pkg, ctx.p, ctx.G)["total_cost"] - REFERENCE["portfolio_total"]) < TOL
    assert S4.evaluate is ENGINE_EVALUATE                 # engine restored


def test_patch_restores_engine_on_error():
    with pytest.raises(RuntimeError):
        with engine_evaluate_patched(params()):
            raise RuntimeError
    assert S4.evaluate is ENGINE_EVALUATE


def test_war_breakeven_numeric_equals_analytic(ctx):
    b = breakeven.war_breakeven(ctx)
    assert abs(b["breakeven_scale_numeric"] - b["breakeven_scale_analytic"]) < 1e-8
    assert abs(saving(ctx.pkg, ctx.p, ctx.G, params(war_scale=b["breakeven_scale_numeric"]))) < TOL


def test_effectiveness_breakeven_is_a_root(ctx):
    m = breakeven.effectiveness_breakeven(ctx)["breakeven_multiplier"]
    assert 0 < m < 1
    assert abs(saving(ctx.pkg, ctx.p, ctx.G, with_effectiveness_multiplier(params(), m))) < TOL
