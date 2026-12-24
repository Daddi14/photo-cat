# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Parse, resolve, validate, and isolate PHOTO-CAT configuration state."""

from __future__ import annotations

import copy
import logging
import math
import os
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import yaml

from .astrometry import ASTROMETRY_KEYS, constant_epoch, parse_epoch
from .path_policy import (
    require_existing_file,
    resolve_config_file_path,
    resolve_user_path,
    validate_directory_target,
)


PROJECT_DIR = Path(__file__).resolve().parents[2]
ROOT_CONFIG_PATH = PROJECT_DIR / "config.yaml"
BUILD_SECTION = "build_neighbors_index"
QUERY_SECTION = "query_contamination_from_index"
EXECUTION_SECTION = "execution"

logger = logging.getLogger(__name__)

# Every key PHOTO-CAT reads, by section. Any other key is most likely a typo
# (max_radius_arsec) that would otherwise be ignored without a word.
KNOWN_CONFIG_KEYS: dict[str, frozenset[str]] = {
    "": frozenset({"interface", BUILD_SECTION, QUERY_SECTION, EXECUTION_SECTION}),
    "interface": frozenset({"language"}),
    BUILD_SECTION: frozenset({"io", "settings"}),
    f"{BUILD_SECTION}.io": frozenset({
        "input_catalog", "out_dir", "usecolumns", "columns", "magnitude_columns",
        "stellar_parameter_columns", "phoenix_parameter_columns", "astrometry_columns",
    }),
    f"{BUILD_SECTION}.io.columns": frozenset({"source_id", "ra", "dec", "phot_g_mean_mag"}),
    f"{BUILD_SECTION}.settings": frozenset({
        "use_dask", "calculate_separations", "max_radius_arcsec", "chunk_size", "buffer_flush_interval",
    }),
    QUERY_SECTION: frozenset({"io", "settings"}),
    f"{QUERY_SECTION}.io": frozenset({
        "INDEX_DIR", "TARGETS_INPUT", "targets", "target_source_id_column", "target_epoch_column",
    }),
    f"{QUERY_SECTION}.settings": frozenset({
        "field_of_view_arcsec", "delta_mag", "include_missing_targets", "observation_epoch",
        "contamination_bands", "photometric_conversion", "contamination_model",
    }),
    f"{QUERY_SECTION}.settings.contamination_model": frozenset({"mode", "gaussian_fwhm_arcsec", "influence_sigma"}),
    f"{QUERY_SECTION}.settings.photometric_conversion": frozenset({
        "output_band", "conversion_method", "catalog", "filter_file", "phoenix_grid_path",
        "phoenix_grid", "grid_path", "apply_extinction", "extinction_rv",
    }),
    EXECUTION_SECTION: frozenset({"run_build", "run_query", "replace_running_pipeline"}),
}


def unknown_config_keys(data: Any, path: str = "") -> list[str]:
    """Return the dotted paths of keys PHOTO-CAT does not read."""
    allowed = KNOWN_CONFIG_KEYS.get(path)
    if (allowed is None or not isinstance(data, dict)):
        return []
    unknown: list[str] = []
    for key, value in data.items():
        dotted = f"{path}.{key}" if path else str(key)
        if (key in allowed):
            unknown.extend(unknown_config_keys(value, dotted))
        else:
            unknown.append(dotted)
    return unknown


@dataclass(frozen=True)
class BuildConfig:
    """Validated build/index settings with paths resolved against config.yaml."""

    input_catalog: str
    out_dir: str
    use_dask: bool
    calculate_separations: bool
    max_radius_arcsec: float
    chunk_size: int
    buffer_flush_interval: int
    usecolumns: list[str]
    source_id_column: str
    ra_column: str
    dec_column: str
    phot_g_mean_mag_column: str
    magnitude_columns: dict[str, str] = field(default_factory=dict)
    stellar_parameter_columns: dict[str, str] = field(default_factory=dict)
    astrometry_columns: dict[str, str] = field(default_factory=dict)


# Full-width-half-maximum to standard-deviation conversion factor, 2 * sqrt(2 * ln 2).
GAUSSIAN_FWHM_TO_SIGMA = 2.3548200450309493

# Supported contamination weighting models, in the order the GUI offers them.
CONTAMINATION_MODES = ("top_hat", "gaussian_psf")
# Models defined by a PSF width, and so the only ones with an influence radius.
PSF_MODEL_MODES = ("gaussian_psf",)


