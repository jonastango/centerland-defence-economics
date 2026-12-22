"""Workstream A: exact optimisation of the Centerland portfolio as a mixed-integer linear program (MILP).

Modules:
  engine_bridge  imports the audited engine (src/model/ewc26_stage4.py) without modifying it
  choice_set     the finite menu of placements / years / financing the MILP chooses from (tier 1, tier 2)
  model          builds the PuLP model (state-indicator linearisation of evaluate())
  decode         MILP solution <-> engine `pkg` dict
  solve          solver runner (HiGHS through PuLP), fixed-portfolio evaluation
  run_milp       command-line entry point that writes results/milp/
"""
