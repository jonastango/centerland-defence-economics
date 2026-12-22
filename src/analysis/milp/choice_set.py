"""The finite choice set the MILP optimises over.

Every placement comes from the engine's own helpers (`candidates`, `windows`, `block`, `fighter_capital_ok`), so the
siting rules are the engine's, not re-written ones:
  * AD battery 3x3, centre cell in-country (the `require` rule used by `candidates`);
  * fighter 10x10 with the Capital Airport runway in its central 4x4 (`fighter_capital_ok`);
  * tank 2x2, no mountainous or river cell, at least one in-country cell;
  * radar 7x7 centred on a mountainous cell (G['MT']);
  * hardening one region; drones one region each ($20M), factory 2027-2029, WMP start 2027-2029.

Tier 1 = exactly the menu the greedy/local search used: `candidates(G)` (top-25 AD, top-4 fighter, top-22 tank,
top-6 radar, top-45 hardening cells) and drones on the 80 highest-V*q cells bought for cash in the factory's
operational year (factory year + 2), as in `add_best_drones`.
Tier 2 = every feasible window of every type, hardening and drones on every in-country cell with V*q > 0, drones
bought in any year from the factory's operational year (cash or instalments). Zero-value cells are left out only for hardening and drones, because
there they cost money and can never reduce loss (so they cannot be part of an optimal portfolio).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .engine_bridge import E, YEARS

KINDS_WINDOWED = ("ad", "fighter", "tank", "radar")
DRONE_MODES = {
    "greedy": "bought exactly in factory year + 2, for cash (add_best_drones)",
    "after_factory": "bought in any year >= factory year + 2, cash or instalments (main tier-2 reading)",
    "engine_any": "bought in any year once a factory is ordered; protection only from factory year + 2 "
                  "(allowed by evaluate(), but buying drones before the factory can make them is doubtful)",
}


@dataclass
class Item:
    """One placeable unit: a coverage window (AD/fighter/tank/radar), a hardened cell or a drone cell."""
    kind: str
    name: str
    mask: np.ndarray            # 16x32 bool coverage (full mask, also outside the country, as the engine stores it)

    @property
    def cells(self) -> list[tuple[int, int]]:
        return [(int(r), int(c)) for r, c in zip(*np.nonzero(self.mask))]


@dataclass
class ChoiceSet:
    """Menu of items plus the allowed (year, financing) variants for each decision."""
    name: str
    items: dict[str, list[Item]]
    item_variants: list[tuple[int, bool]]          # (purchase year, instalments?) for windowed items + hardening
    factory_variants: list[tuple[int, bool]]
    wmp_variants: list[tuple[int, bool]]           # (start year, financed?)
    drone_mode: str                                # see DRONE_MODES
    diplomacy_years: list[int] = field(default_factory=lambda: list(YEARS))

    def drone_variants(self) -> list[tuple[int, bool]]:
        if self.drone_mode == "greedy":
            return [(f + 2, False) for f, _ in self.factory_variants if f + 2 <= YEARS[-1]]
        if self.drone_mode == "after_factory":
            first = min(f for f, _ in self.factory_variants) + 2
            return [(y, f) for y, f in self.item_variants if y >= first]
        return list(self.item_variants)

    def size(self) -> dict[str, int]:
        return {k: len(v) for k, v in self.items.items()}


def _vq(G: dict) -> np.ndarray:
    return G["V"] * G["Q"] * G["IN"]


def _cell_item(kind: str, r: int, c: int) -> Item:
    return Item(kind, E.cell_name(r, c), E.block(r, c, 1, 1))


def _common_variants() -> dict:
    allv = [(y, f) for y in YEARS for f in (False, True)]
    return dict(item_variants=allv,
                factory_variants=[(y, f) for y in (2027, 2028, 2029) for f in (False, True)],
                # Engine apply() always uses the case's 3 x $1,100M arrangement; the cash option ($3,000M up front)
                # is kept as a variable so the cap visibly excludes it.
                wmp_variants=[(s, f) for s in E.WMP_START_YEARS for f in (True, False)])


def tier1(G: dict) -> ChoiceSet:
    """The greedy's own candidate menu (engine `candidates`) + its drone rule."""
    items: dict[str, list[Item]] = {k: [] for k in (*KINDS_WINDOWED, "hardening", "drone")}
    for c in E.candidates(G):
        if c["kind"] in KINDS_WINDOWED:
            items[c["kind"]].append(Item(c["kind"], c["id"], c["mask"].copy()))
        elif c["kind"] == "hardening":
            items["hardening"].append(_cell_item("hardening", *c["rc"]))
    vq = _vq(G)
    order = np.dstack(np.unravel_index(np.argsort(-vq, axis=None), vq.shape))[0][:80]   # as add_best_drones
    items["drone"] = [_cell_item("drone", int(r), int(c)) for r, c in order if vq[r, c] > 0]
    v = _common_variants()
    v["item_variants"] = [(y, f) for y in YEARS for f in (False, True)]
    return ChoiceSet("tier1_greedy_menu", items, drone_mode="greedy", **v)


def tier2(G: dict, drone_mode: str = "after_factory") -> ChoiceSet:
    """Every feasible window/cell of every type."""
    IN, MT, RV = G["IN"], G["MT"], G["RV"]
    elig = ~(MT | RV)
    spec = {
        "ad": (3, 3, lambda r0, c0: IN[r0 + 1, c0 + 1]),
        "fighter": (10, 10, E.fighter_capital_ok),
        "tank": (2, 2, lambda r0, c0: elig[r0:r0 + 2, c0:c0 + 2].all() and IN[r0:r0 + 2, c0:c0 + 2].any()),
        "radar": (7, 7, lambda r0, c0: MT[r0 + 3, c0 + 3]),
    }
    items: dict[str, list[Item]] = {}
    for kind, (h, w, req) in spec.items():
        items[kind] = [Item(kind, f"{kind.upper()}{E.win_name(r0, c0, h, w)}", E.block(r0, c0, h, w))
                       for _s, r0, c0 in E.windows(G, h, w, require=req)]
    vq = _vq(G)
    cells = [(int(r), int(c)) for r, c in zip(*np.nonzero(vq > 0))]
    items["hardening"] = [_cell_item("hardening", r, c) for r, c in cells]
    items["drone"] = [_cell_item("drone", r, c) for r, c in cells]
    name = "tier2_all_windows" + ("" if drone_mode == "after_factory" else f"_{drone_mode}")
    return ChoiceSet(name, items, drone_mode=drone_mode, **_common_variants())


def tier2_early_drones(G: dict) -> ChoiceSet:
    """Tier 2 with the engine-permissive drone timing (sensitivity variant)."""
    return tier2(G, drone_mode="engine_any")