@dataclass(frozen=True)
class ContaminationModelConfig:
    """Validated query-side contamination weighting model."""

    mode: str = "top_hat"
    gaussian_fwhm_arcsec: float | None = None
    influence_sigma: float | None = None

    @property
    def sigma_arcsec(self) -> float | None:
        """Return the Gaussian standard deviation implied by the configured FWHM."""
        if (self.gaussian_fwhm_arcsec is None):
            return None
        return self.gaussian_fwhm_arcsec / GAUSSIAN_FWHM_TO_SIGMA

    @property
    def psf_extent_arcsec(self) -> float | None:
        """Return how far the PSF wings still reach, N_sigma * sigma.

        The extent is not configured directly: the user supplies a PSF FWHM and
        decides how many standard deviations of that PSF still matter, so the
        search radius follows the optics rather than an unrelated hand-set number.

        Only a PSF model has a PSF extent at all. top_hat ignores the FWHM
        and sigma count entirely, so stale values left in those fields must not
        widen its search: doing so pushed the radius past the index build radius
        and silently forced a full-catalogue neighbour recomputation per target.
        """
        if (self.mode not in PSF_MODEL_MODES):
            return None
        sigma = self.sigma_arcsec
        if (sigma is None or self.influence_sigma is None):
            return None
        return sigma * self.influence_sigma


@dataclass(frozen=True)
class PhotometricConversionConfig:
    """Validated opt-in conversion of catalogue flux into a chosen output band."""

    output_band: str
    conversion_method: str = "blackbody"
    filter_file: str | None = None
    catalog: str = "gaia_dr3"
    phoenix_grid_path: str | None = None
    apply_extinction: bool = False
    extinction_rv: float = 3.1


@dataclass(frozen=True)
class QueryConfig:
    """Validated query settings with paths resolved against config.yaml."""

    INDEX_DIR: str
    TARGETS_INPUT: str | None
    field_of_view_arcsec: float
    delta_mag: float
    targets: list[str | int]
    target_source_id_column: str
    include_missing_targets: bool = False
    contamination_model: ContaminationModelConfig = field(default_factory=ContaminationModelConfig)
    contamination_bands: list[str] = field(default_factory=lambda: ["gaia_g"])
    photometric_conversion: PhotometricConversionConfig | None = None
    observation_epoch: float | None = None
    target_epoch_column: str | None = None

    @property
    def uses_proper_motions(self) -> bool:
        """Return whether any target can be moved to an observation epoch."""
        return self.observation_epoch is not None or self.target_epoch_column is not None

    @property
    def aperture_radius_arcsec(self) -> float:
        """Return the legacy field-of-view setting using its physical aperture meaning."""
        return self.field_of_view_arcsec

    @property
    def effective_influence_radius_arcsec(self) -> float:
        """Return the outer neighbour radius: the aperture plus the PSF extent.

        A source at distance d from the aperture centre still spills flux into the
        aperture of radius R while its PSF wings reach the aperture edge, i.e. for
        d < R + N_sigma * sigma. The search therefore always encloses the whole
        aperture plus the PSF extent. top_hat has no PSF scale, so it searches the
        aperture itself.
        """
        extent = self.contamination_model.psf_extent_arcsec
        return self.field_of_view_arcsec if extent is None else self.field_of_view_arcsec + extent


@dataclass(frozen=True)
class ExecutionConfig:
    """Pipeline stage-selection settings independent from runtime resources."""

    run_build: bool
    run_query: bool
    replace_running_pipeline: bool


@dataclass(frozen=True)
class ConfigurationDocument:
    """One parsed configuration file and its immutable location context.

    ``data`` is retained only as the source document. Section readers return deep
    copies, so parsing and CLI-derived configuration cannot mutate the original
    loaded YAML mapping or leak state into a later load.
    """

    path: Path
    data: dict[str, Any]

    @property
    def directory(self) -> Path:
        """Return the directory that anchors config-relative paths."""
        return self.path.parent

    def section(self, section: str) -> dict[str, Any]:
        """Return an isolated copy of one supported configuration section."""
        if (section not in self.data):
            if (section in KNOWN_CONFIG_KEYS[""]):
                raise ValueError(f"config.yaml has no {section} section. Add it, or recreate config.yaml with the GUI.")
            raise ValueError(f"Unknown configuration section: {section}")

        return copy.deepcopy(require_mapping(self.data[section], f"Configuration section {section}"))


