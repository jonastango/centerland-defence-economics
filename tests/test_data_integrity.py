"""Data-integrity tests: the audited inputs are exactly what the analysis was built on.

These read the CSV files directly with pandas (not through the engine), so they are independent of
``evaluate()``. Hashes pin files that must never change: if one of these fails, a protected input was edited.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
ATLAS_RAW = ROOT / "data" / "atlas" / "atlas_v5_512.csv"
ATLAS_MODEL = ROOT / "data" / "model_inputs" / "ewc26_atlas_APPROVED_v5_model_input.csv"
VC = "Value used in provisional exposure ($M)"

COLS = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T",
        "U", "V", "W", "X", "Y", "Z", "AA", "AB", "AC", "AD", "AE", "AF"]
ALL_IDS = {f"{c}{i}" for c in COLS for i in range(1, 17)}

# Case p.18: conditional damage probability by threat zone (%).
THREAT_PCT = {"Very Low": 10, "Low": 15, "Medium": 25, "High": 40, "Very High": 80}
# Case p.15: region value by land type ($M).
LAND_VALUE = {"Capital": 3300, "Industrial area": 2300, "Bridge": 2100, "City": 1600, "Reservoir": 1600,
              "Airport": 1200, "Rural area": 200, "Forest": 100, "Mountain": 50, "River": 0}

# SHA-256 of protected files, recorded on 22 Dec 2026 (Stage 11, commit d7ec2d8).
GATE_MODEL_SHA = "3da064f8647f2f899a3c63b02ae12a1ef6291f3a4969ecbd1c134f94dbe99168"
HISTORY_SHA = {
    "data/atlas/history/atlas_v3_512.csv": "855998638257e4b9ffa69627893bd23a1629e8e428f00a64cc0d3f179147f068",
    "data/atlas/history/atlas_v3_model_input.csv": "b89cbe3f19d28c7cfbd79fe34a93e4fded8cda17bb640112460fd155776f3a77",
    "data/atlas/history/atlas_v4_512.csv": "0cb28d8196142695ab2dbd57936cbae01e1b470d5d18ac6992e25f4b6f9d1557",
}
V5_SHA = {
    "data/atlas/atlas_v5_512.csv": "2ec874701787b918e1b6a03e35a3721885badbf002a3951fa648fd7574fad008",
    "data/model_inputs/ewc26_atlas_APPROVED_v5_model_input.csv": "592c4de79371c108eaf0fa4044e4d73d419ff21f510abfe0fc20bdd91b9b7ea3",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module", params=[ATLAS_RAW, ATLAS_MODEL], ids=["atlas_v5_512", "APPROVED_v5_model_input"])
def atlas(request) -> pd.DataFrame:
    return pd.read_csv(request.param)


def inside(a: pd.DataFrame) -> pd.DataFrame:
    return a[a["FINAL Country inclusion"].isin(["Inside", "Partial"])]


def threat_pct_column(a: pd.DataFrame) -> str:
    return "damage_probability_if_war_pct" if "damage_probability_if_war_pct" in a else "FINAL Damage probability if war (%)"


# ------------------------------------------------------------------ atlas v5
def test_512_unique_regions_covering_the_grid(atlas):
    """Case grid: 32 columns (A-AF) x 16 rows = 512 regions, each exactly once."""
    assert len(atlas) == 512 and atlas.Region.is_unique and set(atlas.Region) == ALL_IDS


def test_333_inside_or_partial(atlas):
    """Atlas v5: 242 Inside + 91 Partial = 333 in-country regions; the rest are Outside."""
    counts = atlas["FINAL Country inclusion"].value_counts().to_dict()
    assert counts == {"Inside": 242, "Partial": 91, "Outside": 179}
    assert len(inside(atlas)) == 333


def test_threat_zone_to_probability_mapping(atlas):
    """Case p.18: every in-country region's damage probability is the table value for its threat zone."""
    ip = inside(atlas)
    assert ip["FINAL Threat zone"].isin(list(THREAT_PCT)).all()
    assert (ip["FINAL Threat zone"].map(THREAT_PCT) == ip[threat_pct_column(atlas)]).all()


