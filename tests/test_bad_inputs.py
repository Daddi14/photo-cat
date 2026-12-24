# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Bad input of every kind ends in a clear error or a warning, never in a crash or a silent wrong result.

Each case was found by feeding the tool wrong values on purpose: text where numbers
belong, decimal commas, placeholders, wrong types in config.yaml, broken CSV files.
"""

# The GUI loader is called unbound on stand-ins so no window opens.
# pyright: reportArgumentType=false

from __future__ import annotations

import copy
import json
import logging
import math
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import pytest
import yaml

from photo_cat import build_neighbors_index, cli, configure_gui, query_contamination_from_index
from photo_cat.cli_overrides import DEFAULT_CONFIG, apply_overrides
from photo_cat.astrometry import propagate_positions
from photo_cat.i18n import initialize_language
from photo_cat.load_config import load_pipeline_configuration, unknown_config_keys
from photo_cat.query_contamination_from_index import separation_arcsec


ARCSEC = 1.0 / 3600.0
HEADER = "source_id,ra,dec,phot_g_mean_mag,phot_bp_mean_mag,phot_rp_mean_mag,teff_gspphot,pmra,pmdec,ref_epoch"
# Target 1, a neighbour 3 arcsec east, and one 4 arcsec north.
ROWS = [
    ["1", "10.0", "0.0", "10.0", "10.3", "9.6", "5800", "0.0", "0.0", "2016.0"],
    ["2", repr(10.0 + 3.0 * ARCSEC), "0.0", "11.0", "11.3", "10.6", "5000", "100.0", "0.0", "2016.0"],
    ["3", "10.0", repr(4.0 * ARCSEC), "12.0", "12.3", "11.6", "4500", "0.0", "50.0", "2016.0"],
]


def base_config(tmp_path: Path) -> dict[str, Any]:
    """A complete configuration with proper motions, a conversion, and every optional block."""
    return {
        "interface": {"language": "en"},
        "build_neighbors_index": {
            "io": {
                "input_catalog": (tmp_path / "catalog.csv").as_posix(),
                "out_dir": (tmp_path / "output").as_posix(),
                "columns": {"source_id": "source_id", "ra": "ra", "dec": "dec", "phot_g_mean_mag": "phot_g_mean_mag"},
                "magnitude_columns": {"gaia_bp": "phot_bp_mean_mag", "gaia_rp": "phot_rp_mean_mag"},
                "stellar_parameter_columns": {"teff_gspphot": "teff_gspphot"},
                "astrometry_columns": {"pmra": "pmra", "pmdec": "pmdec", "ref_epoch": "ref_epoch"},
            },
            "settings": {
                "use_dask": False,
                "calculate_separations": True,
                "max_radius_arcsec": 60.0,
                "chunk_size": 2,
                "buffer_flush_interval": 1,
            },
        },
        "query_contamination_from_index": {
            "io": {
                "INDEX_DIR": (tmp_path / "output").as_posix(),
                "TARGETS_INPUT": (tmp_path / "targets.csv").as_posix(),
                "target_source_id_column": "source_id",
                "target_epoch_column": "obs_epoch",
            },
            "settings": {
                "field_of_view_arcsec": 10.0,
                "delta_mag": 5.0,
                "include_missing_targets": True,
                "observation_epoch": 2026.0,
                "contamination_bands": ["gaia_g", "gaia_bp"],
                "photometric_conversion": {"output_band": "tess", "conversion_method": "blackbody"},
                "contamination_model": {"mode": "gaussian_psf", "gaussian_fwhm_arcsec": 4.0, "influence_sigma": 3.0},
            },
        },
        "execution": {"run_build": True, "run_query": True, "replace_running_pipeline": True},
    }


def leaf_paths(mapping: dict[str, Any], prefix: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    paths: list[tuple[str, ...]] = []
    for key, value in mapping.items():
        path = prefix + (key,)
        paths.append(path)
        if (isinstance(value, dict)):
            paths.extend(leaf_paths(value, path))
    return paths


def with_value(config: dict[str, Any], path: tuple[str, ...], value: Any) -> dict[str, Any]:
    changed = copy.deepcopy(config)
    section = changed
    for key in path[:-1]:
        section = section[key]
    section[path[-1]] = value
    return changed


def write_csv(path: Path, rows: list[list[str]] | str | bytes) -> None:
    if (isinstance(rows, bytes)):
        path.write_bytes(rows)
    elif (isinstance(rows, str)):
        path.write_text(rows, encoding="utf-8")
    else:
        path.write_text("\n".join([HEADER] + [",".join(row) for row in rows]) + "\n", encoding="utf-8")


def run_pipeline(
    tmp_path: Path,
    catalog: list[list[str]] | str | bytes | None = None,
    targets: str | bytes = "source_id,obs_epoch\n1,\n2,\n",
    config: dict[str, Any] | None = None,
) -> list[dict]:
    """Build and query with the given files; return the result rows."""
    write_csv(tmp_path / "catalog.csv", ROWS if catalog is None else catalog)
    target_path = tmp_path / "targets.csv"
    target_path.write_bytes(targets if isinstance(targets, bytes) else targets.encode("utf-8"))
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config or base_config(tmp_path), sort_keys=False), encoding="utf-8")
    assert build_neighbors_index.main(config_path) == 0
    assert query_contamination_from_index.main(config_path) == 0
    return json.loads(next((tmp_path / "output" / "results").glob("*.json")).read_text(encoding="utf-8"))


def with_cell(column: str, value: str, row: int = 2) -> list[list[str]]:
    rows = copy.deepcopy(ROWS)
    rows[row][HEADER.split(",").index(column)] = value
    return rows


SETTING_PATHS = leaf_paths(base_config(Path("/project")))
BAD_SETTING_VALUES = ["abc", "", "  ", None, -1, 0, 1e300, math.nan, math.inf, True, [1, 2], {"a": 1}, "12,5"]


@pytest.mark.unit
@pytest.mark.parametrize("path", SETTING_PATHS, ids=[".".join(path) for path in SETTING_PATHS])
def test_every_setting_reports_bad_values_as_a_clear_configuration_error(tmp_path: Path, path: tuple[str, ...]) -> None:
    """No wrong value in any setting may surface as a TypeError, KeyError, or similar crash."""
    for value in BAD_SETTING_VALUES:
        config_path = tmp_path / "config.yaml"
        config_path.write_text(yaml.safe_dump(with_value(base_config(tmp_path), path, value)), encoding="utf-8")
        try:
            load_pipeline_configuration(config_path, validate_runtime=False)
        except ValueError as error:
            assert str(error).strip(), (path, value)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("build_neighbors_index", "settings", "max_radius_arcsec"), True, "must be a number, not True"),
        (("query_contamination_from_index", "settings", "field_of_view_arcsec"), True, "must be a number"),
        (("query_contamination_from_index", "settings", "delta_mag"), False, "must be a number"),
        (("query_contamination_from_index", "settings", "delta_mag"), 1e300, "at most 100"),
        (("query_contamination_from_index", "settings", "contamination_model", "influence_sigma"), True, "must be a number"),
        (("query_contamination_from_index", "settings", "photometric_conversion", "extinction_rv"), True, "must be a number"),
        (("build_neighbors_index", "io", "out_dir"), [1, 2], "single name or path"),
        (("build_neighbors_index", "io", "input_catalog"), True, "single name or path"),
        (("build_neighbors_index", "io", "columns", "ra"), math.nan, "single name or path"),
        (("query_contamination_from_index", "settings", "photometric_conversion", "output_band"), {"a": 1}, "single name or path"),
        (("query_contamination_from_index", "settings", "observation_epoch"), "2029-06-01", "decimal Julian year"),
        (("build_neighbors_index", "io", "astrometry_columns"), {"pmra": "pmra", "pmdec": "pmra", "ref_epoch": "2016"}, "different catalog column"),
        (("build_neighbors_index", "io", "astrometry_columns"), {"pmra": "ra", "pmdec": "pmdec", "ref_epoch": "2016"}, "reuses catalog column"),
        (("build_neighbors_index", "io", "astrometry_columns"), {"pmra": "pmra", "pmdec": "pmdec", "ref_epoch": "2016,0"}, "decimal comma"),
        (("query_contamination_from_index", "io", "target_epoch_column"), "source_id", "must differ from target_source_id_column"),
    ],
)
def test_values_that_used_to_be_accepted_silently_are_rejected(
    tmp_path: Path, path: tuple[str, ...], value: Any, message: str
) -> None:
    """true read as 1.0, [a, b] used as a folder name, and similar slips now stop the run."""
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(with_value(base_config(tmp_path), path, value)), encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        load_pipeline_configuration(config_path, validate_runtime=False)


@pytest.mark.unit
def test_misspelled_settings_are_reported_instead_of_ignored(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    """A typo such as max_radius_arsec would otherwise leave the default in force without a word."""
    config = base_config(tmp_path)
    config["build_neighbors_index"]["settings"]["max_radius_arsec"] = 30.0
    config["query_contamination_from_index"]["settings"]["contamination_model"]["fwhm"] = 2.0
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

    with caplog.at_level(logging.WARNING):
        load_pipeline_configuration(config_path, validate_runtime=False)

    assert "build_neighbors_index.settings.max_radius_arsec" in caplog.text
    assert "query_contamination_from_index.settings.contamination_model.fwhm" in caplog.text


@pytest.mark.unit
def test_shipped_configurations_use_only_known_settings(project_root: Path) -> None:
    """The unknown-setting warning must never fire on the configurations PHOTO-CAT ships."""
    shipped = [project_root / "config.yaml", *sorted((project_root / "examples").rglob("*.yaml"))]
    for path in shipped:
        assert unknown_config_keys(yaml.safe_load(path.read_text(encoding="utf-8"))) == [], path
    assert unknown_config_keys(base_config(project_root)) == []


@pytest.mark.unit
def test_an_unsupported_language_falls_back_to_english_with_a_warning(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """interface.language: fr is not silently treated as English."""
    monkeypatch.delenv("PHOTO_CAT_LANGUAGE", raising=False)
    with caplog.at_level(logging.WARNING):
        assert initialize_language(None, "fr") == "en"
    assert "not supported" in caplog.text
    initialize_language(None, "en")


@pytest.mark.regression
@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("pmra", "abc", "text instead of a number in pmra"),
        ("pmra", '"12,5"', "text instead of a number in pmra"),
        ("pmdec", "TRUE", "text instead of a number in pmdec"),
        ("ref_epoch", "abc", "text instead of a number in ref_epoch"),
        ("pmra", "inf", "above 20000 mas/yr"),
        ("ref_epoch", "57388", "outside 1800-2300"),
    ],
)
def test_unreadable_proper_motions_stop_the_build(tmp_path: Path, column: str, value: str, message: str) -> None:
    """A proper motion that cannot be read would silently leave the star at its catalogue position."""
    with pytest.raises(ValueError, match=message):
        run_pipeline(tmp_path, with_cell(column, value))


@pytest.mark.regression
def test_a_lone_proper_motion_component_in_the_wrong_units_is_still_caught(tmp_path: Path) -> None:
    """pmra in micro-arcsec/yr with no pmdec is not used, but it still reveals a wrong column."""
    rows = with_cell("pmra", "5e7")
    rows[2][HEADER.split(",").index("pmdec")] = ""
    with pytest.raises(ValueError, match="above 20000 mas/yr"):
        run_pipeline(tmp_path, rows)


@pytest.mark.regression
@pytest.mark.parametrize(
    ("column", "value", "message", "lost_neighbour"),
    [
        ("phot_bp_mean_mag", "abc", "text instead of a number in magnitude_gaia_bp", "unconverted"),
        ("phot_bp_mean_mag", "-inf", "an infinite value in magnitude_gaia_bp", "unconverted"),
        ("phot_bp_mean_mag", "-9999", "placeholder such as 99 or -9999", "unconverted"),
        ("teff_gspphot", "abc", "text instead of a number in parameter_teff_gspphot", None),
        ("teff_gspphot", "inf", "an infinite value in parameter_teff_gspphot", None),
        ("phot_g_mean_mag", "-9999", "placeholder such as 99 or -9999", "3"),
        ("phot_g_mean_mag", "99", "placeholder such as 99 or -9999", "3"),
        ("ra", "abc", "missing or non-numeric required fields", "3"),
        ("dec", "95", "out-of-range coordinates", "3"),
    ],
)
def test_unusable_catalogue_values_are_dropped_with_a_warning(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    column: str,
    value: str,
    message: str,
    lost_neighbour: str | None,
) -> None:
    """Optional values become missing and required ones drop their row, and the log says which.

    A neighbour without BP cannot be converted to the TESS band, so it leaves that
    band's contamination too, and the log says that as well.
    """
    with caplog.at_level(logging.WARNING):
        results = run_pipeline(tmp_path, with_cell(column, value))

    assert message in caplog.text
    contaminants = {record["source_id"] for record in results[0]["contaminants"]}
    assert ("3" not in contaminants) if (lost_neighbour) else ("3" in contaminants)
    if (lost_neighbour == "unconverted"):
        assert "1 of 3 sources lack a magnitude the conversion needs" in caplog.text


@pytest.mark.regression
@pytest.mark.parametrize(
    ("catalog", "message"),
    [
        (f"{HEADER}\n" + "\n".join(",".join(row) for row in ROWS) + "\n4,10.0,0.0,12,5,12.3,11.6,5000,0,0,2016\n",
         "number of fields differs from the header"),
        (f"{HEADER}\n" + "\n".join(",".join(row) for row in ROWS) + "\n4,10.0,0.0\n", "number of fields differs from the header"),
        (HEADER.replace(",", ";") + "\n" + "\n".join(";".join(row) for row in ROWS) + "\n", "separated by semicolons"),
        ((f"{HEADER}\n" + "\n".join(",".join(row) for row in ROWS) + "\n").encode() + "4,\xe9\n".encode("latin-1"), "not a UTF-8"),
        (b"\x00\x01\xff\xfe" * 40, "not a UTF-8"),
        ("", "is empty"),
        (f"{HEADER}\n", "no data rows"),
    ],
    ids=["decimal-comma", "short-row", "semicolons", "latin-1", "binary", "empty", "header-only"],
)
def test_broken_catalogue_files_are_explained(tmp_path: Path, catalog: str | bytes, message: str) -> None:
    """An unquoted decimal comma used to shift the rest of its row into the wrong columns."""
    with pytest.raises(ValueError, match=message):
        run_pipeline(tmp_path, catalog)


@pytest.mark.regression
def test_targets_csv_with_an_empty_id_cell_still_finds_the_other_targets(tmp_path: Path) -> None:
    """One empty cell used to turn every ID into a float (2 -> "2.0") so no target was found."""
    results = run_pipeline(tmp_path, targets="source_id,obs_epoch\n1,2026.0\n,2026.0\n2,\n")
    assert [result["source_id"] for result in results] == ["1", "2"]


@pytest.mark.regression
@pytest.mark.parametrize(
    ("targets", "message"),
    [
        ("source_id,obs_epoch\n1,2026.0,9\n", "number of fields differs from the header"),
        ("source_id,obs_epoch\n1,2026.0\n".encode() + "2,\xe9\n".encode("latin-1"), "not a UTF-8"),
        ("source_id;obs_epoch\n1;2026.0\n", "separated by semicolons"),
        ("source_id,obs_epoch\n1,abc\n", "1=abc"),
    ],
    ids=["extra-field", "latin-1", "semicolons", "text-epoch"],
)
def test_broken_targets_files_are_explained(tmp_path: Path, targets: str | bytes, message: str) -> None:
    """Target files get the same structural checks as the catalogue."""
    with pytest.raises(ValueError, match=message):
        run_pipeline(tmp_path, targets=targets)


@pytest.mark.regression
def test_epochs_may_be_written_with_the_julian_prefix(tmp_path: Path) -> None:
    """J2016.0 and J2026.0 are the usual notation and mean 2016.0 and 2026.0."""
    rows = with_cell("ref_epoch", "J2016.0", row=1)
    config = base_config(tmp_path)
    config["query_contamination_from_index"]["settings"]["observation_epoch"] = "J2026.0"
    results = run_pipeline(tmp_path, rows, targets="source_id,obs_epoch\n1,J2026.0\n2,\n", config=config)

    assert results[0]["observation_epoch"] == 2026.0
    assert results[1]["observation_epoch"] == 2026.0


@pytest.mark.unit
@pytest.mark.parametrize(
    "text",
    ["", "- 1\n- 2\n", "just text\n", "build_neighbors_index: 7\n", "query_contamination_from_index:\n  settings: [1, 2]\n"],
    ids=["empty", "list", "scalar", "section-number", "settings-list"],
)
def test_the_configurator_opens_on_a_broken_config_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str
) -> None:
    """A hand-edited config.yaml with a wrong type used to stop the GUI from opening at all."""
    config_path = tmp_path / "config.yaml"
    config_path.write_text(text, encoding="utf-8")
    monkeypatch.setattr(configure_gui, "CONFIG_PATH", config_path)
    dialogs: list[str] = []
    for name in ("showerror", "showwarning"):
        monkeypatch.setattr(configure_gui.messagebox, name, lambda title, message, **kwargs: dialogs.append(title))
    gui = configure_gui.ConfigGui.__new__(configure_gui.ConfigGui)

    loaded = gui.load_config()

    assert isinstance(loaded["build_neighbors_index"]["io"], dict)
    assert isinstance(loaded["query_contamination_from_index"]["settings"], dict)
    assert (dialogs != []) == (text not in ("",))


@pytest.mark.unit
def test_the_configurator_fields_tolerate_wrong_types(monkeypatch: pytest.MonkeyPatch) -> None:
    """Strings, numbers, and lists where mappings belong are shown as defaults instead of crashing."""
    data = copy.deepcopy(configure_gui.DEFAULT_CONFIG)
    data["build_neighbors_index"]["io"].update({
        "usecolumns": "abc",
        "stellar_parameter_columns": "abc",
        "astrometry_columns": [1, 2],
    })
    data["query_contamination_from_index"]["io"]["targets"] = 7
    data["query_contamination_from_index"]["settings"].update({
        "contamination_bands": [1, 2],
        "photometric_conversion": "abc",
    })
    gui = MagicMock(config_data=data)
    gui.get_catalog_columns_from_io = lambda build_io: configure_gui.ConfigGui.get_catalog_columns_from_io(gui, build_io)

    configure_gui.ConfigGui.load_values_into_fields(gui)

    assert gui.catalog_ra_column_var.set.call_args.args == ("ra",)
    assert gui.contamination_bands_var.set.call_args.args == ("1, 2",)
    gui.set_manual_targets_text.assert_called_with([7])
    gui.set_stellar_parameter_columns_text.assert_called_with({})


@pytest.mark.regression
def test_the_command_line_reports_bad_settings_without_a_traceback(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    """Command-line overrides go through the same checks and end with one ERROR line."""
    write_csv(tmp_path / "catalog.csv", ROWS)
    (tmp_path / "targets.csv").write_text("source_id,obs_epoch\n1,\n", encoding="utf-8")
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(base_config(tmp_path)), encoding="utf-8")

    status = cli.main(["run", "--config", str(config_path), "--astrometry-columns", "pmra=pmra,pmdec=pmdec"])

    assert status == 1
    output = capfd.readouterr()
    assert "missing: ref_epoch" in output.out + output.err
    assert "Traceback" not in output.out + output.err


@pytest.mark.regression
@pytest.mark.parametrize("build_radius", [25.0, 400.0], ids=["mostly-catalogue-search", "index-and-fast-movers"])
def test_random_proper_motions_match_a_full_catalogue_propagation(tmp_path: Path, build_radius: float) -> None:
    """Fast, slow, partial, and missing proper motions, mixed epochs, and RA 0/360 against brute force."""
    rng = np.random.default_rng(20261224)
    count = 1500
    ra = np.mod(rng.uniform(-0.06, 0.06, count), 360.0)
    dec = rng.uniform(-30.06, -29.94, count)
    pmra = rng.normal(0.0, 30.0, count)
    pmdec = rng.normal(0.0, 30.0, count)
    fast = rng.random(count) < 0.08
    pmra[fast] = rng.uniform(-9000.0, 9000.0, fast.sum())
    pmdec[fast] = rng.uniform(-9000.0, 9000.0, fast.sum())
    ref_epoch = np.where(rng.random(count) < 0.3, 2000.0, 2016.0)
    pmra[rng.random(count) < 0.05] = np.nan
    pmdec[rng.random(count) < 0.03] = np.nan
    ref_epoch[rng.random(count) < 0.03] = np.nan

    def cell(value: float) -> str:
        return "" if (np.isnan(value)) else repr(float(value))

    rows = [
        [str(index + 1), repr(float(ra[index])), repr(float(dec[index])), "12.0", "12.3", "11.6", "5000",
         cell(pmra[index]), cell(pmdec[index]), cell(ref_epoch[index])]
        for index in range(count)
    ]
    targets = rng.choice(count, 40, replace=False)
    epochs = rng.uniform(1950.0, 2150.0, targets.size)
    epochs[::7] = np.nan
    target_lines = "\n".join(f"{target + 1},{cell(epoch)}" for target, epoch in zip(targets, epochs))
    config = base_config(tmp_path)
    config["build_neighbors_index"]["settings"]["max_radius_arcsec"] = build_radius
    config["build_neighbors_index"]["settings"]["chunk_size"] = 500
    config["query_contamination_from_index"]["settings"].update({
        "observation_epoch": None,
        "field_of_view_arcsec": 15.0,
        "delta_mag": 50.0,
        "contamination_model": {"mode": "top_hat"},
        "photometric_conversion": None,
        "contamination_bands": ["gaia_g"],
    })

    results = run_pipeline(tmp_path, rows, targets="source_id,obs_epoch\n" + target_lines + "\n", config=config)

    for result, target, epoch in zip(results, targets, epochs):
        if (np.isnan(epoch)):
            moved_ra, moved_dec = ra, dec
        else:
            moved_ra, moved_dec = propagate_positions(ra, dec, pmra, pmdec, ref_epoch, float(epoch))
        separations = separation_arcsec(moved_ra[target], moved_dec[target], moved_ra, moved_dec)
        separations[target] = np.inf
        expected = {str(index + 1): separations[index] for index in np.flatnonzero(separations <= 15.0)}
        found = {record["source_id"]: record["sep_arcsec"] for record in result["contaminants"]}
        borderline = {str(index + 1) for index in np.flatnonzero(np.abs(separations - 15.0) < 1e-6)}
        assert set(found) - borderline == set(expected) - borderline, (target + 1, epoch)
        for source_id in set(found) & set(expected):
            assert found[source_id] == pytest.approx(expected[source_id], abs=1e-5)


@pytest.mark.unit
def test_command_line_options_that_would_be_ignored_warn(caplog: pytest.LogCaptureFixture) -> None:
    """--targets with a targets CSV set, and --usecolumns with io.columns set, say they are ignored."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    config["query_contamination_from_index"]["io"]["TARGETS_INPUT"] = "targets.csv"
    config["build_neighbors_index"]["io"]["columns"] = {
        "source_id": "source_id", "ra": "ra", "dec": "dec", "phot_g_mean_mag": "phot_g_mean_mag",
    }

    with caplog.at_level(logging.WARNING):
        apply_overrides(config, {"targets": ["abc"], "usecolumns": ["source_id", "abc"]})
        apply_overrides(config, {"targets": ["abc"], "targets_input": None})
        apply_overrides(config, {"usecolumns": ["source_id", "ra", "dec", "phot_g_mean_mag"]})

    warnings = [record.getMessage() for record in caplog.records]
    assert len(warnings) == 2
    assert "--targets is ignored" in warnings[0]
    assert "--usecolumns is ignored for abc" in warnings[1]
