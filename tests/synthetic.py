"""Tiny hand-checkable grids for case-rule unit tests.

Every helper builds a 16 x 32 grid in the engine's format (dict with V, Q, MT, RV, IN) where only a handful of
cells are in the country, so each expected value can be worked out by hand in the test itself.
"""
from __future__ import annotations

import numpy as np

from ewc26_stage4 import COLS, NY, block, parse

ONES = np.ones(NY)          # p_t = 1 every year: expected loss equals exposure, easy to check by hand
ZEROS = np.zeros(NY)        # p_t = 0: isolates the cash side


def empty_grid() -> dict:
    """A grid with no in-country cells."""
    return dict(V=np.zeros((16, 32)), Q=np.zeros((16, 32)), MT=np.zeros((16, 32), bool),
                RV=np.zeros((16, 32), bool), IN=np.zeros((16, 32), bool))


def grid_with(cells: dict[str, tuple[float, float]], mountain: tuple[str, ...] = (), river: tuple[str, ...] = ()) -> dict:
    """Grid whose in-country cells are ``{region: (value $M, damage probability as a decimal)}``."""
    g = empty_grid()
    for name, (v, q) in cells.items():
        r, c = parse(name)
        g["V"][r, c], g["Q"][r, c], g["IN"][r, c] = v, q, True
    for name in mountain:
        g["MT"][parse(name)] = True
    for name in river:
        g["RV"][parse(name)] = True
    return g


def cell_mask(name: str) -> np.ndarray:
    """Coverage mask of exactly one region."""
    r, c = parse(name)
    return block(r, c, 1, 1)


def square_mask(top_left: str, size: int) -> np.ndarray:
    """size x size coverage mask whose top-left region is ``top_left``."""
    r, c = parse(top_left)
    return block(r, c, size, size)


def name(r: int, c: int) -> str:
    return f"{COLS[c]}{r + 1}"
