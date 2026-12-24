# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""The GUI column-mapping examples list every accepted key and work once uncommented."""

# insert_mapping_template is called unbound with a stand-in for the Tk Text widget,
# so the behaviour is checked without opening a window.
# pyright: reportArgumentType=false

from __future__ import annotations

from pathlib import Path

import pytest

from photo_cat.astrometry import ASTROMETRY_KEYS
from photo_cat.configure_gui import (
    ASTROMETRY_COLUMNS_TEMPLATE,
    MAGNITUDE_COLUMNS_TEMPLATE,
    STELLAR_PARAMETER_COLUMNS_TEMPLATE,
    ConfigGui,
    mapping_template_text,
    parse_mapping_lines,
)
from photo_cat.load_config import load_build_config
from photo_cat.photometry.conversion import PHOENIX_PARAMETER_KEYS
from photo_cat.photometry.library import available_output_bands, normalized_band_key
from photo_cat.photometry.transformations import supported_empirical_bands


TEMPLATES = {
    "magnitude": MAGNITUDE_COLUMNS_TEMPLATE,
    "stellar": STELLAR_PARAMETER_COLUMNS_TEMPLATE,
    "astrometry": ASTROMETRY_COLUMNS_TEMPLATE,
}


def example_lines(template: tuple[tuple[str, str | None], ...]) -> list[tuple[str, str]]:
    return [(key, column) for key, column in template if column is not None]


def uncommented(template: tuple[tuple[str, str | None], ...], skip: set[tuple[str, str]] | None = None) -> str:
    """Return the example text with the # removed from every key=column line."""
    wanted = {f"{key}={column}" for key, column in example_lines(template) if (key, column) not in (skip or set())}
    return "\n".join(
        line[2:] if (line[2:] in wanted) else line
        for line in mapping_template_text(template).splitlines()
    )


class FakeText:
    """The part of tkinter.Text that insert_mapping_template uses."""

    def __init__(self, text: str = "") -> None:
        self.text = text
        self.height = 3

    def get(self, start: str, end: str) -> str:
        return self.text + "\n"

    def delete(self, start: str, end: str) -> None:
        self.text = ""

    def insert(self, index: str, text: str) -> None:
        self.text = text

    def cget(self, name: str) -> int:
        return self.height

    def configure(self, height: int) -> None:
        self.height = height


@pytest.mark.unit
def test_examples_list_every_key_the_pipeline_accepts() -> None:
    """A user never has to look a key up: the examples hold the complete list."""
    assert {key for key, _ in example_lines(STELLAR_PARAMETER_COLUMNS_TEMPLATE)} == set(PHOENIX_PARAMETER_KEYS)
    assert {key for key, _ in example_lines(ASTROMETRY_COLUMNS_TEMPLATE)} == set(ASTROMETRY_KEYS)
    known_bands = {normalized_band_key(band) for band in [*available_output_bands(), *supported_empirical_bands()]}
    for band, _ in example_lines(MAGNITUDE_COLUMNS_TEMPLATE):
        assert normalized_band_key(band) in known_bands


@pytest.mark.unit
@pytest.mark.parametrize("name", list(TEMPLATES))
def test_inserted_examples_are_comments_until_a_line_is_uncommented(name: str) -> None:
    """Inserting the examples keeps the current mapping and adds nothing to it."""
    widget = FakeText("gaia_bp=my_bp")

    ConfigGui.insert_mapping_template(None, widget, TEMPLATES[name])

    assert widget.text.startswith("gaia_bp=my_bp\n# ")
    assert widget.height >= 8
    assert parse_mapping_lines(widget.text, name, "key=column") == {"gaia_bp": "my_bp"}


def _build_section(io: dict) -> dict:
    return {
        "io": {
            "input_catalog": "catalog.csv",
            "out_dir": "output",
            "columns": {"source_id": "source_id", "ra": "ra", "dec": "dec", "phot_g_mean_mag": "phot_g_mean_mag"},
            **io,
        },
        "settings": {},
    }


@pytest.mark.unit
def test_uncommented_examples_are_accepted_by_the_pipeline(tmp_path: Path) -> None:
    """Each example line, once its # is removed, is a valid configuration as written."""
    magnitude = parse_mapping_lines(uncommented(MAGNITUDE_COLUMNS_TEMPLATE), "magnitude band", "band=column")
    stellar = parse_mapping_lines(uncommented(STELLAR_PARAMETER_COLUMNS_TEMPLATE), "stellar parameter", "key=column")
    with_column = parse_mapping_lines(
        uncommented(ASTROMETRY_COLUMNS_TEMPLATE, skip={("ref_epoch", "2016.0")}), "proper motion", "key=column"
    )
    with_year = parse_mapping_lines(
        uncommented(ASTROMETRY_COLUMNS_TEMPLATE, skip={("ref_epoch", "ref_epoch")}), "proper motion", "key=column"
    )

    config = load_build_config(
        _build_section({"magnitude_columns": magnitude, "stellar_parameter_columns": stellar, "astrometry_columns": with_column}),
        tmp_path,
    )
    assert config.magnitude_columns["gaia_bp"] == "phot_bp_mean_mag"
    assert config.stellar_parameter_columns == stellar
    assert config.astrometry_columns == {"pmra": "pmra", "pmdec": "pmdec", "ref_epoch": "ref_epoch"}
    assert load_build_config(_build_section({"astrometry_columns": with_year}), tmp_path).astrometry_columns["ref_epoch"] == "2016.0"


@pytest.mark.unit
def test_uncommenting_both_epoch_examples_is_reported() -> None:
    """ref_epoch is a column or a year, never both: a second line is an error, not a silent override."""
    with pytest.raises(ValueError, match='"ref_epoch" is declared twice'):
        parse_mapping_lines(uncommented(ASTROMETRY_COLUMNS_TEMPLATE), "proper motion", "key=column")
