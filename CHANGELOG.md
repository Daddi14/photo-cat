# Changelog

All notable changes to PHOTO-CAT are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Releases before 3.0.0 are documented in the
[GitHub releases](https://github.com/Daddi14/photo-cat/releases).

## [Unreleased]

### Added

- Reference to the Astrophysics Source Code Library record
  ([ascl:2612.006](https://ascl.net/2612.006)) in the READMEs and citation metadata.

## [5.1.2] - 2026-12-31

### Security

- Require pyarrow 26.0.1 or later on Python 3.11+. Earlier pyarrow packages bundle
  a Brotli decoder with an out-of-bounds write (CVE-2026-111497, critical).
  PHOTO-CAT never decompresses Brotli data, so its own commands do not reach the
  vulnerable code. Python 3.10 stays supported and keeps pyarrow 25.0.1, because
  pyarrow 26 requires Python 3.11.

### Changed

- The minimum Dask version is now 2025.1, the first whose `dataframe` extra
  installs pyarrow.

### Fixed

- The launchers could not install the dependencies on Python 3.10: the installer
  ignored the Python version limits in `pyproject.toml` and asked for Pillow 13,
  which has no Python 3.10 release.

## [5.1.1] - 2026-12-24

### Added

- A step-by-step guide (`docs/Step-by-step-guide.md`, Italian `_IT`) that runs a
  small Gaia DR3 field around M67. Every step shows the graphical interface in
  light and dark mode, followed by the equivalent command line, and ends with the
  M67 sky map and contamination plots.

### Changed

- README and README_IT redesigned and shortened: the all-sky contamination map of
  the paper, quick start with the launchers or pip, the input columns and file
  format, the model scope, a documentation table, and the paper citation and
  acknowledgement first, with the Zenodo archive as an optional addition. Images use
  absolute URLs so they also show on PyPI, and the interface screenshot follows the
  GitHub light or dark theme.

### Fixed

- The quick sky map (`photo-cat plot --kind sky-map`, PNG or PDF) drew every target
  as a 2-point dot, sized for all-sky samples, so a single field of a few dozen
  targets was barely visible. The markers now grow when there are fewer targets.
- The Italian console replaced English words inside file names, paths, and option
  names, so a result saved as `m67_targets_….json` was printed as `m67_target_….json`,
  and `offsets.npy` as `difsets.npy`. Italian translations now replace whole words
  only, and log messages are translated before their values are inserted. The saved
  files were always named correctly.
- Italian console lines that were still partly in English are now translated: the
  proper-motion warning, the target and index loading lines, the end-of-run target
  counts, and two progress labels. The tool panels of the interface also show
  "Comando:" in Italian.

## [5.1.0] - 2026-12-24

### Added

- Epochs can be written as `J2016.0` in `ref_epoch`, `observation_epoch`, and the
  targets epoch column.
- Every catalogue and targets CSV is checked for rows with more or fewer fields
  than the header before it is read.
- Warnings for settings `config.yaml` does not use (usually typos), unsupported
  languages, unusable values in optional catalogue columns, sources that cannot be
  converted to the output band for lack of a magnitude, and command-line options
  that another setting overrides (`--targets` while `TARGETS_INPUT` is set,
  `--usecolumns` while `io.columns` names the columns).

### Changed

- Text in `pmra`, `pmdec`, or `ref_epoch` (for example `abc` or `12,5`) now stops
  the build with the offending rows named; it used to leave those stars at their
  catalogue position without a word. The three proper-motion keys must name three
  different columns, none of them mapped to another quantity, and a lone `pmra` or
  `pmdec` in the wrong units is caught as well.
- Magnitudes outside -5 to 35 are treated as placeholders: the row is dropped when
  it is Gaia G, and the value counts as missing in other bands, each with a warning.
  Results change only for catalogues that contain such values.

### Fixed

- A value with an unquoted decimal comma (`12,5`) in a catalogue or targets CSV row
  shifted the rest of that row into the wrong columns without any message. Rows with
  more or fewer fields than the header now stop the run and are shown.
- A targets CSV with one empty ID cell turned every ID into a float (`2` became
  `2.0`), so no target was found. Target IDs are now read as text.
- A magnitude placeholder such as `-9999` crashed the query with an overflow, and
  `-30` silently dominated the contamination. Magnitudes outside -5 to 35 now drop
  the row (Gaia G) or count as missing (other bands), with a warning.
- Text or infinities in extra magnitude bands and stellar parameters were treated
  as missing without a word; they now log a warning naming the rows. Sources that
  cannot be converted to the output band for lack of a magnitude are also counted
  in a warning.
- Non-UTF-8, binary, and semicolon- or tab-separated CSV files now give a clear
  message instead of a decoding error or a bare column mismatch.
- `config.yaml`: `true` is no longer read as the number 1, lists or mappings are no
  longer accepted as file or column names, `delta_mag` is limited to ±100, and
  unknown settings (usually typos) and unsupported languages are reported.
- The configurator no longer fails to open when `config.yaml` holds a list, a
  number, or text where a section belongs: it warns and shows defaults for that
  section.
- The run metadata listed one limit of the photometric model as two broken entries
  (`...an optional colour-to-band` and `conversion (blackbody...)`).

## [5.0.0] - 2026-12-24

### Added

- Proper motions. `build_neighbors_index.io.astrometry_columns` maps `pmra`,
  `pmdec` (mas/yr) and `ref_epoch`, either a column with each row's epoch, for
  catalogues merged from releases with different epochs, or one Julian year for
  the whole catalogue (2016.0 for Gaia DR3). The index stores `pmra.npy`,
  `pmdec.npy` and `ref_epoch.npy` and an `astrometry` manifest block. Rows
  without a proper motion keep their catalogue position.
- Observation epoch. `query_contamination_from_index.settings.observation_epoch`
  and an optional per-target `io.target_epoch_column` in the Targets CSV move
  each target and its neighbours to the observation epoch before separations are
  measured. Sources moving in from beyond the index build radius are found
  without rebuilding the index, by adding the few sources fast enough to cross
  the remaining margin. CLI: `--astrometry-columns`, `--observation-epoch`,
  `--target-epoch-column`.
- Result rows of a query with an epoch carry `observation_epoch`, `ref_epoch`,
  `pmra` and `pmdec`; the metadata sidecar has a `proper_motion` block.
- GUI: a **Proper motions** box, an observation-epoch field and a targets epoch
  column field. Every column-mapping box has an **Insert all keys as examples**
  button that lists every accepted key as commented lines; lines starting with
  `#` are ignored, and a key declared twice is reported.

### Changed

- In a query with an observation epoch, the target and contaminant `ra`/`dec`
  and `sep_arcsec` are given at that epoch instead of at the catalogue epoch.
  Queries without an epoch, and indexes built without proper motions, give the
  same results and build signature as before.

## [4.0.2] - 2026-10-27

### Security

- Require Pillow 13.0 or later on Python 3.11+. Pillow is pulled in by
  matplotlib, and 13.0 fixes the 41 Pillow advisories reported by Dependabot,
  including heap buffer overflows when decoding crafted images. Python 3.10 stays
  supported and keeps Pillow 12.3, because Pillow 13 requires Python 3.11.

### Fixed

- `build-index` no longer leaks the open neighbour file when opening the
  separation file fails.
- Resolved the open CodeQL code-scanning alerts (unused and mixed imports, NaN
  check by self-comparison, undocumented best-effort `except` blocks). No
  change to results.

## [4.0.1] - 2026-10-17

### Changed

- Publication sky map: the `>3 contaminants` class is drawn in black instead of
  vermillion. Orange and vermillion were hard to tell apart under deuteranopia
  and protanopia; blue, orange and black stay distinct for all common
  colour-vision deficiencies and in greyscale. The HTML/SVG report sky map uses
  the same colours.
- Publication sky map: larger axis labels (24 pt), tick labels (21 pt) and
  legend (16 pt), so the map stays legible once scaled to one paper column.
- Documentation no longer describes sky-map marker shapes and sizes that the
  plots do not draw: all classes use the same round marker.

## [4.0.0] - 2026-10-16

### Changed

- `gaussian_psf`: the outer influence radius is now the aperture radius plus the
  PSF extent, `field_of_view_arcsec + influence_sigma * sigma`, instead of
  `influence_sigma * sigma` alone. A source centred outside the aperture still
  spills flux into it while its PSF wings reach the aperture edge, and a narrow
  PSF no longer shrinks the search inside the aperture.
- `gaussian_psf`: each source is weighted by the fraction of its flux falling
  inside the aperture, `eta(d; R, sigma) / eta(0; R, sigma)` (encircled energy),
  instead of the peak-normalised `exp(-d^2 / 2*sigma^2)`, so the weighted flux
  fractions are aperture flux ratios.
- `psf_metrics` (contamination ratio, target purity) now include every selected
  source within the influence radius, not only those centred inside the
  aperture, and agree with `flux_fraction_total_weighted`.
- `ContaminationModelConfig.influence_radius_arcsec` is renamed
  `psf_extent_arcsec`; `QueryConfig.effective_influence_radius_arcsec` returns
  the full outer radius.

## [3.1.0] - 2026-08-17

### Added

- Photometric band conversion by published Gaia empirical relation, as a second
  method alongside the blackbody conversion. `conversion_method: gaia_empirical`
  evaluates `G - X = sum(c_n * (BP-RP)^n)` directly, so inside its calibrated
  colour range it assumes no spectral shape at all.
- `conversion_method: auto`, which uses the empirical relation where a calibrated
  one exists and the source falls inside its validity range, and falls back to the
  blackbody conversion everywhere else.
- Fifteen published relations predicted by `BP-RP`, each stored with its own
  colour validity range, published scatter, reference and M-giant caveat:
  Johnson-Cousins `johnson_b`, `johnson_v`, `johnson_r`, `cousins_i`; 2MASS
  `2mass_j`, `2mass_h`, `2mass_ks`; SDSS12 `sdss_g`, `sdss_r`, `sdss_i`,
  `sdss_z`; Hipparcos `hipparcos_hp`; Tycho-2 `tycho_bt`, `tycho_vt`.
  Coefficients are transcribed verbatim from the Gaia DR3 documentation
  Sect. 5.5.1, Tables 5.9-5.10 (Riello et al. 2021, A&A 649, A3).
- Short band spellings `b`, `v`, `r`, `i`, `j`, `h`, `ks`, `z`, `hp`, `bt`, `vt`;
  `r` and `i` address the Johnson-Cousins bands, while the SDSS bands keep their
  prefix because a bare `g` would read as Gaia G.
- `colour_used` in target and contaminant result records, so a status such as
  `colour_outside_valid_range` can be checked from the result alone.
- Per-run conversion summary in the query metadata: how many sources each method
  converted, and why the rest were not.
- Conversion statuses `colour_outside_valid_range` and
  `converted_by_fallback_method`.
- GUI note under the conversion-method picker stating which relation will run,
  over what colour range and with what published scatter, and warning when the
  selected band and method cannot be paired.
- Working `conversion_method: phoenix`: local PHOENIX/BT-Settl grid loading,
  complete-cell interpolation in Teff/logg/[M/H], photon-counting synthetic
  photometry through the existing filters, Gaia-G normalization, and optional
  `azero_gspphot_phoenix` extinction.
- `stellar_parameter_columns` index inputs and per-source PHOENIX provenance,
  quality, normalization, retained lower/upper intervals, and explicit fallback
  reasons. The parameter hierarchy uses GSP-Phot PHOENIX, GSP-Spec, best-library
  GSP-Phot, parameter-specific estimates, then the existing blackbody converter.

### Changed

- The output-band picker also lists bands reachable by a published relation, even
  though no transmission curve ships for them.
- `--conversion-method` accepts the new values, and its help text and the
  configuration documentation describe when each method applies.

### Fixed

- A target that could not be converted into the output band reported its flux
  fractions as `0.0`, which a screening caller cannot tell apart from a target
  that was measured and found clean. Those metrics are now null, per band, so an
  unknown target reads as unknown. `target_purity` already behaved this way.
- `auto` now says so when the output band has a published Gaia relation but no
  installed transmission curve: once when the converter is built, because that is
  knowable before any source is read, and again at the end of the run with the
  number of sources left unconverted and the reason. Installing the band's curve,
  which the configurator's SVO downloader saves under the matching band key,
  enables the blackbody fallback for exactly those sources.
- Filters downloaded from SVO or added by hand are no longer stored inside the
  installed package, where reinstalling or upgrading PHOTO-CAT (`pip install
  --upgrade`, `pipx upgrade`, a rebuilt virtual environment) discarded them. They
  now live in the per-user data directory: `%APPDATA%\photo-cat\filters` on
  Windows, `~/Library/Application Support/photo-cat/filters` on macOS,
  `$XDG_DATA_HOME/photo-cat/filters` on Linux, relocatable with
  `PHOTO_CAT_FILTERS_DIR`. Both directories are read, so a filter already sitting
  inside the package keeps working and no configuration changes; when a band key
  exists in both, the user library wins.

### Removed

- The `empirical` conversion method, superseded by `gaia_empirical`. It was
  selectable but always raised when used, so no run that previously produced
  results is affected.

## [3.0.0] - 2026-07-30

### Added

- Optional photometric band conversion, estimating contamination in a mission
  band instead of the catalogue band. The colour `BP-RP` gives a
  blackbody-equivalent temperature, the spectrum is integrated through the input
  and output filters, and the anchor band's zero-point is kept so every converted
  magnitude is ratio-safe.
- `photo_cat.photometry` package with pluggable registries for catalogues, SED
  models, and an auto-discovered filter library sharing one filter-file format
  between built-in and user curves.
- Official transmission curves for Gaia G/BP/RP, TESS, CHEOPS, MAUVE and the six
  Ariel channels.
- SVO Filter Profile Service downloader in the GUI, with the facility list
  fetched live so new missions appear without a new tool version.
- `--output-band`, `--conversion-method`, `--conversion-filter-file` and
  `--conversion-catalog` command-line options.
- Result fields `catalog_band`, `output_band`, `conversion_method`,
  `filter_used`, `conversion_status`, `effective_temperature`,
  `converted_target_flux` and the `flux_fraction_*_converted` fractions, with
  per-contaminant `effective_temperature` and `converted_flux`.

### Changed

- Using the conversion requires the catalogue BP and RP bands to be stored in the
  index, so the index must be built with `magnitude_columns` including them.

### Removed

- The empirical colour-polynomial bandpass transformation, replaced by the
  SED-based conversion. **Breaking:** the configuration key
  `query_contamination_from_index.settings.bandpass_transform_file` and the
  `--bandpass-transform-file` option are gone, replaced by the
  `photometric_conversion` block and the `--output-band` family. The result
  fields `bandpass_transform_status`, `bandpass_transform_profile`,
  `bandpass_transformed_band` and the `*_transformed` flux aliases are replaced
  by the conversion fields and the `*_converted` flux fractions.

[Unreleased]: https://github.com/Daddi14/photo-cat/compare/v5.1.2...HEAD
[5.1.2]: https://github.com/Daddi14/photo-cat/compare/v5.1.1...v5.1.2
[5.1.1]: https://github.com/Daddi14/photo-cat/compare/v5.1.0...v5.1.1
[5.1.0]: https://github.com/Daddi14/photo-cat/compare/v5.0.0...v5.1.0
[5.0.0]: https://github.com/Daddi14/photo-cat/compare/v4.0.2...v5.0.0
[4.0.2]: https://github.com/Daddi14/photo-cat/compare/v4.0.1...v4.0.2
[4.0.1]: https://github.com/Daddi14/photo-cat/compare/v4.0.0...v4.0.1
[4.0.0]: https://github.com/Daddi14/photo-cat/compare/v3.1.0...v4.0.0
[3.1.0]: https://github.com/Daddi14/photo-cat/compare/v3.0.0...v3.1.0
[3.0.0]: https://github.com/Daddi14/photo-cat/compare/v2.0.1...v3.0.0
