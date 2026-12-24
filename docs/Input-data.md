# Input data

PHOTO-CAT works with CSV input files.

## Catalogue CSV

The catalogue CSV is the main source table used to build the neighbour index.

The default expected columns are:

- `source_id`
- `ra`
- `dec`
- `phot_g_mean_mag`

`source_id` values must be unique, including after numeric normalization
(`1` and `001` are ambiguous). `ra` must be finite and in `[0, 360)`, `dec`
must be finite and in `[-90, 90]`, and `phot_g_mean_mag` must be finite.

For PHOENIX conversion, include and map the available Gaia atmospheric columns.
The preferred triplet is `teff_gspphot_phoenix`, `logg_gspphot_phoenix`, and
`mh_gspphot_phoenix`; their `_lower`/`_upper` intervals and
`azero_gspphot_phoenix` are optional. GSP-Spec, best-library GSP-Phot, FLAME
mass/radius, and BP/RP columns enable the documented fallbacks. Unlike the four
mandatory catalogue fields, atmospheric values may be missing per row.

To move positions to an observation epoch, include and map the proper motions:
`pmra` and `pmdec` in mas/yr (`pmra` includes cos(dec), as in Gaia) and the
epoch of each position, `ref_epoch`, as a decimal Julian year. `ref_epoch` can be
a column, needed when the catalogue merges releases with different epochs, or
one year for the whole file. Missing proper motions are allowed per row; those
sources stay where the catalogue puts them.

## Targets CSV

The targets CSV identifies the sources to query against the built neighbour index.

The default target identifier column is:

- `source_id`

The target values must match IDs from the catalogue.

An optional column, named with `target_epoch_column`, can give each target its
own observation epoch as a decimal Julian year (for example `2029.5`). Empty
cells use `observation_epoch`. The same target may appear on several rows with
different epochs.

## Manual targets

PHOTO-CAT can also use a manual list of target source IDs instead of a targets CSV.

This is useful for quick checks or small target lists.

## Column names

Column names are case-sensitive. They must match the CSV header exactly.

If your catalogue uses different names, configure them in the graphical configurator before running the pipeline.

## How PHOTO-CAT checks the files

Both CSV files must be UTF-8 text, separated by commas, with a dot as the decimal
separator. PHOTO-CAT checks them before it uses them:

- A row with more or fewer fields than the header stops the run and is shown. This
  usually means a decimal comma (`12,5`) or a comma inside an unquoted value, which
  would otherwise move the rest of the row into the wrong columns.
- A file saved in another encoding, or separated by semicolons or tabs, stops the
  run with instructions to save it again as CSV UTF-8.
- A catalogue row whose RA, Dec, or magnitude is missing, is text, or is out of
  range is dropped with a warning that gives its row number. Magnitudes outside
  -5 to 35 count as out of range: they are placeholders such as 99 or -9999, which
  would otherwise dominate the contamination.
- Text, infinities, or placeholder magnitudes in optional columns (extra bands,
  stellar parameters) are treated as missing, with a warning naming the rows.
- Target IDs are read as text, so an empty cell no longer changes `2` into `2.0`.
- Unknown settings in `config.yaml`, usually typos, are listed in a warning.

## Example files

Small example files are included in `data/`:

- `example_catalog.csv`
- `example_targets.csv`

These are only for testing the workflow. Replace them with real catalogue and target files for analysis.

## Reproducible catalogue selections

PHOTO-CAT records the SHA-256 digest of the catalogue CSV in the version-2 index
manifest, but it cannot infer how that CSV was produced. For publishable or
reviewable analyses, keep the catalogue provenance beside the run:

- the exact catalogue release and service used, for example a Gaia DR/EDR table;
- the exact query, quality cuts, magnitude limits, sky region, and row limits;
- any cross-match inputs such as Bright Star Catalog selections;
- the exported CSV filename and checksum;
- the `config.yaml` or CLI command used for the build and query.

Use `photo-cat --version`, `photo-cat build-index ...`, and `photo-cat query ...`
in scripts or notebooks so the command sequence can be rerun. Query metadata
sidecars under `INDEX_DIR/results/metadata/` record the PHOTO-CAT version, query
settings, index manifest, and model scope for each result file.

See `docs/gaia_selection_example.txt` for a plain-text template that can be
filled with the exact Gaia/Bright Star Catalog selections used by an analysis. The
`examples/reproducibility/` folder also contains ADQL/config templates and a small script
for regenerating summary, SVG plot, and report products from a query result JSON.
