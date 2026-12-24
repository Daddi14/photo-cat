# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Central path-resolution and filesystem policy for PHOTO-CAT runtime code."""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Final

from .index_manifest import INDEX_MANIFEST_FILENAME


INDEX_REQUIRED_FILENAMES: Final[tuple[str, ...]] = (
    INDEX_MANIFEST_FILENAME,
    "offsets.npy",
    "neighbors_ids.bin",
    "ra.npy",
    "dec.npy",
    "phot_g_mean_mag.npy",
    "real_ids_int.npy",
    "special_ids.npz",
    "numeric_real_ids_sorted.npy",
    "numeric_internal_ids_sorted.npy",
)


@dataclass(frozen=True)
class IndexPaths:
    """Resolved paths for one completed PHOTO-CAT neighbour index."""

    root: Path
    offsets: Path
    neighbors_ids: Path
    ra: Path
    dec: Path
    phot_g_mean_mag: Path
    real_ids_int: Path
    special_ids: Path
    numeric_real_ids_sorted: Path
    numeric_internal_ids_sorted: Path
    manifest: Path
    neighbors_seps: Path
    output_dir: Path


def resolve_user_path(path_value: str | Path | None, base_dir: Path) -> Path | None:
    """Resolve a user-supplied path relative to an explicit base directory.

    Empty values resolve to ``None``. The caller owns policy such as whether a
    missing value is allowed or whether the resulting path must already exist.
    """
    if (path_value is None):
        return None

    path_text = str(path_value).strip()
    if (path_text == ""):
        return None

    path = Path(os.path.expanduser(path_text))
    if (not path.is_absolute()):
        path = base_dir / path

    return path.resolve()


def resolve_config_file_path(
    config_path: str | Path | None,
    *,
    base_dir: Path,
    default_path: Path,
    environment_path: str | None = None,
) -> Path:
    """Resolve explicit, environment, and default configuration locations in order."""
    selected_path: str | Path
    if (config_path is not None):
        selected_path = config_path
    elif (environment_path is not None and environment_path.strip() != ""):
        selected_path = environment_path
    else:
        selected_path = default_path

    resolved_path = resolve_user_path(selected_path, base_dir)
    if (resolved_path is None):
        raise ValueError("Configuration path cannot be empty.")

    return resolved_path


def require_existing_file(path: Path | None, label: str) -> Path | None:
    """Return an existing file path or raise a direct user-facing error."""
    if (path is None):
        return None

    if (not path.is_file()):
        raise FileNotFoundError(
            f"{label} was not found: {path}\n"
            "Check config.yaml and use / in paths, even on Windows."
        )

    return path


def not_utf8_message(path: str | Path, label: str) -> str:
    """Explain how to fix a CSV file that is not UTF-8 text."""
    return (
        f"{label} is not a UTF-8 text CSV file: {path}\n"
        "Save it again as CSV UTF-8 (comma separated), for example from Excel with "
        "File > Save As > CSV UTF-8, or export it as CSV from TOPCAT."
    )


def read_csv_header(path: str | Path, label: str) -> list[str]:
    """Read a CSV header, with a clear error for empty, binary, or non-UTF-8 files."""
    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as file:
            header = next(csv.reader(file), None)
    except UnicodeDecodeError as error:
        raise ValueError(not_utf8_message(path, label)) from error
    except csv.Error as error:
        raise ValueError(f"{label} is not a text CSV file: {path}\n{error}") from error
    if (header is None):
        raise ValueError(f"{label} is empty: {path}")
    return [str(column).strip() for column in header]


def separator_hint(header: list[str]) -> str:
    """Point at a semicolon or tab separated file, which reads as one long column name."""
    if (len(header) == 1 and (";" in header[0] or "\t" in header[0])):
        separator = "semicolons" if (";" in header[0]) else "tabs"
        return (
            f"\n\nThe header looks separated by {separator}, but PHOTO-CAT reads comma-separated "
            "CSV files. Save the file again as CSV with commas, and dots as decimal separators."
        )
    return ""


