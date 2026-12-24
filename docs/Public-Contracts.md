<!-- SPDX-FileCopyrightText: 2026 PHOTO-CAT contributors -->
<!-- SPDX-License-Identifier: GPL-3.0-only -->
# Public contracts

This document identifies PHOTO-CAT behaviour that contributors should preserve unless a release explicitly documents an intentional compatibility change.

It is not an API promise for every internal function. It defines the user-visible boundaries protected by regression tests.

## Command-line interface

The following commands and aliases are public:

```text
photo-cat configure
photo-cat gui
photo-cat run
photo-cat build-index
photo-cat query
photo-cat summarize
photo-cat summary
photo-cat export
photo-cat plot
photo-cat publication-plots
photo-cat report
photo-cat screen
photo-cat rank
photo-cat validate-results
photo-cat validate
photo-cat benchmark
photo-cat benchmark-table
photo-cat provenance
photo-cat doctor
photo-cat --version
```

Documented command-line options, including direct runtime overrides, should retain their meaning. New options are allowed when they do not silently change existing command behaviour.

Expected user input failures should return status `1` and print a concise `ERROR:` message to standard error in English, or `ERRORE:` when Italian is selected. Argument-parser failures retain status `2`. Normal successful commands return status `0`.

`--language {en,it}` is a global option. It changes user-facing help, console messages, warnings, and expected errors, but not command/option names, machine-readable schema keys, decision enums, or scientific plot labels.

## Configuration

The top-level sections in `config.yaml` are public:

```text
interface
build_neighbors_index
query_contamination_from_index
execution
```

`interface.language` accepts `en` or `it`. An explicit CLI language takes precedence over `PHOTO_CAT_LANGUAGE`, which takes precedence over the selected configuration and the English default.

Documented keys inside these sections, relative-path behaviour, and validation rules are part of the supported configuration model. Additive settings are preferred over renaming or silently reinterpreting existing settings.

### Path-resolution rules

- Relative paths stored in `config.yaml`, including catalogue, targets, build-output, and query-index paths, resolve relative to the directory containing that config file.
- An explicit CLI `--config` path and direct CLI path overrides resolve relative to the working directory where `photo-cat` is invoked.
- Query result files are created only under `INDEX_DIR/results`; a file occupying that path is a validation error.
- Index directory validation happens before numerical query execution opens index arrays or memory maps.
- Reading or validating a configuration must not create output directories, change the caller working directory, or permanently modify `PHOTO_CAT_CONFIG`.
- Direct CLI overrides are derived for one command only and do not rewrite the source `config.yaml`.
- Pipeline child processes receive the selected config explicitly; repeated commands in one process must not inherit an earlier override.

## Build-index outputs

A successful build writes the documented neighbour-index files inside the configured output directory, requiring a completed `index_manifest.json` and safe non-object NumPy arrays. Unsafe object or pickle arrays are never deserialized.

An index built with `astrometry_columns` also holds `pmra.npy`, `pmdec.npy`, and `ref_epoch.npy`, described by the manifest `astrometry` block. Indexes without it keep their previous build signature and remain valid.

## Query results

The query stage writes JSON files under `INDEX_DIR/results`.

Each target result preserves the documented fields for:

- target source ID;
- target coordinates and magnitude when available;
- `flux_fraction_selected`;
- `flux_fraction_all_neighbors`;
- `flux_fraction_extra`;
- additive weighted `flux_fraction_inside_aperture`,
  `flux_fraction_outside_aperture`, and `flux_fraction_total_weighted` metrics.
  Every flux fraction is null, not `0.0`, when the target has no magnitude in the
  band it is measured against: the ratio is undefined rather than zero, and a
  screening caller must be able to tell an unknown target from a clean one. The
  per-band dictionaries follow the same rule entry by entry, so a valid catalogue
  band can sit beside an unknown converted band in the same record;
- `num_neighbors_in_radius`;
- influence-radius and outside-aperture neighbour counts;
- `num_contaminants_selected`;
- `num_contaminants`;
- contaminant records including source ID, coordinates, magnitude, and separation;
- separately identified selected sources outside the aperture when an influence
  radius is configured;
