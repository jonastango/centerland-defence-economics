"""Defence-healthcare trade-off: exact (MILP) efficient frontier of total risk-adjusted cost against the healthcare money
redirected to defence, its marginal value (shadow price), and an optional valuation of healthcare money (extension).

Reuses the Workstream A model builder unchanged: `analysis.milp.model.build_model(cs, p, G, cap=1500 + H)` (the
builder already takes the annual cap as a parameter, default 2500, so nothing in `analysis.milp` is modified).

Modules:
  core          model per healthcare limit H, valuation term, warm-start repair, decoding + engine validation
  run_tradeoff  command-line entry point that writes results/healthcare_tradeoff/
"""
