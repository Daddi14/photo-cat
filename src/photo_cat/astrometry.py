# SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors
# SPDX-License-Identifier: GPL-3.0-only
"""Proper-motion propagation of catalogue positions to an observation epoch.

Positions move along a straight line in space with no radial motion: the direction
at epoch ``t`` is ``r0 + (t - t0) * (pmra * p + pmdec * q)``, normalized, where ``p``
and ``q`` are the local east and north unit vectors. This is exact for zero radial
velocity, works through the celestial poles, and needs nothing beyond the proper
motions and their reference epoch. Annual parallax, the perspective acceleration
caused by radial velocity, and proper-motion uncertainties are not modelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import numpy as np
import pandas as pd


ASTROMETRY_KEYS: Final[tuple[str, ...]] = ("pmra", "pmdec", "ref_epoch")
ASTROMETRY_ARRAY_FILES: Final[dict[str, str]] = {key: f"{key}.npy" for key in ASTROMETRY_KEYS}
# Barnard's star, the fastest known, moves about 10400 mas/yr. Larger values mean
# the column is not in mas/yr (for example micro-arcseconds per year).
MAX_PROPER_MOTION_MAS_YR: Final[float] = 20000.0
# Decimal Julian years. The range rejects MJD/JD values typed by mistake.
MIN_EPOCH_YEAR: Final[float] = 1800.0
MAX_EPOCH_YEAR: Final[float] = 2300.0
_MAS_TO_RAD: Final[float] = np.deg2rad(1.0 / 3.6e6)
# Cell text that means "no value", as written by common catalogue tools.
MISSING_TEXT: Final[frozenset[str]] = frozenset({"", "nan", "null", "none", "na", "n/a", "--"})


def epoch_is_valid(value: float) -> bool:
    """Return whether a value is a plausible decimal Julian year."""
    return bool(np.isfinite(value) and MIN_EPOCH_YEAR <= value <= MAX_EPOCH_YEAR)


def _without_julian_prefix(value: Any) -> Any:
    """Accept the usual J notation of Julian years: J2016.0 is 2016.0."""
    if (isinstance(value, str)):
        text = value.strip()
        return text[1:] if (text[:1] in ("J", "j")) else text
    return value


def parse_epoch(value: Any, label: str) -> float:
    """Parse one decimal Julian year, rejecting text, MJD/JD values, and NaN."""
    try:
        epoch = float(_without_julian_prefix(value))
    except (TypeError, ValueError) as error:
        raise ValueError(f"{label} must be a decimal Julian year such as 2016.0, not {value!r}.") from error
    if (not epoch_is_valid(epoch)):
        raise ValueError(
            f"{label} must be a decimal Julian year between {MIN_EPOCH_YEAR:.0f} and {MAX_EPOCH_YEAR:.0f} "
            f"(for example 2016.0 or 2029.5), not {value!r}. MJD and JD values are not accepted."
        )
    return epoch


def constant_epoch(value: str) -> float | None:
    """Return the fixed catalogue epoch written as ``ref_epoch=2016.0``, or None for a column name."""
    try:
        return float(_without_julian_prefix(value))
    except (TypeError, ValueError):
        return None


def column_numbers(raw: pd.Series, *, julian: bool = False) -> tuple[pd.Series, pd.Series]:
    """Convert a catalogue column to float64 and flag cells holding text that is not a number.

    Empty cells and the usual missing-value words (NaN, null, ...) become NaN and are
    not flagged. ``julian`` also accepts epochs written as J2016.0.
    """
    if (pd.api.types.is_numeric_dtype(raw)):
        return pd.to_numeric(raw, errors="coerce").astype(np.float64), pd.Series(False, index=raw.index)
    text = raw.astype(str).str.strip()
    missing = raw.isna() | text.str.lower().isin(MISSING_TEXT)
    if (julian):
        text = text.str.replace(r"^[Jj]", "", regex=True)
    numbers = pd.to_numeric(text, errors="coerce").astype(np.float64)
    return numbers.where(~missing), numbers.isna() & ~missing


def propagate_positions(
    ra_deg: np.ndarray,
    dec_deg: np.ndarray,
    pmra_mas_yr: np.ndarray,
    pmdec_mas_yr: np.ndarray,
    ref_epoch: np.ndarray,
    epoch: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Move positions from their reference epoch to ``epoch``.

    ``pmra`` already includes the cos(dec) factor (Gaia convention). Rows with a
    missing proper motion or reference epoch keep their catalogue position.
    """
    ra_deg = np.asarray(ra_deg, dtype=np.float64)
    dec_deg = np.asarray(dec_deg, dtype=np.float64)
    elapsed = float(epoch) - np.asarray(ref_epoch, dtype=np.float64)
    pmra = np.asarray(pmra_mas_yr, dtype=np.float64)
    pmdec = np.asarray(pmdec_mas_yr, dtype=np.float64)
    moving = np.isfinite(pmra) & np.isfinite(pmdec) & np.isfinite(elapsed)

    shift_east = np.where(moving, pmra * elapsed, 0.0) * _MAS_TO_RAD
    shift_north = np.where(moving, pmdec * elapsed, 0.0) * _MAS_TO_RAD
    ra = np.deg2rad(ra_deg)
    dec = np.deg2rad(dec_deg)
    sin_ra, cos_ra = np.sin(ra), np.cos(ra)
    sin_dec, cos_dec = np.sin(dec), np.cos(dec)

    x = cos_dec * cos_ra - shift_east * sin_ra - shift_north * sin_dec * cos_ra
    y = cos_dec * sin_ra + shift_east * cos_ra - shift_north * sin_dec * sin_ra
    z = sin_dec + shift_north * cos_dec

    new_ra = np.mod(np.rad2deg(np.arctan2(y, x)), 360.0)
    new_ra = np.where(new_ra >= 360.0, new_ra - 360.0, new_ra)
    new_dec = np.rad2deg(np.arctan2(z, np.hypot(x, y)))
    # Static rows are returned untouched, not round-tripped through trigonometry.
    return np.where(moving, new_ra, ra_deg), np.where(moving, new_dec, dec_deg)