- additive per-band target/contaminant magnitudes, and a converted-band flux
  dictionary when a photometric conversion is configured;
- `catalog_band`, `output_band`, `conversion_method`, `filter_used`,
  `conversion_status`, `effective_temperature`, `colour_used`, and
  `converted_target_flux` provenance fields, with per-contaminant
  `effective_temperature`, `colour_used`, and `converted_flux`. `conversion_status`
  is one of `valid`, `missing_input`, `colour_out_of_grid`,
  `colour_outside_valid_range`, or `converted_by_fallback_method`;
  `effective_temperature` is null for methods that derive no temperature;
- PHOENIX adds `target_flux`, `sed_model`, `teff`, `logg`, `mh`, individual
  parameter-source fields, `normalization_factor`, `quality`,
  `extinction_applied`, and `fallback_reason` to target and contaminant records;
  configured lower/upper parameter intervals are additive fields;
- scalar `*_converted` flux fractions suitable for screening and validation tools;
- unresolved target rows when explicitly requested, with `status` set to
  `missing_from_index` or `invalid_target_id`;
- in a query with an observation epoch, `observation_epoch`, `ref_epoch`, `pmra`,
  and `pmdec` on every target row, with coordinates and separations given at the
  observation epoch. A query without an epoch writes neither these fields nor
  different values.

Each query also writes a reproducibility sidecar under `INDEX_DIR/results/metadata/`
with schema version `1`. The sidecar includes the PHOTO-CAT version, query
configuration, processed target count, index manifest, result path, and explicit
model-scope notes. The sidecar is additive and must not change the target-result
JSON from a list into a wrapper object.

Regression tests should protect field names, result ordering where documented, and numerical conventions that affect scientific interpretation.

## Derived result products

`photo-cat summarize` reads a target-result JSON file and emits text, JSON, or
CSV aggregate statistics. `photo-cat export` writes flat CSV or Parquet target
tables. `photo-cat plot` reads a target-result JSON file and writes SVG plots
for documented plot kinds by default, with a matplotlib backend for raster and
publication outputs. `photo-cat report` writes HTML or Markdown reports from a
target-result JSON file. `photo-cat benchmark` writes a JSON document with
schema version `1`, stage durations, status codes, platform metadata, PHOTO-CAT
version, Python `tracemalloc` peak allocations, and optional psutil RSS samples.
`photo-cat provenance` writes a schema-versioned JSON document containing
catalogue checksum, shape/header facts, null counts, numeric ranges, duplicate
source-ID counts, and optional ADQL/query checksum.

`photo-cat screen` writes schema-versioned target rankings with explicit
thresholds, decisions, scores, and reasons. `photo-cat validate-results` writes
schema-versioned comparison statistics against a user-supplied reference CSV
and can export matched residual rows.

`photo-cat publication-plots` accepts one query-result JSON plus its aperture
and writes contaminant-count, separation, area-normalized separation-density,
and sky-map products with a checksummed manifest. Sky-map classes use the
colourblind-safe Okabe-Ito colours blue, orange and black, which also differ in
lightness so that they remain distinct in greyscale.

## Diagnostics and launchers

`photo-cat doctor` supports both installed-package mode and source-project mode. Its documented success/failure status and practical diagnostics are user-facing behaviour.

`photo-cat doctor --format json` is a public automation contract. It emits one JSON document with schema version `1`, the stable top-level keys `schema_version`, `ok`, `checks`, and `summary`, and check statuses `pass`, `warn`, `fail`, or `info`. A diagnostic failure returns status `1`; warnings do not change a successful status `0`.

The Windows and Unix launchers remain supported entry points for local non-technical use. Internal changes must not require users to understand the development virtual environment.

## Internal code may change

Private helper names, module organisation, dataclass layout, and implementation details may change when public behaviour is preserved. Unit tests may target those helpers, but regression tests should be the primary guard for the contracts above.

## Changing a contract

Before changing a public contract:

1. explain the compatibility impact in the pull request;
2. update English and Italian documentation;
3. update or add regression tests;
4. include migration notes where users may have existing configuration, index, or output files;
5. choose a version number consistent with the compatibility impact.