@dataclass(frozen=True)
class PipelineConfiguration:
    """All independently parsed PHOTO-CAT sections from one configuration file."""

    document: ConfigurationDocument
    build: BuildConfig
    query: QueryConfig
    execution: ExecutionConfig


def resolve_config_path(config_path: str | Path | None = None) -> Path:
    """Resolve explicit, environment, and project-default config locations."""
    return resolve_config_file_path(
        config_path,
        base_dir=PROJECT_DIR,
        default_path=ROOT_CONFIG_PATH,
        environment_path=os.environ.get("PHOTO_CAT_CONFIG"),
    )


def read_config_file(config_path: Path) -> dict[str, Any]:
    """Read a YAML mapping from ``config_path`` without creating runtime resources."""
    if (not config_path.is_file()):
        raise FileNotFoundError(f"config.yaml was not found here: {config_path}")

    try:
        with config_path.open("r", encoding="utf-8") as file:
            config = yaml.safe_load(file) or {}
    except yaml.YAMLError as error:
        raise ValueError(f"config.yaml contains invalid YAML: {config_path}") from error

    if (not isinstance(config, dict)):
        raise ValueError(f"config.yaml must contain a YAML mapping at the top level: {config_path}")

    return config


def load_configuration_document(config_path: str | Path | None = None) -> ConfigurationDocument:
    """Load one YAML document without validating inputs or creating output folders."""
    resolved_path = resolve_config_path(config_path)
    data = read_config_file(resolved_path)
    unknown = unknown_config_keys(data)
    if (unknown):
        logger.warning(
            "config.yaml contains setting(s) PHOTO-CAT does not use, so they have no effect; "
            "check them for typos: %s",
            ", ".join(unknown),
        )
    return ConfigurationDocument(resolved_path, data)


def require_mapping(value: Any, label: str) -> dict[str, Any]:
    """Return a mapping value or explain which configuration path is malformed."""
    if (value is None):
        return {}

    if (not isinstance(value, dict)):
        raise ValueError(f"{label} must be a YAML mapping.")

    return value


def reject_non_text(value: Any, label: str) -> None:
    """str() would turn true, [a, b], or .nan into a plausible-looking name or folder."""
    if (isinstance(value, (bool, list, tuple, dict, set)) or (isinstance(value, float) and not math.isfinite(value))):
        raise ValueError(f"{label} must be a single name or path, not {value!r}.")


def require_text(value: Any, label: str, default: str | None = None) -> str:
    """Return a non-empty text configuration value."""
    if (value is None):
        if (default is None):
            raise ValueError(f"{label} cannot be empty.")
        value = default

    reject_non_text(value, label)

    text = str(value).strip()
    if (text == ""):
        raise ValueError(f"{label} cannot be empty.")

    return text


def parse_bool(value: Any, label: str, default: bool) -> bool:
    """Parse a strict boolean while accepting YAML and common CLI text forms."""
    if (value is None):
        return default

    if (isinstance(value, bool)):
        return value

    if (isinstance(value, str)):
        normalized = value.strip().lower()
        if (normalized in {"true", "yes", "1", "on"}):
            return True
        if (normalized in {"false", "no", "0", "off"}):
            return False

    raise ValueError(f"{label} must be true or false.")


def parse_float(
    value: Any,
    label: str,
    default: float,
    *,
    minimum: float | None = None,
    exclusive_minimum: bool = False,
    maximum: float | None = None,
) -> float:
    """Parse a finite numeric setting and optionally enforce a lower bound."""
    if (value is None):
        return default

    if (isinstance(value, bool)):
        raise ValueError(f"{label} must be a number, not {value}.")

    try:
        result = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be a number.") from error

    if (not math.isfinite(result)):
        raise ValueError(f"{label} must be a finite number.")

    if (minimum is not None):
        below_minimum = result <= minimum if (exclusive_minimum) else result < minimum
        if (below_minimum):
            comparison = f"greater than {minimum}" if (exclusive_minimum) else f"at least {minimum}"
            raise ValueError(f"{label} must be {comparison}.")

    if (maximum is not None and result > maximum):
        raise ValueError(f"{label} must be at most {maximum}.")

    return result