def check_csv_rows(path: str | Path, label: str, field_count: int, max_examples: int = 5) -> None:
    """Reject rows with more or fewer fields than the header.

    pandas silently drops extra fields when it reads selected columns, so a value
    written with a decimal comma (12,5) would shift the rest of its row into the
    wrong columns. pyarrow tokenizes every row without converting any value.
    """
    import pyarrow as pa
    from pyarrow import csv as pa_csv

    examples: list[str] = []
    bad_rows = 0

    def remember(row: Any) -> str:
        nonlocal bad_rows
        bad_rows += 1
        if (len(examples) < max_examples):
            where = "" if (row.number is None) else f"line {row.number + 1}: "
            examples.append(f"- {where}{row.actual_columns} fields: {str(row.text)[:120]}")
        return "skip"

    names = [f"c{index}" for index in range(field_count)]
    try:
        reader = pa_csv.open_csv(
            str(path),
            read_options=pa_csv.ReadOptions(column_names=names, skip_rows=1),
            parse_options=pa_csv.ParseOptions(invalid_row_handler=remember, newlines_in_values=True),
            convert_options=pa_csv.ConvertOptions(include_columns=names[:1], column_types={names[0]: pa.binary()}),
        )
        for _batch in reader:
            pass
    except pa.ArrowInvalid as error:
        if ("empty" in str(error).lower()):
            return
        raise ValueError(f"{label} could not be parsed as CSV: {path}\n{error}") from error
    if (bad_rows):
        raise ValueError(
            f"{label} has {bad_rows} row(s) whose number of fields differs from the header "
            f"({field_count} columns), so their values would land in the wrong columns. This "
            "usually comes from a decimal comma (12,5) or a comma inside an unquoted value: use a "
            "dot as the decimal separator and put quotes around text that contains commas.\n"
            f"File: {path}\n" + "\n".join(examples)
        )


def validate_directory_target(path: Path, label: str) -> Path:
    """Reject a configured directory path that is already occupied by a file."""
    if (path.exists() and not path.is_dir()):
        raise ValueError(
            f"{label} must be a directory, but it points to an existing file:\n{path}\n\n"
            "Choose a new output folder or remove/rename the conflicting file."
        )

    return path


def ensure_directory(path: str | Path, label: str) -> Path:
    """Create a validated runtime directory after configuration parsing has completed."""
    directory = validate_directory_target(Path(path), label)

    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise OSError(f"Could not create {label}: {directory}") from error

    return directory


def index_paths(index_dir: str | Path) -> IndexPaths:
    """Return named index paths without performing filesystem validation."""
    root = Path(index_dir).expanduser().resolve()
    return IndexPaths(
        root=root,
        offsets=root / "offsets.npy",
        neighbors_ids=root / "neighbors_ids.bin",
        ra=root / "ra.npy",
        dec=root / "dec.npy",
        phot_g_mean_mag=root / "phot_g_mean_mag.npy",
        real_ids_int=root / "real_ids_int.npy",
        special_ids=root / "special_ids.npz",
        numeric_real_ids_sorted=root / "numeric_real_ids_sorted.npy",
        numeric_internal_ids_sorted=root / "numeric_internal_ids_sorted.npy",
        manifest=root / INDEX_MANIFEST_FILENAME,
        neighbors_seps=root / "neighbors_seps.bin",
        output_dir=root / "results",
    )


def validate_index_paths(paths: IndexPaths) -> IndexPaths:
    """Validate an index directory and all files required by query execution."""
    if (not paths.root.exists()):
        raise FileNotFoundError(
            "Query index folder was not found.\n\n"
            f"Selected index folder:\n{paths.root}\n\n"
            "Run the build step first, or select the correct Output/index folder."
        )

    if (not paths.root.is_dir()):
        raise ValueError(
            "Query index folder must be a directory, but it points to a file.\n\n"
            f"Selected path:\n{paths.root}"
        )

    missing_files = [name for name in INDEX_REQUIRED_FILENAMES if (not (paths.root / name).is_file())]
    if (missing_files):
        raise FileNotFoundError(
            "Query index folder is not ready.\n\n"
            f"Selected index folder:\n{paths.root}\n\n"
            "Missing required index files:\n"
            + "\n".join(f"- {name}" for name in missing_files)
            + "\n\nRun the build step first, or select the correct Output/index folder."
        )

    return paths


def ensure_query_output_directory(paths: IndexPaths) -> Path:
    """Create the query-result directory while rejecting file path conflicts."""
    if (paths.output_dir.exists() and not paths.output_dir.is_dir()):
        raise ValueError(
            "Query results output path must be a directory, but it points to a file.\n\n"
            f"Conflicting path:\n{paths.output_dir}\n\n"
            "Remove/rename the file or select a different index folder."
        )

    return ensure_directory(paths.output_dir, "query results output folder")


def query_output_json_path(
    paths: IndexPaths,
    targets_input: str | None,
    field_of_view_arcsec: float,
    delta_mag: float,
    *,
    now: datetime | None = None,
) -> Path:
    """Build a timestamped query-result path within the controlled output directory."""
    output_dir = ensure_query_output_directory(paths)
    timestamp = (now or datetime.now()).strftime("%Y%m%d_%H%M%S_%f")
    target_name = Path(targets_input).stem if (targets_input is not None) else "manual_targets"
    filename = f"{target_name}_FoV{int(field_of_view_arcsec)}_dmag{int(delta_mag)}_{timestamp}.json"
    return output_dir / filename
