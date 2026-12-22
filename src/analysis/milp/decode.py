"""Translate between MILP binaries and the engine's `pkg` dict (the format `evaluate()` consumes)."""
from __future__ import annotations

import numpy as np

from .choice_set import KINDS_WINDOWED, ChoiceSet
from .engine_bridge import E
from .model import MilpModel

Assignment = dict  # {"b": {(kind, j, y, f)}, "fac": (y, f) | None, "wmp": (s, f) | None, "dip": set[int]}


def assignment_from_solution(m: MilpModel) -> Assignment:
    """Read the 0/1 decisions of a solved model."""
    on = lambda v: v.varValue is not None and v.varValue > 0.5   # noqa: E731
    return dict(b={k for k, v in m.b.items() if on(v)},
                fac=next((k for k, v in m.fac.items() if on(v)), None),
                wmp=next((k for k, v in m.wmp.items() if on(v)), None),
                dip={y for y, v in m.dip.items() if on(v)})


def pkg_from_assignment(a: Assignment, cs: ChoiceSet) -> dict:
    """Engine package for an assignment. Every drone is its own entry (n=1), as `add_best_drones` builds them."""
    pkg: dict = {"financed": False, "diplomacy": set(a["dip"])}
    for (k, j, y, f) in sorted(a["b"], key=lambda z: (z[0], z[2], z[1], z[3])):
        it = cs.items[k][j]
        if k in ("ad", "fighter", "drone"):
            pkg.setdefault("aerial", []).append(dict(kind=k, mask=it.mask.copy(), year=y, fin=f, id=it.name))
        elif k in ("tank", "radar"):
            pkg.setdefault(k, []).append(dict(mask=it.mask.copy(), year=y, fin=f, id=it.name))
        elif k == "hardening":
            (r, c), = it.cells
            pkg.setdefault("hardening", []).append((r, c, y, f))
    if a["fac"] is not None:
        pkg["factory"] = dict(year=a["fac"][0], fin=a["fac"][1])
    if a["wmp"] is not None:
        pkg["wmp"] = dict(start=a["wmp"][0], financed=a["wmp"][1])
    return pkg


def merge_drones(pkg: dict) -> dict:
    """Same package with all drones bought in the same year and financing merged into one entry carrying n units
    (the representation `optimise_stage4.build` uses). Used as an independent second encoding for cross-checks."""
    out = dict(pkg)
    groups: dict[tuple[int, bool], np.ndarray] = {}
    rest = []
    for a in pkg.get("aerial", []):
        if a["kind"] == "drone":
            key = (a["year"], bool(a.get("fin", False)))
            groups[key] = groups.get(key, np.zeros((16, 32), bool)) | a["mask"]
        else:
            rest.append(a)
    rest += [dict(kind="drone", mask=mk, year=y, fin=f, n=int(mk.sum()), id="DRONES") for (y, f), mk in groups.items()]
    out["aerial"] = rest
    return out


def _find(cs: ChoiceSet, kind: str, mask: np.ndarray) -> int:
    for j, it in enumerate(cs.items[kind]):
        if np.array_equal(it.mask, mask):
            return j
    raise KeyError(f"{kind} placement not in choice set {cs.name}")


def assignment_from_pkg(pkg: dict, cs: ChoiceSet) -> Assignment:
    """Inverse of `pkg_from_assignment`; raises KeyError if the package uses something outside the choice set."""
    b = set()
    for a in pkg.get("aerial", []):
        fin = bool(a.get("fin", pkg.get("financed", False)))
        if a["kind"] == "drone":
            cells = list(zip(*np.nonzero(a["mask"])))
            if len(cells) != a.get("n", 1):
                raise ValueError("drone entry: mask size differs from n")
            for r, c in cells:
                b.add(("drone", _find(cs, "drone", E.block(int(r), int(c), 1, 1)), a["year"], fin))
        else:
            b.add((a["kind"], _find(cs, a["kind"], a["mask"]), a["year"], fin))
    for k in ("tank", "radar"):
        for x in pkg.get(k, []):
            b.add((k, _find(cs, k, x["mask"]), x["year"], bool(x.get("fin", pkg.get("financed", False)))))
    for h in pkg.get("hardening", []):
        fin = bool(h[3]) if len(h) > 3 else bool(pkg.get("financed", False))
        b.add(("hardening", _find(cs, "hardening", E.block(h[0], h[1], 1, 1)), h[2], fin))
    fac = pkg.get("factory")
    w = pkg.get("wmp")
    return dict(b=b, fac=(fac["year"], bool(fac.get("fin", pkg.get("financed", False)))) if fac else None,
                wmp=(w["start"], bool(w.get("financed", True))) if w else None,
                dip=set(pkg.get("diplomacy", set())))