def parse_positive_int(value: Any, label: str, default: int) -> int:
    """Parse a positive integer without silently truncating decimal values."""
    if (value is None):
        return default

    if (isinstance(value, bool)):
        raise ValueError(f"{label} must be a positive integer.")

    try:
        numeric_value = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be a positive integer.") from error

    if (not math.isfinite(numeric_value) or not numeric_value.is_integer()):
        raise ValueError(f"{label} must be a positive integer.")

    result = int(numeric_value)
    if (result <= 0):
        raise ValueError(f"{label} must be a positive integer.")

    return result


def resolve_path(path_value: str | None, config_dir: Path, label: str = "A path setting") -> str | None:
    """Resolve a user path relative to the directory containing ``config.yaml``."""
    reject_non_text(path_value, label)
    resolved_path = resolve_user_path(path_value, config_dir)
    return (None if (resolved_path is None) else str(resolved_path))


def resolve_required_path(path_value: str | None, label: str, config_dir: Path) -> str:
    """Resolve a required path without touching the filesystem beyond path normalization."""
    resolved_path = resolve_path(path_value, config_dir, label)
    if (resolved_path is None):
        raise ValueError(f"{label} cannot be empty.")

    return resolved_path


def require_file(path_value: str | None, label: str) -> str | None:
    """Return an existing file path or raise a direct user-facing error."""
    required_path = require_existing_file((None if (path_value is None) else Path(path_value)), label)
    return (None if (required_path is None) else str(required_path))


def validate_output_directory(path_value: str, label: str) -> str:
    """Reject output paths that already point to a regular file."""
    return str(validate_directory_target(Path(path_value), label))


def column_name(columns: dict[str, Any], legacy_usecolumns: list[Any], key: str, index: int, default: str) -> str:
    """Resolve one catalogue column name from the modern mapping, legacy list, or default."""
    if (columns.get(key) is not None):
        return require_text(columns[key], f"build_neighbors_index.io.columns.{key}")

    if (len(legacy_usecolumns) > index and legacy_usecolumns[index] is not None):
        return require_text(legacy_usecolumns[index], f"build_neighbors_index.io.usecolumns[{index}]")

    return default


def validate_columns(columns: list[str]) -> None:
    """Require distinct, non-empty catalogue column names."""
    if (any(column == "" for column in columns)):
        raise ValueError("Catalog column names cannot be empty.")

    if (len(set(columns)) != len(columns)):
        raise ValueError("Catalog source_id, ra, dec, and phot_g_mean_mag columns must be different.")


def parse_text_mapping(value: Any, label: str) -> dict[str, str]:
    """Parse a YAML mapping whose keys and values must be non-empty text."""
    if (value is None):
        return {}
    mapping = require_mapping(value, label)
    parsed: dict[str, str] = {}
    for key, item in mapping.items():
        parsed[require_text(key, f"{label} key")] = require_text(item, f"{label}.{key}")
    return parsed


def parse_astrometry_columns(value: Any, label: str) -> dict[str, str]:
    """Parse the optional proper-motion map: pmra, pmdec, and ref_epoch together.

    ``ref_epoch`` names a per-row epoch column, or gives one Julian year (for example
    2016.0 for Gaia DR3) that applies to the whole catalogue.
    """
    columns = parse_text_mapping(value, label)
    if (not columns):
        return {}
    unknown = sorted(set(columns) - set(ASTROMETRY_KEYS))
    if (unknown):
        raise ValueError(
            f"{label} has unknown keys: {', '.join(unknown)}. Allowed keys: {', '.join(ASTROMETRY_KEYS)}."
        )
    missing = [key for key in ASTROMETRY_KEYS if key not in columns]
    if (missing):
        raise ValueError(
            f"{label} needs pmra, pmdec, and ref_epoch together; missing: {', '.join(missing)}. "
            "Set ref_epoch to a column name or to one Julian year such as 2016.0 (Gaia DR3)."
        )
    fixed_epoch = constant_epoch(columns["ref_epoch"])
    if (fixed_epoch is None and constant_epoch(columns["ref_epoch"].replace(",", ".")) is not None):
        raise ValueError(
            f"{label}.ref_epoch {columns['ref_epoch']!r} looks like a year with a decimal comma; "
            "write it with a dot, for example 2016.0."
        )
    if (fixed_epoch is not None):
        columns["ref_epoch"] = repr(parse_epoch(fixed_epoch, f"{label}.ref_epoch"))
    read_columns = [columns["pmra"], columns["pmdec"]] + ([] if (fixed_epoch is not None) else [columns["ref_epoch"]])
    if (len(set(read_columns)) != len(read_columns)):
        raise ValueError(f"{label} must name a different catalog column for each of pmra, pmdec, and ref_epoch.")
    return {key: columns[key] for key in ASTROMETRY_KEYS}


