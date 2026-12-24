# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Proper-motion propagation, its configuration, and its effect on contamination queries."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from photo_cat import build_neighbors_index, query_contamination_from_index
from photo_cat.astrometry import displacement_arcsec, propagate_positions
from photo_cat.load_config import load_build_config, load_query_config
from photo_cat.query_contamination_from_index import separation_arcsec


ARCSEC = 1.0 / 3600.0


@pytest.mark.unit
def test_static_rows_keep_their_exact_catalogue_position() -> None:
    """Zero or missing proper motions and missing epochs never move a source."""
    ra = np.array([10.0, 20.0, 30.0, 40.0])
    dec = np.array([-5.0, 0.0, 5.0, 89.0])
    pmra = np.array([0.0, np.nan, 100.0, 100.0])
    pmdec = np.array([0.0, 50.0, np.nan, 100.0])
    ref_epoch = np.array([2016.0, 2016.0, 2016.0, np.nan])

    moved_ra, moved_dec = propagate_positions(ra, dec, pmra, pmdec, ref_epoch, 2030.0)

    assert np.array_equal(moved_ra, ra)
    assert np.array_equal(moved_dec, dec)
    assert np.array_equal(displacement_arcsec(pmra, pmdec, ref_epoch, 2030.0), [0.0, 0.0, 0.0, 0.0])


@pytest.mark.unit
def test_propagation_follows_the_proper_motion_direction_and_size() -> None:
    """pmra includes cos(dec): 1000 mas/yr for 10 yr at Dec 60 moves 10 arcsec, i.e. 20 arcsec of RA."""
    moved_ra, moved_dec = propagate_positions(
        np.array([10.0, 10.0]),
        np.array([0.0, 60.0]),
        np.array([0.0, 1000.0]),
        np.array([1000.0, 0.0]),
        np.array([2016.0, 2016.0]),
        2026.0,
    )

    assert moved_dec[0] / ARCSEC == pytest.approx(10.0, rel=1e-9)
    assert moved_ra[0] == pytest.approx(10.0, abs=1e-12)
    assert (moved_ra[1] - 10.0) / ARCSEC == pytest.approx(20.0, rel=1e-6)
    assert moved_dec[1] == pytest.approx(60.0, abs=1e-6)


@pytest.mark.unit
def test_propagation_crosses_the_celestial_pole() -> None:
    """A source 0.36 arcsec from the pole moving north 1 arcsec ends on the far side of it."""
    moved_ra, moved_dec = propagate_positions(
        np.array([45.0]),
        np.array([90.0 - 0.36 * ARCSEC]),
        np.array([0.0]),
        np.array([1000.0]),
        np.array([2016.0]),
        2017.0,
    )

    assert moved_ra[0] == pytest.approx(225.0, abs=1e-6)
    assert (90.0 - moved_dec[0]) / ARCSEC == pytest.approx(0.64, rel=1e-6)


@pytest.mark.unit
def test_displacement_bound_matches_the_angle_travelled() -> None:
    """The search margin relies on the displacement never underestimating the real motion."""
    rng = np.random.default_rng(7)
    count = 500
    ra = rng.uniform(0.0, 360.0, count)
    dec = np.rad2deg(np.arcsin(rng.uniform(-1.0, 1.0, count)))
    pmra = rng.normal(0.0, 3000.0, count)
    pmdec = rng.normal(0.0, 3000.0, count)
    ref_epoch = rng.choice([1991.25, 2000.0, 2015.5, 2016.0], count)

    moved_ra, moved_dec = propagate_positions(ra, dec, pmra, pmdec, ref_epoch, 2031.0)
    travelled = separation_arcsec(ra, dec, moved_ra, moved_dec)
    bound = displacement_arcsec(pmra, pmdec, ref_epoch, 2031.0)

    assert np.all(travelled <= bound + 1e-6)
    # Straight-line motion covers atan(mu * dt), short of mu * dt by about (mu * dt)^2 / 3.
    np.testing.assert_allclose(travelled, bound, rtol=1e-5)


def _build_section(astrometry: object) -> dict:
    return {
        "io": {
            "input_catalog": "catalog.csv",
            "out_dir": "output",
            "columns": {"source_id": "source_id", "ra": "ra", "dec": "dec", "phot_g_mean_mag": "phot_g_mean_mag"},
            "astrometry_columns": astrometry,
        },
        "settings": {},
    }


