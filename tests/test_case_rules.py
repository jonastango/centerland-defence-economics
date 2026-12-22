"""Case-rule unit tests: one test (or small group) per rule of the Centerland case study.

Each test builds a tiny package on a synthetic grid (see ``synthetic.py``), works out the expected number by
hand inside the test, and checks ``evaluate()`` (or the engine helper that implements the rule) against it.
Page numbers refer to the case PDF, as cited in the engine's module docstring.

Year index convention: index 0..4 = 2027..2031.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from ewc26_stage4 import (YEARS, apply, block, candidates, catalogue_cash, evaluate, fighter_capital_ok, greedy,
                          identical_overlap, load_grid, parse, wmp_factor, wmp_payments)
from synthetic import ONES, ZEROS, cell_mask, grid_with, square_mask

TOL = 1e-9


def spend(pkg: dict, g: dict | None = None) -> list[float]:
    """Annual cash spend of a package (the grid is irrelevant to cash, so an empty one-cell grid is used)."""
    g = g or grid_with({"X7": (1000, 0.4)})
    return evaluate(pkg, ZEROS, g)["spend"].tolist()


# ------------------------------------------------------------------ financing (p.31-32)
class TestFinancing:
    """Case p.31-32: purchases are paid in cash in the purchase year, or in equal instalments from the purchase
    year to 2031 with a one-time 10% interest charge on the purchase cost."""

    def test_cash_purchase_paid_in_full_in_purchase_year(self):
        """p.31: a cash purchase (site hardening, $300M, no operating cost) bought 2028 -> $300M in 2028 only."""
        pkg = {"hardening": [(*parse("X7"), 2028, False)]}          # $300M, no operating cost
        assert spend(pkg) == [0, 300, 0, 0, 0]

    def test_instalments_from_2027_add_ten_percent_once(self):
        """p.32 worked example: AD battery ($400M) by instalments from 2027 -> 400 x 1.10 / 5 = $88M a year."""
        pkg = {"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027, fin=True)]}
        s = evaluate(pkg, ZEROS, grid_with({"X7": (1000, 0.4)}))["spend"]
        ops = 50.0
        assert np.allclose(s, [88 + ops] * 5)

    def test_instalments_2030_example(self):
        """p.32 worked example: AD battery by instalments from 2030 -> 400 x 1.10 / 2 = $220M in 2030 and 2031,
        $0 before."""
        cf = catalogue_cash(400, 0, 2030, True)
        assert [cf[y] for y in YEARS] == pytest.approx([0, 0, 0, 220, 220], abs=TOL)

    @pytest.mark.parametrize("year", YEARS)
    def test_interest_is_one_time_ten_percent_whatever_the_start_year(self, year):
        """p.32: the 10% charge is one-time (not per year): total instalments = 1.10 x purchase for any start
        year, spread equally over 2031 - year + 1 payments, starting in the purchase year."""
        pkg_cash = {"hardening": [(*parse("X7"), year, False)]}
        pkg_fin = {"hardening": [(*parse("X7"), year, True)]}
        s_fin = spend(pkg_fin)
        n = 2031 - year + 1
        expected = [0.0] * (year - 2027) + [300 * 1.10 / n] * n
        assert s_fin == pytest.approx(expected, abs=TOL)
        assert sum(s_fin) - sum(spend(pkg_cash)) == pytest.approx(30.0, abs=TOL)

    def test_operating_costs_are_never_financed(self):
        """p.32: only the purchase cost may be financed. Fighter ($1,500M + $300M/yr) by instalments from 2029:
        1,500 x 1.10 / 3 = $550M + $300M operating = $850M in 2029-31."""
        pkg = {"aerial": [dict(kind="fighter", mask=cell_mask("X7"), year=2029, fin=True)]}
        assert spend(pkg) == pytest.approx([0, 0, 850, 850, 850], abs=TOL)


# ------------------------------------------------------------------ operating costs (p.31-32)
def test_operating_costs_start_in_purchase_year():
    """p.31-32: operating costs are paid every year from the purchase year to 2031. Fighter bought 2029 for cash:
    $1,500M + $300M in 2029, then $300M in 2030 and 2031; nothing in 2027-28. Five-year AD example (p.31):
    $450M in 2027 and $650M in total."""
    pkg = {"aerial": [dict(kind="fighter", mask=cell_mask("X7"), year=2029, fin=False)]}
    assert spend(pkg) == [0, 0, 1800, 300, 300]
    ad = catalogue_cash(400, 50, 2027, False)
    assert ad[2027] == 450 and sum(ad.values()) == 650


# ------------------------------------------------------------------ Western Mountain Pass (p.20)
class TestWesternMountainPass:
    """Case p.20: $3,000M + one-time $300M interest = three annual instalments of $1,100M; the damage
    probability of EVERY region is multiplied by 0.95 (year 1), 0.90 (year 2) and 0.85 (year 3 onwards)."""

    def test_three_instalments_of_1100(self):
        """p.20: WMP started 2027 -> $1,100M in 2027, 2028, 2029; $3,300M in total."""
        assert spend({"wmp": dict(start=2027, financed=True)}) == [1100, 1100, 1100, 0, 0]

    def test_late_start_pushes_an_instalment_past_2031(self):
        """p.20 + horizon: WMP started 2030 -> $1,100M in 2030 and 2031, one $1,100M payment after 2031 that
        still counts in total spend."""
        e = evaluate({"wmp": dict(start=2030, financed=True)}, ZEROS, grid_with({"X7": (1000, 0.4)}))
        assert e["spend"].tolist() == [0, 0, 0, 1100, 1100]
        assert e["post2031"] == 1100 and e["total_spend"] == 3300

    @pytest.mark.parametrize("start,factors", [
        (2027, [0.95, 0.90, 0.85, 0.85, 0.85]),
        (2028, [1.00, 0.95, 0.90, 0.85, 0.85]),
        (2029, [1.00, 1.00, 0.95, 0.90, 0.85]),
    ])
    def test_reduction_factor_by_year_applies_to_every_region(self, start, factors):
        """p.20: two regions (exposures 1000 x 0.4 = 400 and 200 x 0.8 = 160) are both scaled by the WMP factor
        of the year, i.e. exposure = 560 x factor."""
        g = grid_with({"X7": (1000, 0.4), "B2": (200, 0.8)})
        e = evaluate({"wmp": dict(start=start, financed=True)}, ONES, g)
        assert e["exposure"] == pytest.approx([560 * f for f in factors], abs=TOL)
        assert [wmp_factor(y, start) for y in YEARS] == pytest.approx(factors)

    def test_case_example_80_percent(self):
        """p.20 worked example: an 80% damage probability becomes 76%, 72%, 68%."""
        assert [0.8 * wmp_factor(2027 + k, 2027) for k in range(3)] == pytest.approx([0.76, 0.72, 0.68])


# ------------------------------------------------------------------ drone factory (p.27)
class TestDroneFactory:
    """Case p.27: interceptor drones (one region, -30%, $20M each) need a drone factory ($600M) which takes two
    years to build: a factory bought in year Y supplies drones that protect from Y + 2."""

    @pytest.mark.parametrize("fac_year", [2027, 2028, 2029])
    def test_two_year_lead(self, fac_year):
        """Factory in Y, drone on X7 (1000 x 0.8 = 800): exposure 800 before Y + 2, 800 x 0.7 = 560 from Y + 2."""
        g = grid_with({"X7": (1000, 0.8)})
        pkg = {"factory": dict(year=fac_year), "aerial": [dict(kind="drone", mask=cell_mask("X7"), year=fac_year)]}
        e = evaluate(pkg, ONES, g)
        expected = [800.0 if y < fac_year + 2 else 560.0 for y in YEARS]
        assert e["exposure"] == pytest.approx(expected, abs=TOL)

    def test_factory_cost_and_drone_cost(self):
        """p.27: factory $600M in its purchase year; drones $20M each (n units on a merged entry)."""
        pkg = {"factory": dict(year=2027), "aerial": [dict(kind="drone", mask=cell_mask("X7"), year=2029, n=3)]}
        assert spend(pkg) == [600, 0, 60, 0, 0]

    def test_drones_without_factory_protect_nothing(self):
        """p.27: no factory -> drones give no protection."""
        g = grid_with({"X7": (1000, 0.8)})
        e = evaluate({"aerial": [dict(kind="drone", mask=cell_mask("X7"), year=2027)]}, ONES, g)
        assert e["exposure"] == pytest.approx([800] * 5)


# ------------------------------------------------------------------ aerial systems and radar (p.23-26, p.29)
class TestAerialStrongestOnly:
    """Case p.29: aerial systems (AD 40%, fighter 50%, drone 30%) do not stack; only the strongest one covering a
    region counts. Case p.26: a radar adds +10 percentage points to every aerial system in its 7 x 7 range."""

    G1 = staticmethod(lambda: grid_with({"X7": (1000, 0.8)}))     # exposure 800 unprotected

    def ex(self, pkg) -> float:
        return float(evaluate(pkg, ONES, self.G1())["exposure"][0])

    @pytest.mark.parametrize("kind,eff", [("ad", 0.40), ("fighter", 0.50)])
    def test_single_system(self, kind, eff):
        """p.23: AD 80% -> 48%, fighter 80% -> 40%; on value 1000 that is 480 and 400."""
        assert self.ex({"aerial": [dict(kind=kind, mask=cell_mask("X7"), year=2027)]}) == pytest.approx(800 * (1 - eff))

    def test_ad_and_fighter_do_not_stack(self):
        """p.29: AD + fighter on the same region -> only the fighter's 50% counts (400), not 0.6 x 0.5 (240)."""
        pkg = {"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027),
                          dict(kind="fighter", mask=cell_mask("X7"), year=2027)]}
        assert self.ex(pkg) == pytest.approx(400)

    def test_ad_and_drone_do_not_stack(self):
        """p.29: AD (40%) + operational drone (30%) -> only AD counts: 800 x 0.6 = 480."""
        pkg = {"factory": dict(year=2027), "aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027),
                                                       dict(kind="drone", mask=cell_mask("X7"), year=2027)]}
        e = evaluate(pkg, ONES, self.G1())
        assert e["exposure"][2] == pytest.approx(480)

    @pytest.mark.parametrize("kind,eff", [("ad", 0.50), ("fighter", 0.60)])
    def test_radar_adds_ten_percentage_points(self, kind, eff):
        """p.26: AD 40% -> 50%, fighter 50% -> 60% inside radar range (additive pp, not x1.10)."""
        pkg = {"aerial": [dict(kind=kind, mask=cell_mask("X7"), year=2027)],
               "radar": [dict(mask=square_mask("U4", 7), year=2027)]}
        assert self.ex(pkg) == pytest.approx(800 * (1 - eff))

    def test_radar_drone(self):
        """p.26: drone 30% -> 40% inside radar range: 800 x 0.6 = 480 once the drone is operational."""
        pkg = {"factory": dict(year=2027), "aerial": [dict(kind="drone", mask=cell_mask("X7"), year=2027)],
               "radar": [dict(mask=square_mask("U4", 7), year=2027)]}
        assert evaluate(pkg, ONES, self.G1())["exposure"][2] == pytest.approx(480)

    def test_radar_then_strongest(self):
        """p.26 + p.29: AD inside radar (50%) vs fighter (50%) -> still 50%, never 0.5 x 0.5."""
        pkg = {"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027),
                          dict(kind="fighter", mask=cell_mask("X7"), year=2027)],
               "radar": [dict(mask=square_mask("U4", 7), year=2027)]}
        assert self.ex(pkg) == pytest.approx(800 * 0.4)     # fighter 60% inside radar is strongest

    def test_radar_alone_or_out_of_range_does_nothing(self):
        """p.26: a radar protects nothing by itself, and does not boost systems outside its range."""
        assert self.ex({"radar": [dict(mask=square_mask("U4", 7), year=2027)]}) == pytest.approx(800)
        pkg = {"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027)],
               "radar": [dict(mask=square_mask("A1", 7), year=2027)]}
        assert self.ex(pkg) == pytest.approx(480)

    def test_two_radars_do_not_add_twenty_points(self):
        """p.32 (identical protection does not stack): two overlapping radars still give +10pp only."""
        pkg = {"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027)],
               "radar": [dict(mask=square_mask("U4", 7), year=2027), dict(mask=square_mask("V5", 7), year=2027)]}
        assert self.ex(pkg) == pytest.approx(400)

    def test_delivery_at_start_of_purchase_year(self):
        """p.32: equipment is delivered at the start of its purchase year: AD bought 2029 protects 2029-31 only."""
        e = evaluate({"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2029)]}, ONES, self.G1())
        assert e["exposure"] == pytest.approx([800, 800, 480, 480, 480])


# ------------------------------------------------------------------ tanks (p.24, p.29-30)
class TestTank:
    """Case p.24: a tank company multiplies damage probability by 0.65 on its 2 x 2 regions, but gives no
    protection to mountainous or river regions; p.29-30: it applies sequentially after aerial protection."""

    def test_tank_on_ordinary_region(self):
        """p.24: 80% -> 52%: exposure 1000 x 0.8 x 0.65 = 520."""
        g = grid_with({"X7": (1000, 0.8)})
        assert evaluate({"tank": [dict(mask=square_mask("X7", 2), year=2027)]}, ONES, g)["exposure"][0] == pytest.approx(520)

    def test_tank_excluded_on_mountain_and_river(self):
        """p.24: a 2 x 2 tank over X7 (ordinary, 400), Y7 (mountain, 400), X8 (river, value 0 but q 0.4 kept to
        prove exclusion), Y8 (ordinary, 100): only X7 and Y8 are reduced -> 0.65 x 400 + 400 + 0.65 x 100."""
        g = grid_with({"X7": (1000, 0.4), "Y7": (1000, 0.4), "X8": (0, 0.4), "Y8": (250, 0.4)},
                      mountain=("Y7",), river=("X8",))
        e = evaluate({"tank": [dict(mask=square_mask("X7", 2), year=2027)]}, ONES, g)
        assert e["exposure"][0] == pytest.approx(0.65 * 400 + 400 + 0.65 * 100)

    def test_tank_sequential_after_aerial(self):
        """p.29-30 X7 worked example: fighter + AD + tank on a 40% region -> 40% x 0.5 x 0.65 = 13% (AD inactive)."""
        g = grid_with({"X7": (1000, 0.4)})
        r, c = parse("X7")
        pkg = {"aerial": [dict(kind="fighter", mask=block(r - 1, c - 1, 3, 3), year=2027),
                          dict(kind="ad", mask=block(r - 1, c - 1, 3, 3), year=2027)],
               "tank": [dict(mask=block(r, c, 2, 2), year=2027)]}
        assert evaluate(pkg, ONES, g)["exposure"][0] == pytest.approx(130)

    def test_two_tanks_do_not_stack(self):
        """p.32: two overlapping tanks still give x0.65, not x0.65^2."""
        g = grid_with({"X7": (1000, 0.8)})
        pkg = {"tank": [dict(mask=square_mask("X7", 2), year=2027), dict(mask=square_mask("W6", 2), year=2027)]}
        assert evaluate(pkg, ONES, g)["exposure"][0] == pytest.approx(520)


# ------------------------------------------------------------------ hardening (p.27, p.30)
def test_hardening_halves_damage_on_one_region_and_combines():
    """p.27: hardening one region halves economic damage ($2,300M -> $1,150M); p.30 it combines
    multiplicatively with aerial protection (800 x 0.6 x 0.5 = 240). It does not touch neighbouring regions and
    acts from its purchase year."""
    g = grid_with({"X7": (2300, 1.0), "Y7": (1000, 0.5)})
    e = evaluate({"hardening": [(*parse("X7"), 2028)]}, ONES, g)
    assert e["exposure"] == pytest.approx([2800, 1150 + 500, 1650, 1650, 1650])
    g2 = grid_with({"X7": (1000, 0.8)})
    e2 = evaluate({"hardening": [(*parse("X7"), 2027)], "aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027)]}, ONES, g2)
    assert e2["exposure"][0] == pytest.approx(240)


# ------------------------------------------------------------------ diplomacy (p.13, p.31)
def test_diplomacy_scales_only_that_years_probability():
    """p.13: diplomacy costs $1,000M in each year it is funded and multiplies THAT year's war probability by
    0.85 (multiplicative 15%, not 15 percentage points). With p = [0.5, 0.2, 0.3, 0.1, 0.4] and exposure 400,
    funding 2027 and 2029 gives EL = [0.425, 0.2, 0.255, 0.1, 0.4] x 400. p.31 combined example: p = 20% with
    diplomacy and an AD on an 80% region -> 17% x 48% = 8.16%."""
    g = grid_with({"X7": (1000, 0.4)})
    p = np.array([0.5, 0.2, 0.3, 0.1, 0.4])
    e = evaluate({"diplomacy": {2027, 2029}}, p, g)
    assert e["el"] == pytest.approx(np.array([0.425, 0.2, 0.255, 0.1, 0.4]) * 400)
    assert e["spend"].tolist() == [1000, 0, 1000, 0, 0]
    g2 = grid_with({"X7": (1000, 0.8)})
    e2 = evaluate({"aerial": [dict(kind="ad", mask=cell_mask("X7"), year=2027)], "diplomacy": {2027}}, np.full(5, 0.2), g2)
    assert e2["el"][0] / 1000 == pytest.approx(0.0816, abs=1e-12)


# ------------------------------------------------------------------ partial regions (p.16)
def test_partial_regions_keep_full_value():
    """p.16: a region only partly inside the country keeps its FULL value (not pro-rated); Outside regions are
    excluded entirely. A three-row atlas through the engine's own loader: Inside City 1600, Partial City 1600,
    Outside (value column empty) -> V = 1600, 1600, 0 and exposure 1600 x 0.4 + 1600 x 0.4 = 1280."""
    vc = "Value used in provisional exposure ($M)"
    atlas = pd.DataFrame({
        "Region": ["B2", "C3", "D4"],
        "FINAL Country inclusion": ["Inside", "Partial", "Outside"],
        vc: [1600.0, 1600.0, np.nan],
        "damage_probability_if_war_pct": [40.0, 40.0, np.nan],
        "Mountainous for defence": ["No", "No", np.nan],
        "FINAL Land type": ["City", "City", np.nan],
    })
    g = load_grid(atlas)
    assert g["V"][parse("B2")] == 1600 and g["V"][parse("C3")] == 1600
    assert not g["IN"][parse("D4")] and g["V"][parse("D4")] == 0
    assert evaluate({}, ONES, g)["exposure"][0] == pytest.approx(1280)


def test_partial_regions_keep_full_value_in_real_atlas(G):
    """p.16 on Atlas v5: every Partial region's grid value equals its full land-type value from the atlas."""
    a = G["atlas"]
    part = a[a["FINAL Country inclusion"] == "Partial"]
    assert len(part) == 91
    for _, row in part.iterrows():
        assert G["V"][parse(row.Region)] == pytest.approx(float(row["Value used in provisional exposure ($M)"]))


# ------------------------------------------------------------------ identical protection (p.32)
class TestIdenticalOverlap:
    """Case p.32 (strict reading): identical protection cannot be stacked: two units of the same system may not
    cover the same region. Different systems may overlap (the strongest-only rule then decides)."""

    def test_two_overlapping_ad_batteries_break_the_rule(self):
        assert identical_overlap({"aerial": [dict(kind="ad", mask=square_mask("B2", 3)), dict(kind="ad", mask=square_mask("D4", 3))]})

    def test_adjacent_ad_batteries_are_allowed(self):
        """B2:D4 and E2:G4 touch but share no region."""
        assert not identical_overlap({"aerial": [dict(kind="ad", mask=square_mask("B2", 3)), dict(kind="ad", mask=square_mask("E2", 3))]})

    def test_different_systems_may_overlap(self):
        """AD + fighter + drone on the same region is allowed (strongest-only rule applies instead)."""
        assert not identical_overlap({"aerial": [dict(kind="ad", mask=cell_mask("X7")),
                                                 dict(kind="fighter", mask=square_mask("U4", 10)),
                                                 dict(kind="drone", mask=cell_mask("X7"))]})

    @pytest.mark.parametrize("key", ["tank", "radar"])
    def test_overlapping_tanks_or_radars(self, key):
        assert identical_overlap({key: [dict(mask=square_mask("B2", 2)), dict(mask=square_mask("C3", 2))]})
        assert not identical_overlap({key: [dict(mask=square_mask("B2", 2)), dict(mask=square_mask("D4", 2))]})

    def test_duplicate_hardening(self):
        assert identical_overlap({"hardening": [(1, 1, 2027), (1, 1, 2029)]})
        assert not identical_overlap({"hardening": [(1, 1, 2027), (1, 2, 2027)]})


# ------------------------------------------------------------------ fighter siting (p.23, p.25)
class TestFighterCapitalOk:
    """Case p.23 and p.25: the fighter squadron's 10 x 10 coverage must have the Capital Airport runway (U9-W9:
    row index 8, column indices 20-22) inside its central 4 x 4 block (rows r0+3..r0+6, cols c0+3..c0+6)."""

    def test_exhaustive_against_hand_derivation(self):
        """By hand: row 8 in [r0+3, r0+6] -> r0 in {2,3,4,5}; cols 20..22 in [c0+3, c0+6] -> c0 in {16,17}.
        So exactly 8 of the 7 x 23 = 161 in-grid windows are valid."""
        ok = {(r0, c0) for r0 in range(16 - 10 + 1) for c0 in range(32 - 10 + 1) if fighter_capital_ok(r0, c0)}
        assert ok == {(r0, c0) for r0 in (2, 3, 4, 5) for c0 in (16, 17)}

    def test_selected_window_q3_z12(self):
        """The audited portfolio's fighter Q3:Z12 (r0=2, c0=16) is valid; P3:Y12 (c0=15) would not be."""
        assert fighter_capital_ok(*parse("Q3")) and not fighter_capital_ok(*parse("P3"))

    def test_runway_cells_are_airports_and_inside_candidate_central_blocks(self, G):
        """U9, V9, W9 are Airport regions in Atlas v5, and every fighter candidate's central 4 x 4 contains them."""
        a = G["atlas"].set_index("Region")
        assert (a.loc[["U9", "V9", "W9"], "FINAL Land type"] == "Airport").all()
        fighters = [c for c in candidates(G) if c["kind"] == "fighter"]
        assert fighters
        for f in fighters:
            rows, cols = np.where(f["mask"])
            r0, c0 = rows.min(), cols.min()
            centre = np.zeros((16, 32), bool)
            centre[r0 + 3:r0 + 7, c0 + 3:c0 + 7] = True
            assert all(centre[parse(x)] for x in ("U9", "V9", "W9"))


# ------------------------------------------------------------------ annual cap (p.34)
class TestAnnualCap:
    """Case p.34: defence budget $1,500M a year plus up to $1,000M redirected from healthcare -> cash cap $2,500M
    in every year. The optimiser must never choose a package that breaks the cap in any year."""

    def test_cap_value(self):
        import ewc26_model as M
        assert M.ANNUAL_DEFENCE_BUDGET_M + M.ANNUAL_HEALTHCARE_ALLOCATION_M == 2500.0

    def test_hand_package_breaks_a_tight_cap(self):
        """Fighter (cash, 2027) + diplomacy 2027: 1,500 + 300 + 1,000 = $2,800M in 2027 > $2,500M."""
        pkg = {"aerial": [dict(kind="fighter", mask=cell_mask("X7"), year=2027)], "diplomacy": {2027}}
        s = spend(pkg)
        assert s == [2800, 300, 300, 300, 300] and max(s) > 2500

    def test_greedy_respects_a_tight_cap_on_synthetic_grid(self):
        """With a $700M cap a cash fighter ($1,800M) or financed fighter ($630M + other items) can only enter if
        affordable; whatever greedy picks, every year's spend must be <= $700M."""
        g = grid_with({name: (3300, 0.8) for name in ("T8", "U8", "U9", "V9", "W9", "X9", "W10", "R6")})
        p = np.full(5, 0.5)
        pkg, steps = greedy(p, g, cap=700.0, max_steps=6)
        assert steps, "greedy should find at least one affordable improvement"
        assert evaluate(pkg, p, g)["spend"].max() <= 700.0 + 1e-9

    def test_audited_portfolio_within_cap(self, greedy_result, G, pooled):
        """The audited $2,500M-capped portfolio stays within the cap every year."""
        pkg, _ = greedy_result
        assert evaluate(pkg, pooled, G)["spend"].max() <= 2500.0 + 1e-9
