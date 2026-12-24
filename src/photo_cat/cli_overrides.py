# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Derived runtime configuration used by the PHOTO-CAT CLI."""

from __future__ import annotations

import copy
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any

import yaml

from .load_config import read_config_file
from .path_policy import resolve_user_path


logger = logging.getLogger(__name__)

DEFAULT_CONFIG: dict[str, Any] = {
    "interface": {
        "language": "en",
    },
    "build_neighbors_index": {
        "io": {
            "input_catalog": "data/example_catalog.csv",
            "out_dir": "data/output",
            "usecolumns": [
                "source_id",
                "ra",
                "dec",
                "phot_g_mean_mag",
            ],
            "columns": {
                "source_id": "source_id",
                "ra": "ra",
                "dec": "dec",
                "phot_g_mean_mag": "phot_g_mean_mag",
            },
            "magnitude_columns": {
                "gaia_g": "phot_g_mean_mag",
            },
            "stellar_parameter_columns": {},
        },
        "settings": {
            "use_dask": True,
            "calculate_separations": False,
            "max_radius_arcsec": 120.0,
            "chunk_size": 10000,
            "buffer_flush_interval": 200,
        },
    },
    "query_contamination_from_index": {
        "io": {
            "INDEX_DIR": "data/output",
            "TARGETS_INPUT": "data/example_targets.csv",
            "targets": [],
            "target_source_id_column": "source_id",
        },
        "settings": {
            "field_of_view_arcsec": 47.0,
            "delta_mag": 5.0,
            "include_missing_targets": False,
            "contamination_bands": ["gaia_g"],
            "photometric_conversion": None,
            "contamination_model": {
                "mode": "top_hat",
                "gaussian_fwhm_arcsec": None,
                "influence_sigma": None,
            },
        },
    },
    "execution": {
        "run_build": True,
        "run_query": True,
        "replace_running_pipeline": True,
    },
}


OVERRIDE_PATHS: dict[str, tuple[str, ...]] = {
    "input_catalog": ("build_neighbors_index", "io", "input_catalog"),
    "out_dir": ("build_neighbors_index", "io", "out_dir"),
    "usecolumns": ("build_neighbors_index", "io", "usecolumns"),
    "catalog_source_id_column": ("build_neighbors_index", "io", "columns", "source_id"),
    "ra_column": ("build_neighbors_index", "io", "columns", "ra"),
    "dec_column": ("build_neighbors_index", "io", "columns", "dec"),
    "phot_g_mean_mag_column": ("build_neighbors_index", "io", "columns", "phot_g_mean_mag"),
    "magnitude_columns": ("build_neighbors_index", "io", "magnitude_columns"),
    "stellar_parameter_columns": ("build_neighbors_index", "io", "stellar_parameter_columns"),
    "astrometry_columns": ("build_neighbors_index", "io", "astrometry_columns"),
    "use_dask": ("build_neighbors_index", "settings", "use_dask"),
    "calculate_separations": ("build_neighbors_index", "settings", "calculate_separations"),
    "max_radius_arcsec": ("build_neighbors_index", "settings", "max_radius_arcsec"),
    "chunk_size": ("build_neighbors_index", "settings", "chunk_size"),
    "buffer_flush_interval": ("build_neighbors_index", "settings", "buffer_flush_interval"),
    "index_dir": ("query_contamination_from_index", "io", "INDEX_DIR"),
    "targets_input": ("query_contamination_from_index", "io", "TARGETS_INPUT"),
    "targets": ("query_contamination_from_index", "io", "targets"),
    "target_source_id_column": ("query_contamination_from_index", "io", "target_source_id_column"),
    "field_of_view_arcsec": ("query_contamination_from_index", "settings", "field_of_view_arcsec"),
    "delta_mag": ("query_contamination_from_index", "settings", "delta_mag"),
    "observation_epoch": ("query_contamination_from_index", "settings", "observation_epoch"),
    "target_epoch_column": ("query_contamination_from_index", "io", "target_epoch_column"),
    "include_missing_targets": ("query_contamination_from_index", "settings", "include_missing_targets"),
    "contamination_bands": ("query_contamination_from_index", "settings", "contamination_bands"),
    "output_band": ("query_contamination_from_index", "settings", "photometric_conversion", "output_band"),
    "conversion_method": ("query_contamination_from_index", "settings", "photometric_conversion", "conversion_method"),
    "conversion_filter_file": ("query_contamination_from_index", "settings", "photometric_conversion", "filter_file"),
    "conversion_catalog": ("query_contamination_from_index", "settings", "photometric_conversion", "catalog"),
    "phoenix_grid_path": ("query_contamination_from_index", "settings", "photometric_conversion", "phoenix_grid_path"),
    "apply_extinction": ("query_contamination_from_index", "settings", "photometric_conversion", "apply_extinction"),
    "extinction_rv": ("query_contamination_from_index", "settings", "photometric_conversion", "extinction_rv"),
    "contamination_model_mode": ("query_contamination_from_index", "settings", "contamination_model", "mode"),
    "gaussian_fwhm_arcsec": ("query_contamination_from_index", "settings", "contamination_model", "gaussian_fwhm_arcsec"),
    "influence_sigma": ("query_contamination_from_index", "settings", "contamination_model", "influence_sigma"),
    "run_build": ("execution", "run_build"),
    "run_query": ("execution", "run_query"),
    "replace_running_pipeline": ("execution", "replace_running_pipeline"),
}


