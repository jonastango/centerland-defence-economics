"""
EWC26 Centerland — reproducible five-year economic/fiscal model.
Scope: scenario comparison and public-finance accounting.
No regional expected-loss output is produced until the 512-cell atlas is verified.
"""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
FORECASTS = pd.read_csv(ROOT / "annual_war_forecasts.csv")
CATALOGUE = pd.read_csv(ROOT / "catalogue_financial_inputs.csv")
YEARS = list(range(2027, 2032))
ANNUAL_DEFENCE_BUDGET_M = 1500.0
ANNUAL_HEALTHCARE_ALLOCATION_M = 1000.0
OIL_CONTRACT_REVENUE_M = 350.0
OIL_CONTRACT_YEARS = YEARS

def validate_inputs():
    assert len(FORECASTS) == 25
    assert FORECASTS.groupby("stakeholder").size().eq(5).all()
    assert FORECASTS.groupby("year").size().eq(5).all()
    assert not FORECASTS.duplicated(["stakeholder", "year"]).any()
    assert FORECASTS["war_probability_pct"].between(0, 100).all()
    assert len(CATALOGUE) == 10 and CATALOGUE["asset"].is_unique
    return True

def forecast_matrix():
    return FORECASTS.pivot(index="year", columns="stakeholder",
                           values="war_probability_pct").sort_index()

def diplomacy_adjustment(probability_pct, implemented):
    return probability_pct * (0.85 if implemented else 1.0)

def purchase_payments(purchase_cost_m, purchase_year, instalments=False):
    """Case p.32: cash or equal payments to 2031; instalments add one 10% fee."""
    if purchase_year not in YEARS:
        raise ValueError("purchase_year must be 2027–2031")
    if not instalments:
        return {purchase_year: float(purchase_cost_m)}
    n = 2031 - purchase_year + 1
    annual = purchase_cost_m * 1.10 / n
    return {y: annual for y in range(purchase_year, 2032)}

def operating_payments(annual_cost_m, purchase_year):
    return {y: float(annual_cost_m) for y in range(purchase_year, 2032)}

def project_cashflow(purchase_cost_m, annual_operating_cost_m,
                     purchase_year, instalments=False):
    out = {y: 0.0 for y in YEARS}
    for y, amount in purchase_payments(purchase_cost_m, purchase_year, instalments).items():
        out[y] += amount
    for y, amount in operating_payments(annual_operating_cost_m, purchase_year).items():
        out[y] += amount
    return out

def diplomacy_cashflow(implemented_years):
    return {y: (1000.0 if y in implemented_years else 0.0) for y in YEARS}

def forecast_scenarios():
    """Keep the five stakeholder paths distinct; do not average them implicitly."""
    rows = []
    for _, r in FORECASTS.iterrows():
        rows.append({
            "year": int(r.year), "stakeholder": r.stakeholder,
            "baseline_probability_pct": float(r.war_probability_pct),
            "with_diplomacy_probability_pct": diplomacy_adjustment(
                float(r.war_probability_pct), True)
        })
    return pd.DataFrame(rows)

def five_year_fiscal_summary(projects, diplomacy_years=()):
    """
    projects: list of dicts with keys purchase_cost_m, annual_operating_cost_m,
    purchase_year and optional instalments. This is financial accounting only.
    """
    cash = {y: 0.0 for y in YEARS}
    for p in projects:
        stream = project_cashflow(
            p["purchase_cost_m"], p.get("annual_operating_cost_m", 0),
            p["purchase_year"], p.get("instalments", False))
        for y, v in stream.items():
            cash[y] += v
    dip = diplomacy_cashflow(set(diplomacy_years))
    rows = []
    for y in YEARS:
        total = cash[y] + dip[y]
        rows.append({
            "year": y,
            "project_cash_cost_m": cash[y],
            "diplomacy_cost_m": dip[y],
            "total_incremental_cost_m": total,
            "annual_defence_budget_m": ANNUAL_DEFENCE_BUDGET_M,
            "gap_vs_defence_budget_m": max(0.0, total-ANNUAL_DEFENCE_BUDGET_M),
            "headroom_vs_defence_budget_m": max(0.0, ANNUAL_DEFENCE_BUDGET_M-total)
        })
    return pd.DataFrame(rows)

