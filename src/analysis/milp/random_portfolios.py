"""Random feasible portfolios (engine rules + annual cap) for checking that the MILP agrees with `evaluate()`."""
from __future__ import annotations

import numpy as np

from .choice_set import ChoiceSet
from .decode import Assignment, pkg_from_assignment
from .engine_bridge import E, YEARS


def _spend_ok(a: Assignment, cs: ChoiceSet, p, G, cap: float) -> bool:
    pkg = pkg_from_assignment(a, cs)
    ev = E.evaluate(pkg, p, G)
    return bool((ev["spend"] <= cap + 1e-9).all()) and ev["post2031"] == 0 and not E.identical_overlap(pkg)


def random_assignment(rng: np.random.Generator, cs: ChoiceSet, p, G, cap: float) -> Assignment:
    """Build a portfolio by proposing random decisions in random order and keeping each one only if the package
    still satisfies non-overlap and the annual cap. Always returns a feasible assignment."""
    a: Assignment = dict(b=set(), fac=None, wmp=None, dip=set())
    occupied = {k: np.zeros((16, 32), bool) for k in cs.items}
    proposals: list[tuple] = []
    proposals += [("dip", y) for y in YEARS if rng.random() < 0.35]
    if rng.random() < 0.3:
        proposals.append(("wmp", cs.wmp_variants[rng.integers(len(cs.wmp_variants))]))
    if rng.random() < 0.6:
        proposals.append(("fac", cs.factory_variants[rng.integers(len(cs.factory_variants))]))
    counts = {"ad": rng.integers(0, 5), "fighter": rng.integers(0, 2), "tank": rng.integers(0, 8),
              "radar": rng.integers(0, 3), "hardening": rng.integers(0, 6), "drone": rng.integers(0, 40)}
    for k, n in counts.items():
        variants = cs.drone_variants() if k == "drone" else cs.item_variants
        for _ in range(int(n)):
            j = int(rng.integers(len(cs.items[k])))
            proposals.append((k, (j, *variants[rng.integers(len(variants))])))
    order = rng.permutation(len(proposals))
    # factory first so drones can attach to it
    order = sorted(order, key=lambda i: proposals[i][0] != "fac")
    for i in order:
        kind, val = proposals[i]
        trial = dict(b=set(a["b"]), fac=a["fac"], wmp=a["wmp"], dip=set(a["dip"]))
        if kind == "dip":
            trial["dip"].add(val)
        elif kind in ("wmp", "fac"):
            trial[kind] = val
        else:
            j, y, f = val
            mask = cs.items[kind][j].mask
            if (occupied[kind] & mask).any():
                continue
            if kind == "drone":
                if a["fac"] is None:
                    continue
                if cs.drone_mode == "greedy" and y != a["fac"][0] + 2:
                    continue
                if cs.drone_mode == "after_factory" and y < a["fac"][0] + 2:
                    continue
            trial["b"].add((kind, j, y, f))
        if _spend_ok(trial, cs, p, G, cap):
            a = trial
            if kind not in ("dip", "wmp", "fac"):
                occupied[kind] |= cs.items[kind][val[0]].mask
    return a
