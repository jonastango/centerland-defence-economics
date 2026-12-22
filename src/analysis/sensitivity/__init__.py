"""Workstream D: global sensitivity analysis of the Centerland defence-portfolio result.

Modules
-------
model_access  imports the audited engine (never modified) and builds the shared context
wrapper       `evaluate_params`: re-computes `evaluate()` losses with case parameters exposed
fast          vectorised fixed-portfolio evaluator for Sobol sampling
tornado       one-at-a-time +/-20% sensitivity (fixed portfolio and re-optimised)
sobol         variance-based global sensitivity (SALib)
discounting   present-value sensitivity and re-optimisation at 0 / 3.5 / 7 %
breakeven     structural break-even values
plots         tornado / Sobol / discount charts
run_sensitivity  one-command driver writing results/sensitivity/
"""