def in_model(a: Assignment, m: MilpModel) -> list[str]:
    """Return the decisions of `a` that have no variable in model `m` (empty list = representable)."""
    miss = [str(k) for k in a["b"] if k not in m.b]
    if a["fac"] is not None and a["fac"] not in m.fac:
        miss.append(f"factory {a['fac']}")
    if a["wmp"] is not None and a["wmp"] not in m.wmp:
        miss.append(f"wmp {a['wmp']}")
    miss += [f"dip {y}" for y in a["dip"] if y not in m.dip]
    return miss


def describe(pkg: dict) -> list[dict]:
    """Human-readable rows (one per decision) for CSV output."""
    rows = []
    for a in pkg.get("aerial", []):
        cells = list(zip(*np.nonzero(a["mask"])))
        (r0, c0), (r1, c1) = cells[0], cells[-1]
        where = E.cell_name(r0, c0) if a["kind"] == "drone" else f"{E.cell_name(r0, c0)}:{E.cell_name(r1, c1)}"
        rows.append(dict(kind=a["kind"], where=where, year=a["year"], financing="instalments" if a.get("fin") else "cash"))
    for k in ("tank", "radar"):
        for x in pkg.get(k, []):
            cells = list(zip(*np.nonzero(x["mask"])))
            rows.append(dict(kind=k, where=f"{E.cell_name(*cells[0])}:{E.cell_name(*cells[-1])}", year=x["year"],
                             financing="instalments" if x.get("fin") else "cash"))
    for h in pkg.get("hardening", []):
        rows.append(dict(kind="hardening", where=E.cell_name(h[0], h[1]), year=h[2],
                         financing="instalments" if (len(h) > 3 and h[3]) else "cash"))
    if pkg.get("factory"):
        f = pkg["factory"]
        rows.append(dict(kind="factory", where="(site S3:S4)", year=f["year"], financing="instalments" if f.get("fin") else "cash"))
    if pkg.get("wmp"):
        w = pkg["wmp"]
        rows.append(dict(kind="wmp", where="Western Mountain Pass", year=w["start"],
                         financing="3 x $1,100M" if w.get("financed", True) else "cash"))
    for y in sorted(pkg.get("diplomacy", set())):
        rows.append(dict(kind="diplomacy", where="-", year=y, financing="annual"))
    return rows


def feasibility_report(pkg: dict, p, G, cap: float) -> dict:
    """Every engine rule a package must satisfy, checked with engine functions only."""
    ev = E.evaluate(pkg, p, G)
    fighters = [a for a in pkg.get("aerial", []) if a["kind"] == "fighter"]
    def origin(mask):
        r, c = np.nonzero(mask); return int(r.min()), int(c.min())
    tank_ok = all(not ((x["mask"] & (G["MT"] | G["RV"])).any()) for x in pkg.get("tank", []))
    radar_ok = all(G["MT"][origin(x["mask"])[0] + 3, origin(x["mask"])[1] + 3] and x["mask"].sum() == 49 for x in pkg.get("radar", []))
    fac = pkg.get("factory")
    drones = [a for a in pkg.get("aerial", []) if a["kind"] == "drone"]
    w = pkg.get("wmp")
    return dict(
        no_identical_overlap=not E.identical_overlap(pkg),
        cap_holds=bool((ev["spend"] <= cap + 1e-9).all()),
        no_post_2031=ev["post2031"] == 0,
        fighter_capital_airport=all(f["mask"].sum() == 100 and E.fighter_capital_ok(*origin(f["mask"])) for f in fighters),
        tank_not_mountain_or_river=tank_ok,
        radar_on_mountain=radar_ok,
        ad_centre_in_country=all(a["mask"].sum() == 9 and G["IN"][origin(a["mask"])[0] + 1, origin(a["mask"])[1] + 1]
                                 for a in pkg.get("aerial", []) if a["kind"] == "ad"),
        drones_have_factory=(not drones) or fac is not None,
        drones_bought_once_factory_operational=(not drones) or (fac is not None and all(a["year"] >= fac["year"] + 2 for a in drones)),
        factory_year_2027_2029=(fac is None) or fac["year"] in (2027, 2028, 2029),
        wmp_start_2027_2029=(w is None) or w["start"] in E.WMP_START_YEARS,
        one_drone_per_cell=all(a["mask"].sum() == a.get("n", 1) for a in drones),
    )
