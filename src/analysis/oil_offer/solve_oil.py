"""Oil-offer sensitivity: Northland revenue ($350M/yr) raises the annual defence cash cap 2,500 -> 2,850."""
import sys, json, os; from pathlib import Path; R=str(Path(__file__).resolve().parents[3]); sys.path[:0]=[R+'/src', R+'/src/model', R+'/src/analysis', R]
OUT=R+'/results/oil_offer/'; os.makedirs(OUT, exist_ok=True)
from ewc26_stage4 import load_grid, forecast_paths
from analysis.milp import choice_set as CS
from analysis.healthcare_tradeoff import core
core.cap_for = lambda H: 1500.0 + H   # oil case: allow H beyond the healthcare limit (1000 healthcare + 350 oil)
G=load_grid(); p=forecast_paths()[1]['Pooled mean (equal weights)']
cs=CS.tier2(G); warm=[('recommended', core.recommended_assignment(cs,G))]
r=core.solve_point('oil_cap2850', cs, p, G, H=1350.0, v=1.0, warm_candidates=warm, time_limit=1200, tier='tier2', log_path=OUT+'highs.log')
rows=core.composition_rows(r.assignment, cs); rows.to_csv(OUT+'oil_portfolio.csv', index=False)
out=dict(cap=r.cap, engine=r.engine, solver={k:v for k,v in r.solver.items() if isinstance(v,(int,float,str,type(None)))}, feasibility=r.feasibility, milp_minus_engine=r.milp_minus_engine, counts=core.kind_counts(rows))
json.dump(out, open(OUT+'result.json','w'), indent=1, default=str); print(json.dumps(out, indent=1, default=str)[:1500])