def parse_optional_epoch(value: Any, label: str) -> float | None:
    """Parse an optional decimal Julian year; empty means no propagation."""
    if (value is None or (isinstance(value, str) and value.strip() == "")):
        return None
    return parse_epoch(value, label)


def normalize_magnitude_columns(
    configured_columns: dict[str, str],
    phot_g_mean_mag_column: str,
) -> dict[str, str]:
    """Return a band-to-catalogue-column map with a stable Gaia-G default."""
    magnitude_columns = {"gaia_g": phot_g_mean_mag_column}
    magnitude_columns.update(configured_columns)

    for band in magnitude_columns:
        if (band.strip() == ""):
            raise ValueError("build_neighbors_index.io.magnitude_columns band names cannot be empty.")

    return magnitude_columns


def parse_contamination_model(settings: dict[str, Any]) -> ContaminationModelConfig:
    """Parse opt-in aperture/PSF-style weighting settings for query flux metrics."""
    raw_model = settings.get("contamination_model")
    if (raw_model is None):
        return ContaminationModelConfig()
    model = require_mapping(raw_model, f"{QUERY_SECTION}.settings.contamination_model")
    mode = require_text(model.get("mode"), f"{QUERY_SECTION}.settings.contamination_model.mode", "top_hat")
    normalized_mode = mode.lower().replace("-", "_")
    if (normalized_mode not in CONTAMINATION_MODES):
        raise ValueError(
            "query_contamination_from_index.settings.contamination_model.mode "
            f"must be one of: {', '.join(CONTAMINATION_MODES)}."
        )

    gaussian_fwhm_arcsec = None
    if (model.get("gaussian_fwhm_arcsec") is not None):
        gaussian_fwhm_arcsec = parse_float(
            model.get("gaussian_fwhm_arcsec"),
            f"{QUERY_SECTION}.settings.contamination_model.gaussian_fwhm_arcsec",
            0.0,
            minimum=0.0,
            exclusive_minimum=True,
        )

    influence_sigma = None
    if (model.get("influence_sigma") is not None):
        influence_sigma = parse_float(
            model.get("influence_sigma"),
            f"{QUERY_SECTION}.settings.contamination_model.influence_sigma",
            0.0,
            minimum=0.0,
            exclusive_minimum=True,
        )

    if (normalized_mode == "gaussian_psf"):
        if (gaussian_fwhm_arcsec is None):
            raise ValueError(
                "query_contamination_from_index.settings.contamination_model.gaussian_fwhm_arcsec "
                "is required when mode is gaussian_psf."
            )
        if (influence_sigma is None):
            raise ValueError(
                "query_contamination_from_index.settings.contamination_model.influence_sigma "
                "is required when mode is gaussian_psf. It sets how many PSF standard "
                "deviations of leakage are still counted."
            )

    return ContaminationModelConfig(
        mode=normalized_mode,
        gaussian_fwhm_arcsec=gaussian_fwhm_arcsec,
        influence_sigma=influence_sigma,
    )