def displacement_arcsec(
    pmra_mas_yr: np.ndarray,
    pmdec_mas_yr: np.ndarray,
    ref_epoch: np.ndarray,
    epoch: float,
) -> np.ndarray:
    """Return an upper bound of how far each source moves, in arcsec; 0 when unknown."""
    total = np.hypot(np.asarray(pmra_mas_yr, dtype=np.float64), np.asarray(pmdec_mas_yr, dtype=np.float64))
    moved = total * np.abs(float(epoch) - np.asarray(ref_epoch, dtype=np.float64)) / 1000.0
    return np.where(np.isfinite(moved), moved, 0.0)


@dataclass(frozen=True)
class ProperMotions:
    """Per-row proper motions (mas/yr) and reference epochs (Julian year) of an index."""

    pmra: np.ndarray
    pmdec: np.ndarray
    ref_epoch: np.ndarray
    ref_epoch_min: float | None = None
    ref_epoch_max: float | None = None

    def displacement(self, rows: np.ndarray, epoch: float) -> np.ndarray:
        """Return the motion bound, in arcsec, of the given rows up to ``epoch``."""
        return displacement_arcsec(self.pmra[rows], self.pmdec[rows], self.ref_epoch[rows], epoch)

    def positions(self, ra: np.ndarray, dec: np.ndarray, rows: np.ndarray, epoch: float) -> tuple[np.ndarray, np.ndarray]:
        """Return the positions of the given rows at ``epoch``."""
        return propagate_positions(ra[rows], dec[rows], self.pmra[rows], self.pmdec[rows], self.ref_epoch[rows], epoch)

    def longest_interval(self, epoch: float) -> float:
        """Return the largest |epoch - ref_epoch| over the whole catalogue, in years."""
        if (self.ref_epoch_min is None or self.ref_epoch_max is None):
            return 0.0
        return max(abs(epoch - self.ref_epoch_min), abs(epoch - self.ref_epoch_max))

    def faster_than(self, threshold_mas_yr: float, chunk_size: int = 5_000_000) -> np.ndarray:
        """Return the rows whose total proper motion exceeds a threshold.

        The memory-mapped arrays are read in chunks, so only the few fast movers are
        ever held in memory.
        """
        found: list[np.ndarray] = []
        for start in range(0, int(self.pmra.shape[0]), chunk_size):
            stop = start + chunk_size
            total = np.hypot(np.asarray(self.pmra[start:stop]), np.asarray(self.pmdec[start:stop]))
            found.append(np.flatnonzero(total > threshold_mas_yr) + start)
        return np.concatenate(found).astype(np.int64) if found else np.empty(0, dtype=np.int64)


def astrometry_manifest(
    catalog_columns: dict[str, str],
    pmra: np.ndarray,
    pmdec: np.ndarray,
    ref_epoch: np.ndarray,
) -> dict[str, Any]:
    """Describe the persisted proper-motion arrays and the bounds a query search needs."""
    total = np.hypot(pmra, pmdec)
    usable = np.isfinite(total) & np.isfinite(ref_epoch)
    epochs = ref_epoch[np.isfinite(ref_epoch)]
    return {
        "catalog_columns": dict(catalog_columns),
        "array_files": dict(ASTROMETRY_ARRAY_FILES),
        "units": {"pmra": "mas/yr, includes cos(dec)", "pmdec": "mas/yr", "ref_epoch": "Julian year"},
        "max_proper_motion_mas_yr": float(total[usable].max()) if usable.any() else 0.0,
        "ref_epoch_min": float(epochs.min()) if epochs.size else None,
        "ref_epoch_max": float(epochs.max()) if epochs.size else None,
        "sources_without_proper_motion": int(np.count_nonzero(~usable)),
    }


def load_proper_motions(index_root: str | Path, astrometry: dict[str, Any] | None) -> ProperMotions | None:
    """Open the proper-motion arrays of an index as memory maps, or None if it has none."""
    if (not astrometry):
        return None
    array_files = astrometry.get("array_files") or {}
    arrays = {
        key: np.load(Path(index_root) / array_files[key], mmap_mode="r", allow_pickle=False)
        for key in ASTROMETRY_KEYS
    }
    return ProperMotions(
        pmra=arrays["pmra"],
        pmdec=arrays["pmdec"],
        ref_epoch=arrays["ref_epoch"],
        ref_epoch_min=astrometry.get("ref_epoch_min"),
        ref_epoch_max=astrometry.get("ref_epoch_max"),
    )
