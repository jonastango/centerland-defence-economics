"""Feasibility checks for the selected (pooled, $2.5B cap) package: drone-factory site (p.27), fighter runway
placement (p.23/25), radar site (p.26) robustness to the marginal H12 contour, overlap rule (p.32), annual cap."""
import sys, pathlib, json; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, pandas as pd
from optimise_stage4 import *
res = json.load(open(OUT / "optimisation_results_PROVISIONAL.json"))
g = res["genes"][POOLED]; genes = [tuple(x) for x in g["genes"]]; drones = [parse(d) for d in g["drones"]]
SEL = build(genes, drones); p = ALLP[POOLED]; base = evaluate(SEL, p, G)
A = pd.read_csv(pathlib.Path(__file__).resolve().parent.parent / "stage3" / "EWC26_Stage3_Atlas_512_v3.csv").set_index("Region"); out = {}
# drone factory: two adjacent non-mountainous, non-river in-country regions within 8 non-diagonal steps of an airport/airstrip region
air = [parse(r) for r in ["T3", "U3", "U9", "V9", "W9"]]
ok = ~(G["MT"] | G["RV"]) & G["IN"]; sites = []
for a in air: ok[a] = False            # do not site the factory on an existing runway region
for r in range(16):
    for c in range(31):
        for (r2, c2) in ((r, c + 1), (r + 1, c)):
            if r2 < 16 and c2 < 32 and ok[r, c] and ok[r2, c2]:
                d = min(min(abs(r - a[0]) + abs(c - a[1]), abs(r2 - a[0]) + abs(c2 - a[1])) for a in air)
                if d <= 8: sites.append((d, cell_name(r, c), cell_name(r2, c2)))
sites.sort(); out["drone_factory_feasible_sites"] = len(sites); out["drone_factory_example_site"] = f"{sites[0][1]}+{sites[0][2]} (distance {sites[0][0]} steps)" if sites else None
# fighter runway in central 4x4
fj = [x for x in genes if x[0].startswith("FJ")][0]; r0, c0 = parse(fj[0][2:].split(":")[0])
cen = {cell_name(r, c) for r in range(r0 + 3, r0 + 7) for c in range(c0 + 3, c0 + 7)}
out["fighter_runway_U9_V9_W9_in_central_4x4"] = {"U9", "V9", "W9"} <= cen; out["fighter_central_4x4"] = sorted(cen)
# radar site
rd = [x for x in genes if x[0].startswith("RD")][0]; site = CAND[rd[0]]["label"].split("site ")[1].rstrip(")")
out["radar_site"] = site; out["radar_site_contour_status"] = A.loc[site, "Contour classification status"]; out["radar_site_contour_evidence"] = A.loc[site, "Contour evidence"][:60]
alts = []
for cid, c in CAND.items():
    if c["kind"] != "radar" or cid == rd[0]: continue
    s2 = c["label"].split("site ")[1].rstrip(")")
    if A.loc[s2, "Contour classification status"] != "Source-confirmed": continue
    g2 = [(cid, rd[1], rd[2]) if x[0] == rd[0] else x for x in genes]; pk = build(g2, drones)
    if identical_overlap(pk): continue
    e = evaluate(pk, p, G)
    if e["spend"].max() <= 2500 + 1e-9: alts.append((e["total_cost"], c["label"]))
alts.sort()
no_radar = evaluate(build([x for x in genes if x[0] != rd[0]], drones), p, G)
out["radar_alternative_source_confirmed_site"] = alts[0][1] if alts else None
out["radar_relocation_cost_change_$M"] = round(alts[0][0] - base["total_cost"], 1) if alts else None
out["no_radar_cost_change_$M"] = round(no_radar["total_cost"] - base["total_cost"], 1)
out["identical_overlap"] = identical_overlap(SEL)
out["max_annual_spend_$M"] = float(base["spend"].max()); out["cap_respected"] = bool(base["spend"].max() <= 2500 + 1e-9)
out["tanks_cover_no_mountain_or_river"] = all(not ((t["mask"] & (G["MT"] | G["RV"])).any()) for t in SEL.get("tank", []))
json.dump(out, open(OUT / "25_feasibility_checks.json", "w"), indent=1, default=str); print(json.dumps(out, indent=1, default=str))