@pytest.mark.unit
def test_astrometry_columns_need_pmra_pmdec_and_an_epoch(tmp_path: Path) -> None:
    """ref_epoch is a column or one Julian year; it is never guessed."""
    parsed = load_build_config(_build_section({"pmra": "pmra", "pmdec": "pmdec", "ref_epoch": 2016}), tmp_path)
    assert parsed.astrometry_columns == {"pmra": "pmra", "pmdec": "pmdec", "ref_epoch": "2016.0"}
    assert load_build_config(_build_section(None), tmp_path).astrometry_columns == {}

    with pytest.raises(ValueError, match="missing: ref_epoch"):
        load_build_config(_build_section({"pmra": "pmra", "pmdec": "pmdec"}), tmp_path)
    with pytest.raises(ValueError, match="unknown keys: parallax"):
        load_build_config(_build_section({"pmra": "a", "pmdec": "b", "ref_epoch": "c", "parallax": "d"}), tmp_path)
    with pytest.raises(ValueError, match="MJD"):
        load_build_config(_build_section({"pmra": "a", "pmdec": "b", "ref_epoch": 57388.0}), tmp_path)


@pytest.mark.unit
def test_query_epoch_settings_are_optional_and_validated(tmp_path: Path) -> None:
    """Without epoch settings nothing moves; MJD values are rejected instead of misread."""
    section = {
        "io": {"INDEX_DIR": "output", "TARGETS_INPUT": "targets.csv"},
        "settings": {},
    }
    plain = load_query_config(section, tmp_path)
    assert plain.observation_epoch is None and plain.target_epoch_column is None
    assert not plain.uses_proper_motions

    section["settings"]["observation_epoch"] = "2029.5"
    section["io"]["target_epoch_column"] = "obs_epoch"
    epoch = load_query_config(section, tmp_path)
    assert epoch.observation_epoch == 2029.5
    assert epoch.target_epoch_column == "obs_epoch"
    assert epoch.uses_proper_motions

    section["settings"]["observation_epoch"] = 60000.0
    with pytest.raises(ValueError, match="Julian year"):
        load_query_config(section, tmp_path)


# Target 1 sits at (10, 0). Source 2 starts 100 arcsec east of it, outside the 60
# arcsec build radius, and moves west 10 arcsec/yr, so by 2026.0 it is on the target.
# Source 3 is 5 arcsec west and moves away at 2 arcsec/yr. Source 4 has no proper
# motion. Source 5 uses a 2000.0 epoch, as a merged catalogue row would.
CATALOG = (
    "source_id,ra,dec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,pmra,pmdec,ref_epoch\n"
    "1,10.0,0.0,10.0,10.3,9.6,0.0,0.0,2016.0\n"
    f"2,{10.0 + 100.0 * ARCSEC!r},0.0,11.0,11.3,10.6,-10000.0,0.0,2016.0\n"
    f"3,{10.0 - 5.0 * ARCSEC!r},0.0,12.0,12.3,11.6,-2000.0,0.0,2016.0\n"
    f"4,10.0,{3.0 * ARCSEC!r},12.5,12.8,12.1,,,2016.0\n"
    f"5,10.0,{-40.0 * ARCSEC!r},13.0,13.3,12.6,0.0,1000.0,2000.0\n"
)