def test_land_type_to_value_mapping(atlas):
    """Case p.15: every in-country region with a land type carries that land type's value. Regions with no land
    type (white / unclassified by owner decision, Atlas v5) carry value 0."""
    ip = inside(atlas)
    typed = ip[ip["FINAL Land type"].notna()]
    assert typed["FINAL Land type"].isin(list(LAND_VALUE)).all()
    assert (typed["FINAL Land type"].map(LAND_VALUE) == typed[VC]).all()
    untyped = ip[ip["FINAL Land type"].isna()]
    assert set(untyped.Region) == {"A14", "I2", "Q13", "Z11", "AC12"}
    assert (untyped[VC] == 0).all()


def test_outside_cells_carry_no_value(atlas):
    """Outside regions have no land type, no value, no threat zone and no damage probability."""
    out = atlas[atlas["FINAL Country inclusion"] == "Outside"]
    for col in ("FINAL Land type", VC, "FINAL Threat zone", threat_pct_column(atlas)):
        assert out[col].isna().all(), col


def test_total_value_and_exposure(atlas):
    """Atlas v5 headline figures: total value $168,750M; conditional exposure given war sum(V x h) = $74,875M."""
    ip = inside(atlas)
    assert ip[VC].sum() == pytest.approx(168_750, abs=1e-6)
    assert (ip[VC].fillna(0) * ip[threat_pct_column(atlas)] / 100).sum() == pytest.approx(74_875, abs=1e-6)


def test_raw_atlas_and_model_input_agree():
    """The model-input copy is a column subset of the raw v5 atlas: shared columns are identical."""
    raw, mi = pd.read_csv(ATLAS_RAW), pd.read_csv(ATLAS_MODEL)
    shared = ["Region", "FINAL Country inclusion", "FINAL Land type", VC, "FINAL Threat zone",
              "FINAL Mountain contours", "Mountainous for defence", "Alternative value ($M)"]
    assert raw[shared].equals(mi[shared])
    assert (raw["FINAL Damage probability if war (%)"].fillna(-1) == mi["damage_probability_if_war_pct"].fillna(-1)).all()


def test_model_input_carries_owner_authorised_verified_status():
    """The original gate (ewc26_model.baseline_expected_loss) only runs when all 512 rows say 'Verified'; the
    APPROVED v5 model input carries that status by project-owner instruction (see engine docstring)."""
    assert pd.read_csv(ATLAS_MODEL).verification.eq("Verified").all()


# ------------------------------------------------------------------ protected files
def test_gate_model_unchanged():
    """The original verified-only gate model is byte-identical (README: SHA-256 3da064f8...)."""
    assert sha256(ROOT / "data" / "model_inputs" / "ewc26_model.py") == GATE_MODEL_SHA


@pytest.mark.parametrize("rel", sorted(HISTORY_SHA))
def test_atlas_history_present_and_unchanged(rel):
    """Atlas v3/v4 history is preserved unchanged ('nothing overwritten')."""
    path = ROOT / rel
    assert path.is_file(), f"missing history file {rel}"
    assert sha256(path) == HISTORY_SHA[rel]


@pytest.mark.parametrize("rel", sorted(V5_SHA))
def test_atlas_v5_unchanged(rel):
    """The authoritative v5 atlas and its model input are unchanged since the audit."""
    assert sha256(ROOT / rel) == V5_SHA[rel]


def test_forecasts_match_case_table():
    """Case p.12: 25 forecasts (5 stakeholders x 5 years); spot values from the case table."""
    import ewc26_model as M
    assert M.validate_inputs()
    f = M.forecast_matrix()
    assert f.loc[2027].to_dict() == {"Defence Industry Executive": 60, "Intelligence Director": 7,
                                     "Minister of Finance": 15, "The General": 25, "The Public": 5}
    assert f.loc[2031].to_dict() == {"Defence Industry Executive": 40, "Intelligence Director": 37,
                                     "Minister of Finance": 11, "The General": 10, "The Public": 2}