def oil_revenue_cashflow(reopened):
    """Case p.32: additional $350M annual revenue for five years if reopened."""
    return {y: (OIL_CONTRACT_REVENUE_M if reopened else 0.0) for y in YEARS}

def budget_capacity(healthcare_redirect_m=0.0):
    """Show fiscal capacity and healthcare opportunity cost separately."""
    if not 0 <= healthcare_redirect_m <= ANNUAL_HEALTHCARE_ALLOCATION_M:
        raise ValueError("Healthcare redirection must be between $0M and $1,000M.")
    return {
        "defence_budget_m": ANNUAL_DEFENCE_BUDGET_M,
        "healthcare_redirect_m": float(healthcare_redirect_m),
        "available_funding_m": ANNUAL_DEFENCE_BUDGET_M + float(healthcare_redirect_m),
        "healthcare_allocation_remaining_m": ANNUAL_HEALTHCARE_ALLOCATION_M - float(healthcare_redirect_m),
        "healthcare_opportunity_cost_m": float(healthcare_redirect_m)
    }

def fiscal_scenario_table(projects=(), diplomacy_years=(), oil_reopened=False,
                          healthcare_redirect_m=0.0):
    """Annual cashflow view; excludes unquantified environmental/political externalities."""
    costs = five_year_fiscal_summary(list(projects), diplomacy_years)
    oil = oil_revenue_cashflow(oil_reopened)
    cap = budget_capacity(healthcare_redirect_m)
    costs["oil_revenue_m"] = costs["year"].map(oil)
    costs["net_incremental_cash_cost_m"] = (
        costs["total_incremental_cost_m"] - costs["oil_revenue_m"])
    costs["available_funding_m"] = cap["available_funding_m"]
    costs["funding_gap_after_oil_m"] = (
        costs["net_incremental_cash_cost_m"] - costs["available_funding_m"]).clip(lower=0)
    costs["healthcare_opportunity_cost_m"] = cap["healthcare_opportunity_cost_m"]
    return costs

def baseline_expected_loss(probability_pct, atlas):
    required = {"economic_value_m", "damage_probability_if_war_pct", "verification"}
    if not required.issubset(atlas.columns):
        raise ValueError(f"Atlas missing columns: {required - set(atlas.columns)}")
    if len(atlas) != 512 or not atlas["verification"].eq("Verified").all():
        raise ValueError("Expected-loss calculation blocked: all 512 atlas cells must be verified.")
    exposure = (atlas.economic_value_m *
                atlas.damage_probability_if_war_pct / 100).sum()
    return probability_pct / 100 * exposure

if __name__ == "__main__":
    validate_inputs()
    print("VALIDATION PASS: 25 forecasts; 10 catalogue records.")
    print("\nForecasts by stakeholder (%):")
    print(forecast_matrix().to_string())
    print("\nAnnual probability comparison with diplomacy (%):")
    print(forecast_scenarios().to_string(index=False))
    # Illustrative arithmetic checks against case p.31–32; not a recommendation.
    assert abs(project_cashflow(400, 50, 2027, False)[2027] - 450) < 1e-9
    assert abs(sum(project_cashflow(400, 50, 2027, False).values()) - 650) < 1e-9
    assert abs(project_cashflow(400, 0, 2027, True)[2027] - 88) < 1e-9
    assert abs(project_cashflow(400, 0, 2030, True)[2030] - 220) < 1e-9
    assert abs(diplomacy_adjustment(20, True) - 17) < 1e-9
    print("\nCASE RULE TESTS PASS: purchase/operating costs, instalments and diplomacy.")
    print("Regional expected loss remains gated pending verified Regional Atlas.")