def _write_config(
    tmp_path: Path,
    *,
    astrometry: bool = True,
    build_radius: float = 60.0,
    epoch: float | None = None,
    epoch_column: str | None = None,
    conversion: bool = False,
    out_name: str = "output",
) -> Path:
    catalog_path = tmp_path / "catalog.csv"
    catalog_path.write_text(CATALOG, encoding="utf-8")
    targets_path = tmp_path / "targets.csv"
    targets_path.write_text("source_id,obs_epoch\n1,2026.0\n1,\n", encoding="utf-8")
    output_dir = tmp_path / out_name
    astrometry_block = (
        "    astrometry_columns:\n      pmra: pmra\n      pmdec: pmdec\n      ref_epoch: ref_epoch\n"
        if astrometry else ""
    )
    conversion_block = (
        "    photometric_conversion:\n      output_band: tess\n      conversion_method: blackbody\n"
        if conversion else ""
    )
    config_path = tmp_path / f"config_{out_name}.yaml"
    config_path.write_text(
        f"""
build_neighbors_index:
  io:
    input_catalog: {catalog_path.as_posix()}
    out_dir: {output_dir.as_posix()}
    columns:
      source_id: source_id
      ra: ra
      dec: dec
      phot_g_mean_mag: phot_g_mean_mag
    magnitude_columns:
      gaia_bp: phot_bp_mean_mag
      gaia_rp: phot_rp_mean_mag
{astrometry_block}  settings:
    use_dask: false
    calculate_separations: true
    max_radius_arcsec: {build_radius}
    chunk_size: 2
    buffer_flush_interval: 1
query_contamination_from_index:
  io:
    INDEX_DIR: {output_dir.as_posix()}
    TARGETS_INPUT: {targets_path.as_posix()}
    target_epoch_column: {epoch_column if epoch_column else "null"}
  settings:
    field_of_view_arcsec: 10.0
    delta_mag: 5.0
    observation_epoch: {epoch if epoch is not None else "null"}
{conversion_block}execution:
  run_build: true
  run_query: true
""".strip() + "\n",
        encoding="utf-8",
    )
    return config_path


def _run(config_path: Path, out_name: str = "output") -> tuple[list[dict], dict]:
    assert build_neighbors_index.main(config_path) == 0
    assert query_contamination_from_index.main(config_path) == 0
    results_dir = config_path.parent / out_name / "results"
    results = json.loads(next(results_dir.glob("*.json")).read_text(encoding="utf-8"))
    metadata = json.loads(next((results_dir / "metadata").glob("*.json")).read_text(encoding="utf-8"))
    return results, metadata


def _contaminants(result: dict) -> dict[str, dict]:
    return {record["source_id"]: record for record in result["contaminants"]}


@pytest.mark.regression
@pytest.mark.parametrize("build_radius", [60.0, 20.0], ids=["index-and-fast-movers", "catalogue-search"])
def test_per_target_epochs_move_sources_into_and_out_of_the_aperture(tmp_path: Path, build_radius: float) -> None:
    """A fast star from beyond the build radius is found at the observation epoch on both search paths."""
    config_path = _write_config(tmp_path, build_radius=build_radius, epoch_column="obs_epoch", conversion=True)

    results, metadata = _run(config_path)
    moved, static = results

    assert moved["observation_epoch"] == 2026.0
    assert moved["ref_epoch"] == 2016.0 and moved["pmra"] == 0.0
    moved_contaminants = _contaminants(moved)
    assert set(moved_contaminants) == {"2", "4"}
    assert moved_contaminants["2"]["sep_arcsec"] == pytest.approx(0.0, abs=1e-4)
    assert moved_contaminants["2"]["ra"] == pytest.approx(10.0, abs=1e-7)
    assert moved_contaminants["2"]["magnitude"] is not None
    assert moved_contaminants["4"]["sep_arcsec"] == pytest.approx(3.0, rel=1e-6)

    # The empty epoch cell and no default epoch keep the catalogue positions.
    assert static["observation_epoch"] is None
    assert set(_contaminants(static)) == {"3", "4"}
    assert _contaminants(static)["3"]["sep_arcsec"] == pytest.approx(5.0, rel=1e-6)

    assert metadata["proper_motion"]["targets_with_observation_epoch"] == 1
    assert metadata["index_manifest"]["astrometry"]["sources_without_proper_motion"] == 1
    assert metadata["index_manifest"]["astrometry"]["ref_epoch_min"] == 2000.0


@pytest.mark.regression
def test_rows_use_their_own_reference_epoch(tmp_path: Path) -> None:
    """Source 5 is at -40 arcsec in 2000.0 and moves north 1 arcsec/yr: at 2036.0 it is at -4 arcsec."""
    config_path = _write_config(tmp_path, epoch=2036.0)

    results, _ = _run(config_path)

    contaminants = _contaminants(results[0])
    assert contaminants["5"]["dec"] / ARCSEC == pytest.approx(-4.0, rel=1e-6)
    assert contaminants["5"]["sep_arcsec"] == pytest.approx(4.0, rel=1e-6)
    # The target CSV epoch column is not configured, so both rows use observation_epoch.
    assert results[1]["observation_epoch"] == 2036.0