def parse_photometric_conversion(
    settings: dict[str, Any], config_dir: Path
) -> PhotometricConversionConfig | None:
    """Parse the opt-in catalogue-to-output-band flux conversion settings."""
    from .photometry.catalogs import CATALOGS
    from .photometry.conversion import METHOD_GAIA_EMPIRICAL, SUPPORTED_CONVERSION_METHODS
    from .photometry.library import normalized_band_key
    from .photometry.transformations import require_transformation

    raw = settings.get("photometric_conversion")
    if (raw is None):
        return None
    conversion = require_mapping(raw, f"{QUERY_SECTION}.settings.photometric_conversion")

    output_band = require_text(
        conversion.get("output_band"),
        f"{QUERY_SECTION}.settings.photometric_conversion.output_band",
    )
    method = require_text(
        conversion.get("conversion_method"),
        f"{QUERY_SECTION}.settings.photometric_conversion.conversion_method",
        "blackbody",
    ).lower()
    if (method not in SUPPORTED_CONVERSION_METHODS):
        supported = ", ".join(SUPPORTED_CONVERSION_METHODS)
        raise ValueError(
            "query_contamination_from_index.settings.photometric_conversion.conversion_method "
            f"must be one of: {supported}."
        )

    catalog = require_text(
        conversion.get("catalog"),
        f"{QUERY_SECTION}.settings.photometric_conversion.catalog",
        "gaia_dr3",
    ).lower().replace("-", "_")
    if (catalog not in CATALOGS):
        available = ", ".join(sorted(CATALOGS))
        raise ValueError(
            "query_contamination_from_index.settings.photometric_conversion.catalog "
            f"must be one of: {available}."
        )

    filter_file = resolve_path(
        conversion.get("filter_file"), config_dir, f"{QUERY_SECTION}.settings.photometric_conversion.filter_file"
    )
    if (normalized_band_key(output_band) == "custom" and filter_file is None):
        raise ValueError(
            "query_contamination_from_index.settings.photometric_conversion.filter_file "
            "is required when output_band is custom."
        )

    # Fail here rather than after the index is loaded: whether a published relation
    # covers the requested band is known from the config alone.
    if (method == METHOD_GAIA_EMPIRICAL):
        require_transformation(output_band, catalog)

    grid_value = conversion.get("phoenix_grid_path")
    if grid_value is None:
        # Accept concise spellings used by early development configurations.
        grid_value = conversion.get("phoenix_grid", conversion.get("grid_path"))
    phoenix_grid_path = resolve_path(
        grid_value, config_dir, f"{QUERY_SECTION}.settings.photometric_conversion.phoenix_grid_path"
    )
    apply_extinction = parse_bool(
        conversion.get("apply_extinction"),
        f"{QUERY_SECTION}.settings.photometric_conversion.apply_extinction",
        False,
    )
    extinction_rv = parse_float(
        conversion.get("extinction_rv"),
        f"{QUERY_SECTION}.settings.photometric_conversion.extinction_rv",
        3.1,
        minimum=0.0,
        exclusive_minimum=True,
    )

    return PhotometricConversionConfig(
        output_band=output_band,
        conversion_method=method,
        filter_file=filter_file,
        catalog=catalog,
        phoenix_grid_path=phoenix_grid_path,
        apply_extinction=apply_extinction,
        extinction_rv=extinction_rv,
    )


def parse_contamination_bands(settings: dict[str, Any]) -> list[str]:
    """Parse requested result bands while keeping Gaia-G as the default metric."""
    raw_bands = settings.get("contamination_bands")
    if (raw_bands is None):
        return ["gaia_g"]
    if (not isinstance(raw_bands, list)):
        raise ValueError("query_contamination_from_index.settings.contamination_bands must be a list.")
    bands = [require_text(item, "query_contamination_from_index.settings.contamination_bands[]") for item in raw_bands]
    if (not bands):
        raise ValueError("query_contamination_from_index.settings.contamination_bands cannot be empty.")
    return bands