PATH_OVERRIDE_NAMES = {
    "input_catalog",
    "out_dir",
    "index_dir",
    "targets_input",
    "conversion_filter_file",
    "phoenix_grid_path",
}


def load_base_config(config_path: Path | None) -> tuple[dict[str, Any], Path]:
    """Load a private base config and the directory anchoring its relative values."""
    if (config_path is not None and config_path.is_file()):
        return read_config_file(config_path), config_path.parent.resolve()

    return copy.deepcopy(DEFAULT_CONFIG), Path.cwd().resolve()


def ensure_mapping(config: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    """Ensure a nested mapping path exists in an already-derived config copy."""
    current: dict[str, Any] = config

    for key in keys:
        value = current.get(key)
        if (not isinstance(value, dict)):
            value = {}
            current[key] = value
        current = value

    return current


def set_nested_value(config: dict[str, Any], keys: tuple[str, ...], value: Any) -> None:
    """Set one value in a derived configuration mapping."""
    parent = ensure_mapping(config, keys[:-1])
    parent[keys[-1]] = value


def resolve_cli_path(value: str | None) -> str | None:
    """Resolve CLI path overrides relative to the current working directory."""
    resolved_path = resolve_user_path(value, Path.cwd())
    return (None if (resolved_path is None) else str(resolved_path))


def parse_csv_list(value: str | None) -> list[str]:
    """Split one comma-separated CLI list without retaining empty values."""
    if (value is None):
        return []

    return [item.strip() for item in str(value).split(",") if (item.strip() != "")]


def parse_targets(value: str | None) -> list[str]:
    """Parse manual target identifiers using the common CLI-list policy."""
    return parse_csv_list(value)


def parse_key_value_list(value: str | None) -> dict[str, str]:
    """Parse comma-separated key=value pairs for compact CLI mappings."""
    if (value is None):
        return {}
    parsed: dict[str, str] = {}
    for item in parse_csv_list(value):
        if ("=" not in item):
            raise ValueError("Expected comma-separated band=column entries.")
        key, column = item.split("=", 1)
        key = key.strip()
        column = column.strip()
        if (key == "" or column == ""):
            raise ValueError("Band and column names cannot be empty in band=column entries.")
        parsed[key] = column
    return parsed


def collect_overrides(args: Any) -> dict[str, Any]:
    """Collect non-empty override values from parsed CLI arguments."""
    overrides: dict[str, Any] = {}

    for name in OVERRIDE_PATHS:
        if (not hasattr(args, name)):
            continue

        value = getattr(args, name)
        if (value is None):
            continue

        if (name == "usecolumns"):
            value = parse_csv_list(value)
        elif (name == "targets"):
            value = parse_targets(value)
        elif (name == "contamination_bands"):
            value = parse_csv_list(value)
        elif (name in {"magnitude_columns", "stellar_parameter_columns", "astrometry_columns"}):
            value = parse_key_value_list(value)
        elif (name in PATH_OVERRIDE_NAMES):
            value = resolve_cli_path(value)

        overrides[name] = value

    if (getattr(args, "no_targets_input", False)):
        overrides["targets_input"] = None

    return overrides


def apply_overrides(config: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Return a derived config without mutating the source mapping or nested values."""
    updated = copy.deepcopy(config)

    for name, value in overrides.items():
        if (name not in OVERRIDE_PATHS):
            raise ValueError(f"Unsupported CLI override: {name}")
        set_nested_value(updated, OVERRIDE_PATHS[name], value)

    if ("catalog_source_id_column" in overrides):
        source_id_column = overrides["catalog_source_id_column"]
        set_nested_value(updated, ("build_neighbors_index", "io", "usecolumns"), [
            source_id_column,
            updated["build_neighbors_index"]["io"]["columns"]["ra"],
            updated["build_neighbors_index"]["io"]["columns"]["dec"],
            updated["build_neighbors_index"]["io"]["columns"]["phot_g_mean_mag"],
        ])

    if ("ra_column" in overrides or "dec_column" in overrides or "phot_g_mean_mag_column" in overrides):
        columns = updated["build_neighbors_index"]["io"]["columns"]
        set_nested_value(updated, ("build_neighbors_index", "io", "usecolumns"), [
            columns["source_id"],
            columns["ra"],
            columns["dec"],
            columns["phot_g_mean_mag"],
        ])

    # set_nested_value above created the section for any override given.
    if ("targets" in overrides and updated["query_contamination_from_index"]["io"].get("TARGETS_INPUT")):
        logger.warning(
            "--targets is ignored because TARGETS_INPUT names a targets CSV; "
            "add --no-targets-input to use the IDs given with --targets."
        )
    if ("usecolumns" in overrides):
        columns = updated["build_neighbors_index"]["io"].get("columns") or {}
        keys = ("source_id", "ra", "dec", "phot_g_mean_mag")
        ignored = [
            str(name) for key, name in zip(keys, overrides["usecolumns"])
            if (columns.get(key) is not None and columns[key] != name)
        ]
        if (ignored):
            logger.warning(
                "--usecolumns is ignored for %s because io.columns already names those columns; "
                "use --catalog-source-id-column, --ra-column, --dec-column, and --mag-column instead.",
                ", ".join(ignored),
            )

    return updated


class RuntimeConfigOverride:
    """Create a disposable derived config without mutating process environment state.

    A temporary YAML file is only required because command modules retain a YAML
    configuration-file interface. The file is created beside the base config so
    existing config-relative paths preserve their documented meaning.
    """

    def __init__(self, config_path: Path | None, overrides: dict[str, Any]):
        self.config_path = config_path
        self.overrides = copy.deepcopy(overrides)
        self.runtime_config_path: Path | None = None
        self._generated = False

    def __enter__(self) -> Path | None:
        if (not self.overrides):
            return self.config_path

        base_config, base_dir = load_base_config(self.config_path)
        runtime_config = apply_overrides(base_config, self.overrides)

        temp_name = f".photo-cat-cli-{os.getpid()}-{uuid.uuid4().hex}.yaml"
        temp_dir = base_dir if base_dir.is_dir() else Path(tempfile.gettempdir())
        self.runtime_config_path = temp_dir / temp_name
        self._generated = True

        with self.runtime_config_path.open("w", encoding="utf-8") as file:
            yaml.safe_dump(runtime_config, file, sort_keys=False, allow_unicode=True)

        return self.runtime_config_path

    def __exit__(self, exc_type, exc, traceback) -> None:
        if (self._generated and self.runtime_config_path is not None):
            try:
                self.runtime_config_path.unlink(missing_ok=True)
            except OSError:
                pass  # best-effort cleanup of the temporary config