@pytest.mark.regression
def test_incomplete_proper_motions_keep_the_catalogue_position(tmp_path: Path) -> None:
    """A row missing pmra, pmdec or ref_epoch stays put, and a target without one still sees moving neighbours."""
    config_path = _write_config(tmp_path, epoch=2026.0)
    (tmp_path / "catalog.csv").write_text(
        "source_id,ra,dec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,pmra,pmdec,ref_epoch\n"
        "1,10.0,0.0,10.0,10.3,9.6,,,2016.0\n"
        f"2,{10.0 + 3.0 * ARCSEC!r},0.0,11.0,11.3,10.6,5000.0,,2016.0\n"
        f"3,{10.0 - 3.0 * ARCSEC!r},0.0,11.0,11.3,10.6,,5000.0,2016.0\n"
        f"4,10.0,{4.0 * ARCSEC!r},11.0,11.3,10.6,5000.0,5000.0,\n"
        f"5,{10.0 + 100.0 * ARCSEC!r},0.0,11.0,11.3,10.6,-10000.0,0.0,2016.0\n",
        encoding="utf-8",
    )

    results, metadata = _run(config_path)

    target = results[0]
    assert (target["observation_epoch"], target["pmra"], target["pmdec"]) == (2026.0, None, None)
    assert target["ra"] == 10.0 and target["dec"] == 0.0
    contaminants = _contaminants(target)
    assert set(contaminants) == {"2", "3", "4", "5"}
    assert contaminants["2"]["sep_arcsec"] == pytest.approx(3.0, rel=1e-6)
    assert contaminants["3"]["sep_arcsec"] == pytest.approx(3.0, rel=1e-6)
    assert contaminants["4"]["sep_arcsec"] == pytest.approx(4.0, rel=1e-6)
    assert contaminants["5"]["sep_arcsec"] == pytest.approx(0.0, abs=1e-4)
    assert metadata["index_manifest"]["astrometry"]["sources_without_proper_motion"] == 4


@pytest.mark.regression
def test_proper_motion_columns_without_an_epoch_leave_results_unchanged(tmp_path: Path) -> None:
    """Storing proper motions must not change a query that asks for no observation epoch."""
    with_motion = _run(_write_config(tmp_path, astrometry=True, out_name="with"), "with")[0]
    without_motion = _run(_write_config(tmp_path, astrometry=False, out_name="without"), "without")[0]

    assert with_motion == without_motion
    assert "observation_epoch" not in with_motion[0]


@pytest.mark.regression
def test_epoch_query_on_an_index_without_proper_motions_is_rejected(tmp_path: Path) -> None:
    """Asking for an epoch the index cannot honour must fail instead of silently ignoring it."""
    config_path = _write_config(tmp_path, astrometry=False, epoch=2026.0)
    assert build_neighbors_index.main(config_path) == 0

    with pytest.raises(ValueError, match="no proper motions"):
        query_contamination_from_index.main(config_path)


@pytest.mark.regression
def test_invalid_target_epochs_name_the_offending_rows(tmp_path: Path) -> None:
    """An MJD typed in the targets CSV is reported with its source_id."""
    config_path = _write_config(tmp_path, epoch_column="obs_epoch")
    (tmp_path / "targets.csv").write_text("source_id,obs_epoch\n1,60310.5\n", encoding="utf-8")
    assert build_neighbors_index.main(config_path) == 0

    with pytest.raises(ValueError, match="1=60310.5"):
        query_contamination_from_index.main(config_path)


@pytest.mark.regression
def test_proper_motions_in_wrong_units_are_rejected_at_build(tmp_path: Path) -> None:
    """A proper motion faster than any star means the column is not in mas/yr."""
    config_path = _write_config(tmp_path)
    (tmp_path / "catalog.csv").write_text(
        "source_id,ra,dec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,pmra,pmdec,ref_epoch\n"
        "1,10.0,0.0,10.0,10.3,9.6,5000000.0,0.0,2016.0\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="mas/yr"):
        build_neighbors_index.main(config_path)