def load_build_config(section_config: dict[str, Any], config_dir: Path) -> BuildConfig:
    """Parse a build config without checking files or creating output directories."""
    io = require_mapping(section_config.get("io"), f"{BUILD_SECTION}.io")
    settings = require_mapping(section_config.get("settings"), f"{BUILD_SECTION}.settings")

    columns = require_mapping(io.get("columns"), f"{BUILD_SECTION}.io.columns")
    legacy_usecolumns = io.get("usecolumns") or []
    if (not isinstance(legacy_usecolumns, list)):
        raise ValueError("build_neighbors_index.io.usecolumns must be a list when provided.")

    source_id_column = column_name(columns, legacy_usecolumns, "source_id", 0, "source_id")
    ra_column = column_name(columns, legacy_usecolumns, "ra", 1, "ra")
    dec_column = column_name(columns, legacy_usecolumns, "dec", 2, "dec")
    phot_g_mean_mag_column = column_name(columns, legacy_usecolumns, "phot_g_mean_mag", 3, "phot_g_mean_mag")
    magnitude_columns = normalize_magnitude_columns(
        parse_text_mapping(io.get("magnitude_columns"), f"{BUILD_SECTION}.io.magnitude_columns"),
        phot_g_mean_mag_column,
    )
    stellar_parameter_columns = parse_text_mapping(
        io.get("stellar_parameter_columns", io.get("phoenix_parameter_columns")),
        f"{BUILD_SECTION}.io.stellar_parameter_columns",
    )
    astrometry_columns = parse_astrometry_columns(
        io.get("astrometry_columns"),
        f"{BUILD_SECTION}.io.astrometry_columns",
    )
    usecolumns = [source_id_column, ra_column, dec_column, phot_g_mean_mag_column]
    validate_columns(usecolumns)
    reused = sorted(
        {column for key, column in astrometry_columns.items() if (key != "ref_epoch" or constant_epoch(column) is None)}
        & (set(usecolumns) | set(magnitude_columns.values()) | set(stellar_parameter_columns.values()))
    )
    if (reused):
        raise ValueError(
            f"{BUILD_SECTION}.io.astrometry_columns reuses catalog column(s) already mapped to another "
            f"quantity: {', '.join(reused)}. Map pmra, pmdec, and ref_epoch to their own columns."
        )

    return BuildConfig(
        input_catalog=resolve_required_path(
            io.get("input_catalog"),
            "build_neighbors_index.io.input_catalog",
            config_dir,
        ),
        out_dir=resolve_required_path(io.get("out_dir"), "build_neighbors_index.io.out_dir", config_dir),
        use_dask=parse_bool(settings.get("use_dask"), "build_neighbors_index.settings.use_dask", True),
        calculate_separations=parse_bool(
            settings.get("calculate_separations"),
            "build_neighbors_index.settings.calculate_separations",
            False,
        ),
        max_radius_arcsec=parse_float(
            settings.get("max_radius_arcsec"),
            "build_neighbors_index.settings.max_radius_arcsec",
            120.0,
            minimum=0.0,
            exclusive_minimum=True,
            maximum=648000.0,
        ),
        chunk_size=parse_positive_int(settings.get("chunk_size"), "build_neighbors_index.settings.chunk_size", 10000),
        buffer_flush_interval=parse_positive_int(
            settings.get("buffer_flush_interval"),
            "build_neighbors_index.settings.buffer_flush_interval",
            200,
        ),
        usecolumns=usecolumns,
        source_id_column=source_id_column,
        ra_column=ra_column,
        dec_column=dec_column,
        phot_g_mean_mag_column=phot_g_mean_mag_column,
        magnitude_columns=magnitude_columns,
        stellar_parameter_columns=stellar_parameter_columns,
        astrometry_columns=astrometry_columns,
    )


def validate_build_config_runtime(config: BuildConfig) -> BuildConfig:
    """Validate build filesystem inputs after pure parsing has already succeeded."""
    input_catalog = require_file(config.input_catalog, "input_catalog")
    if (input_catalog is None):
        raise RuntimeError("Build input catalog unexpectedly resolved to None.")

    return replace(
        config,
        input_catalog=input_catalog,
        out_dir=validate_output_directory(config.out_dir, "build_neighbors_index.io.out_dir"),
    )


def load_query_config(section_config: dict[str, Any], config_dir: Path) -> QueryConfig:
    """Parse a query config without checking target files or opening an index."""
    io = require_mapping(section_config.get("io"), f"{QUERY_SECTION}.io")
    settings = require_mapping(section_config.get("settings"), f"{QUERY_SECTION}.settings")

    targets_input = resolve_path(io.get("TARGETS_INPUT"), config_dir, f"{QUERY_SECTION}.io.TARGETS_INPUT")
    targets = io.get("targets") or []
    if (not isinstance(targets, list)):
        raise ValueError("query_contamination_from_index.io.targets must be a list.")

    if (targets_input is None and not targets):
        raise ValueError("No targets were configured. Set TARGETS_INPUT to a CSV file, or set targets to a list.")

    aperture_radius_arcsec = parse_float(
        settings.get("field_of_view_arcsec"),
        "query_contamination_from_index.settings.field_of_view_arcsec",
        47.0,
        minimum=0.0,
        exclusive_minimum=True,
        maximum=648000.0,
    )
    config = QueryConfig(
        INDEX_DIR=resolve_required_path(io.get("INDEX_DIR"), "query_contamination_from_index.io.INDEX_DIR", config_dir),
        TARGETS_INPUT=targets_input,
        field_of_view_arcsec=aperture_radius_arcsec,
        delta_mag=parse_float(
            settings.get("delta_mag"),
            "query_contamination_from_index.settings.delta_mag",
            5.0,
            minimum=-100.0,
            maximum=100.0,
        ),
        targets=copy.deepcopy(targets),
        target_source_id_column=require_text(
            io.get("target_source_id_column"),
            "query_contamination_from_index.io.target_source_id_column",
            "source_id",
        ),
        include_missing_targets=parse_bool(
            settings.get("include_missing_targets"),
            "query_contamination_from_index.settings.include_missing_targets",
            False,
        ),
        contamination_model=parse_contamination_model(settings),
        contamination_bands=parse_contamination_bands(settings),
        photometric_conversion=parse_photometric_conversion(settings, config_dir),
        observation_epoch=parse_optional_epoch(
            settings.get("observation_epoch"),
            f"{QUERY_SECTION}.settings.observation_epoch",
        ),
        target_epoch_column=(
            None if (io.get("target_epoch_column") in (None, ""))
            else require_text(io.get("target_epoch_column"), f"{QUERY_SECTION}.io.target_epoch_column")
        ),
    )
    if (config.target_epoch_column is not None and config.target_epoch_column == config.target_source_id_column):
        raise ValueError(
            f"{QUERY_SECTION}.io.target_epoch_column must differ from target_source_id_column "
            f"({config.target_source_id_column}): it names the column holding each target's observation epoch."
        )
    return config


def validate_query_config_runtime(config: QueryConfig) -> QueryConfig:
    """Validate query target inputs after pure parsing and resolution succeed."""
    targets_input = require_file(config.TARGETS_INPUT, "TARGETS_INPUT")
    conversion = config.photometric_conversion
    if (conversion is not None and conversion.filter_file is not None):
        filter_file = require_file(conversion.filter_file, "photometric_conversion.filter_file")
        conversion = replace(conversion, filter_file=filter_file)
    return replace(
        config,
        TARGETS_INPUT=targets_input,
        photometric_conversion=conversion,
    )


def load_execution_config(section_config: dict[str, Any]) -> ExecutionConfig:
    """Create a validated ``ExecutionConfig`` from the execution section."""
    return ExecutionConfig(
        run_build=parse_bool(section_config.get("run_build"), "execution.run_build", True),
        run_query=parse_bool(section_config.get("run_query"), "execution.run_query", True),
        replace_running_pipeline=parse_bool(
            section_config.get("replace_running_pipeline"),
            "execution.replace_running_pipeline",
            True,
        ),
    )


def load_config_from_document(
    section: str,
    document: ConfigurationDocument,
    *,
    validate_runtime: bool = True,
) -> BuildConfig | QueryConfig | ExecutionConfig:
    """Parse one isolated section from a document and optionally validate runtime inputs."""
    section_config = document.section(section)

    if (section == BUILD_SECTION):
        build_config = load_build_config(section_config, document.directory)
        return validate_build_config_runtime(build_config) if validate_runtime else build_config

    if (section == QUERY_SECTION):
        query_config = load_query_config(section_config, document.directory)
        return validate_query_config_runtime(query_config) if validate_runtime else query_config

    if (section == EXECUTION_SECTION):
        return load_execution_config(section_config)

    raise ValueError(f"Unsupported configuration section: {section}")


def load_config(
    section: str,
    config_path: str | Path | None = None,
    *,
    validate_runtime: bool = True,
) -> BuildConfig | QueryConfig | ExecutionConfig:
    """Load one supported section without leaking mutable state across loads."""
    document = load_configuration_document(config_path)
    return load_config_from_document(section, document, validate_runtime=validate_runtime)


def load_pipeline_configuration(
    config_path: str | Path | None = None,
    *,
    validate_runtime: bool = True,
) -> PipelineConfiguration:
    """Parse all supported sections from one YAML document with a shared path context."""
    document = load_configuration_document(config_path)
    build = load_config_from_document(BUILD_SECTION, document, validate_runtime=validate_runtime)
    query = load_config_from_document(QUERY_SECTION, document, validate_runtime=validate_runtime)
    execution = load_config_from_document(EXECUTION_SECTION, document, validate_runtime=validate_runtime)

    if (not isinstance(build, BuildConfig) or not isinstance(query, QueryConfig) or not isinstance(execution, ExecutionConfig)):
        raise RuntimeError("Failed to assemble the PHOTO-CAT pipeline configuration.")

    return PipelineConfiguration(document, build, query, execution)
