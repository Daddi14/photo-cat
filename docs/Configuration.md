# Configuration

PHOTO-CAT stores its runtime configuration in the root `config.yaml` file.

The recommended way to edit this file is through the graphical configurator opened by `START_WINDOWS.bat` or `START_UNIX.sh`.

## Main sections

The configuration controls:

- interface language (`en` or `it`)
- catalogue input path
- target input path or manual targets
- catalogue column mapping
- output directory
- neighbour index paths
- build stage options
- query stage options
- execution mode

## Interface language

The `interface.language` value selects the user-facing language:

```yaml
interface:
  language: en  # en or it
```

It applies to the GUI, tooltips, CLI help, console messages, warnings, and expected errors. The GUI language selector updates the interface immediately and saves the choice with the configuration. Scientific plot labels deliberately remain in English so exported figures are consistent across runs and suitable for international publication.

## Catalogue path handling

When a catalogue CSV is selected in the GUI, PHOTO-CAT can initialize related paths such as the targets file, output/index folder, and query index folder.

The values remain editable before running.

## Build stage

The build stage creates a neighbour index from the catalogue.

Use this when the catalogue, coordinate columns, search radius, or output/index directory has changed.

Optional multi-band magnitude columns can be stored in the index for later
screening comparisons:

```yaml
build_neighbors_index:
  io:
    magnitude_columns:
      gaia_g: phot_g_mean_mag
      gaia_bp: phot_bp_mean_mag
      gaia_rp: phot_rp_mean_mag
```

`gaia_g` defaults to the configured `phot_g_mean_mag` column. Additional bands
are written as numeric arrays and recorded in `index_manifest.json`.

Atmospheric parameters for PHOENIX are stored separately from magnitudes. Map
every Gaia column available in the input; values may be missing on individual
rows because the conversion records and applies its source-by-source fallback:

```yaml
build_neighbors_index:
  io:
    stellar_parameter_columns:
      teff_gspphot_phoenix: teff_gspphot_phoenix
      logg_gspphot_phoenix: logg_gspphot_phoenix
      mh_gspphot_phoenix: mh_gspphot_phoenix
      teff_gspphot_phoenix_lower: teff_gspphot_phoenix_lower
      teff_gspphot_phoenix_upper: teff_gspphot_phoenix_upper
      logg_gspphot_phoenix_lower: logg_gspphot_phoenix_lower
      logg_gspphot_phoenix_upper: logg_gspphot_phoenix_upper
      mh_gspphot_phoenix_lower: mh_gspphot_phoenix_lower
      mh_gspphot_phoenix_upper: mh_gspphot_phoenix_upper
      azero_gspphot_phoenix: azero_gspphot_phoenix
```

The optional GSP-Spec (`teff_gspspec`, `logg_gspspec`, `mh_gspspec`), best
GSP-Phot (`teff_gspphot`, `logg_gspphot`, `mh_gspphot`), and FLAME
(`mass_flame`, `radius_flame`) columns use the same key-to-column syntax.

### Proper motions

Proper motions are optional. Without them every position stays fixed, exactly as
in earlier versions. With them, a query can move the targets and their neighbours
from the catalogue epoch to the observation epoch:

```yaml
build_neighbors_index:
  io:
    astrometry_columns:
      pmra: pmra            # mas/yr, includes cos(dec) as in Gaia
      pmdec: pmdec          # mas/yr
      ref_epoch: ref_epoch  # a column, or one Julian year such as 2016.0
```

The three keys are required together. `ref_epoch` names a column holding each
row's epoch, which is what a catalogue merged from several releases needs (for
example Gaia DR3 at 2016.0 beside a bright-star table at 2000.0), or it gives one
decimal Julian year for the whole catalogue: `2016.0` for Gaia DR3, `2015.5` for
Gaia DR2. Rows without a proper motion or epoch, such as Gaia two-parameter
solutions, keep their catalogue position at every epoch. A total proper motion
above 20000 mas/yr, or an epoch outside 1800-2300 (an MJD or JD typed by mistake),
stops the build with the offending rows named, and so does text in these columns
(for example a decimal comma, `12,5`). Epochs may also be written as `J2016.0`. The
three keys must name three different columns, none of them already mapped to
another quantity.

The neighbour index is still searched at the catalogue positions, so one index
serves every observation epoch.

### Every column key you can declare

The GUI boxes under **Files & columns** and the YAML maps above take one
`key=catalog_column` line per entry. The **Insert all keys as examples** button
under each box adds every accepted key as a commented line, pre-filled with the
Gaia archive column name; remove the `#` in front of the lines your catalogue has
and correct the column names. Lines starting with `#` are ignored.

| Box / YAML map | Keys |
|---|---|
| Magnitude bands / `magnitude_columns` | `gaia_bp`, `gaia_rp` (needed by band conversions), and any output band name read straight from a column, e.g. `tess`, `2mass_j`, `2mass_h`, `2mass_ks` |
| Stellar parameters / `stellar_parameter_columns` | `teff_gspphot_phoenix`, `logg_gspphot_phoenix`, `mh_gspphot_phoenix`; `teff_gspspec`, `logg_gspspec`, `mh_gspspec`; `teff_gspspec_ann`, `logg_gspspec_ann`, `mh_gspspec_ann`; `teff_gspphot`, `logg_gspphot`, `mh_gspphot`; `mass_flame`, `radius_flame`; `azero_gspphot_phoenix`; `libname_best_gspphot`, `logposterior_gspphot_phoenix`, `mcmcaccept_gspphot_phoenix`; the `_lower`/`_upper` bounds of the three PHOENIX parameters |
| Proper motions / `astrometry_columns` | `pmra`, `pmdec`, `ref_epoch` (column name or one Julian year) |

## Query stage

The query stage reads an existing index and processes selected targets.

Use this when the index already exists and you only need to query targets or adjust query options.

The default contamination model is `top_hat`, which preserves the historical
catalogue/aperture estimate. A 2D circular Gaussian PSF can be selected instead,
weighting each source by the fraction of its flux falling inside the aperture:

```yaml
query_contamination_from_index:
  settings:
    field_of_view_arcsec: 47.0       # extraction/screening aperture
    contamination_bands: [gaia_g, gaia_bp, gaia_rp]
    contamination_model:
      mode: gaussian_psf
      gaussian_fwhm_arcsec: 2.0      # PSF full width at half maximum
      influence_sigma: 5.0           # how many sigmas of leakage still count
```

Under `gaussian_psf` each source at angular distance `d` from the aperture
centre is weighted by `eta(d; R, sigma) / eta(0; R, sigma)`, where `eta` is the
fraction of its circular Gaussian PSF falling inside the aperture of radius `R`
(the encircled energy, a non-central chi-square CDF with two degrees of freedom)
and `sigma = gaussian_fwhm_arcsec / 2.3548`. Only the flux that actually lands
inside the aperture is counted, relative to the flux the aperture captures from
the target.

The outer influence radius is **not configured directly**. It is derived as
`field_of_view_arcsec + sigma * influence_sigma`: a source centred outside the
aperture still spills flux into it as long as its PSF wings reach the aperture
edge. With the values above, `sigma = 0.849"`, the PSF extent is `4.25"`, and the
influence radius is `51.25"`. If it exceeds the index build radius, PHOTO-CAT
recomputes neighbours directly from the catalogue for the queried targets, which
is slower per target.

`top_hat` has no PSF scale, so it searches the aperture radius only.

Alongside the weights, `gaussian_psf` also reports aperture-integrated metrics
(`effective_target_flux`, `effective_contaminating_flux`, `contamination_ratio`,
`target_purity`), which integrate the circular Gaussian over the offset aperture.

This remains a catalogue-level screening approximation unless the FWHM comes from
an instrument-specific PSF calibration.

### Observation epoch

With an index built with `astrometry_columns`, set the epoch at which the field is
observed, as a decimal Julian year:

```yaml
query_contamination_from_index:
  io:
    target_epoch_column: obs_epoch   # optional: one epoch per target in the Targets CSV
  settings:
    observation_epoch: 2029.5        # used by every target without its own epoch
```

A target with an epoch, from its Targets CSV cell or from `observation_epoch`, is
evaluated with itself and every neighbour moved to that epoch; reported
coordinates and separations are those at the observation epoch. A target with
neither keeps the catalogue positions. Asking for an epoch on an index without
proper motions is an error rather than a silent no-op.

Sources moving into the influence radius from beyond the index build radius are
found without rebuilding the index: PHOTO-CAT adds every source moving faster than
the margin left between the build radius and the influence radius plus the
target's own motion. When that margin is under 30 arcsec, the affected targets are
searched directly in the catalogue instead, which loads the full coordinate
arrays. To stay on the low-memory path, build the index with
`max_radius_arcsec` at least the influence radius plus 30 arcsec plus the largest
target motion (proper motion times the years between the epochs).

The motion model is straight-line space motion with zero radial velocity. Annual
parallax, perspective acceleration, and proper-motion uncertainties are not
modelled.

### Photometric band conversion

Contamination is estimated in the catalogue band by default. An optional
conversion estimates it in a mission band instead:

```yaml
query_contamination_from_index:
  settings:
    photometric_conversion:
      output_band: tess          # a built-in filter, a band with a published
                                 # Gaia relation (johnson_v, 2mass_ks, ...),
                                 # or "custom"
      conversion_method: blackbody   # blackbody | gaia_empirical | auto | phoenix
      filter_file:               # required only when output_band is custom
      catalog: gaia_dr3
      phoenix_grid_path: data/phoenix_grid  # required for phoenix
      apply_extinction: false
      extinction_rv: 3.1
```

The selected output band is the reference band for the delta-magnitude cut,
contaminant list, primary flux fractions, counts, and PSF metrics. If that exact
band is already stored in the index (for example `gaia_bp` or `gaia_rp`), its
nominal catalogue magnitudes are used directly and no conversion is performed.

Otherwise the conversion runs. Blackbody and empirical conversion need the
catalogue colour bands (BP, RP) stored with `magnitude_columns` during the index
build. PHOENIX needs only Gaia G plus a complete atmospheric triplet; BP/RP are
optional and enable its temperature/blackbody fallback. PHOTO-CAT loads these
inputs automatically; they do not have to be repeated in `contamination_bands`.

#### Conversion methods

| `conversion_method` | What it does | Use it for |
| --- | --- | --- |
| `blackbody` (default) | Approximate SED-based conversion: the colour BP-RP gives a blackbody-equivalent temperature, and that spectrum is integrated through the band's transmission curve. | Any band with a transmission curve, including mission passbands and user-supplied filter profiles. |
| `gaia_empirical` | Empirical colour-based transformation calibrated on Gaia photometry for a specific published photometric system. No spectral model is assumed. | The photometric systems Gaia publishes relations for, within their calibrated colour range. |
| `auto` | Uses the empirical Gaia transformation when a calibrated relation exists and the source lies within its validity range; otherwise falls back to the blackbody conversion. | Mixed catalogues, where some sources fall outside the calibrated colour range. |
| `phoenix` | Interpolates a local PHOENIX/BT-Settl spectrum in Teff/logg/[M/H], optionally applies extinction, normalizes it to Gaia G, and integrates the existing target filter. | Physical SED conversion for sources with atmospheric parameters; falls back to the existing blackbody method per source. |

With `blackbody`, `m_out = m_anchor - 2.5*log10(R)` where
`R = F_out(Teff)/F_anchor(Teff)`. Because contamination uses only flux ratios
within one band, the output zero-point cancels and the anchor band's zero-point
is kept.

With `gaia_empirical`, the published polynomial `G - X = sum(c_n * (BP-RP)^n)` is
evaluated directly, so `X = G - polynomial(BP-RP)`. The relations, their colour
validity ranges and their published scatter are from the Gaia DR3 documentation,
Sect. 5.5.1, Tables 5.9-5.10 (Riello et al. 2021, A&A 649, A3). Nothing is
extrapolated: a source whose colour lies outside the published range is reported
with `conversion_status: colour_outside_valid_range` and left unconverted, and a
band with no published relation is refused at config time.

There is no Gaia relation to any mission passband. Ariel, MAUVE, TESS, CHEOPS and
SVO filters are converted with `blackbody` (or `auto`, which selects it for them
automatically); `gaia_empirical` on such a band is an error, not a nearest-match
guess.

#### Local PHOENIX grid

`phoenix_grid_path` points to a directory containing `grid_index.csv` (or to the
CSV itself). The index has these required columns:

```text
teff,logg,mh,filename
```

Each filename is relative to the index and identifies a whitespace-separated
wavelength/flux spectrum. Optional `wavelength_unit` (`nm`, `angstrom`, `micron`)
and `flux_kind` (`energy`, the default PHOENIX F-lambda, or `photon`) columns make
the prepared grid explicit. PHOTO-CAT loads spectra lazily and caches them; it
does not contact SVO during a query.

Interpolation uses Teff, logg, and [M/H]. A cell is usable only when every corner
needed for trilinear interpolation exists, which prevents crossing holes in an
irregular BT-Settl grid. Parameters are selected in this order: Gaia GSP-Phot
PHOENIX triplet, GSP-Spec triplet, best-library GSP-Phot triplet, then individual
parameter fallbacks (solar [M/H], FLAME mass/radius for logg, BP-RP temperature).
If the triplet is still missing, outside the local grid, or produces invalid
synthetic photometry, the existing blackbody conversion is used when BP/RP exist.

The optional extinction uses `azero_gspphot_phoenix` and a CCM89 law with the
configured `extinction_rv`. Output records retain `sed_model`, Teff/logg/[M/H]
and their sources, `normalization_factor`, `quality`, and `fallback_reason`. The
configured lower/upper PHOENIX intervals are preserved for later uncertainty
propagation; this release computes the nominal magnitude only.

#### Output bands

`output_band` is one of:

- a built-in filter band key: `gaia_g`, `gaia_bp`, `gaia_rp`, `tess`, `cheops`,
  `mauve`, and the Ariel channels `ariel_fgs1`, `ariel_fgs2`, `ariel_visphot`,
  `ariel_airs_ch0`, `ariel_airs_ch1`, `ariel_nirspec`;
- a band with a published Gaia relation: `johnson_b`, `johnson_v`, `johnson_r`,
  `cousins_i` (Johnson-Cousins), `2mass_j`, `2mass_h`, `2mass_ks` (2MASS),
  `sdss_g`, `sdss_r`, `sdss_i`, `sdss_z` (SDSS12), `hipparcos_hp` (Hipparcos),
  `tycho_bt`, `tycho_vt` (Tycho-2). The short spellings `b`, `v`, `r`, `i`, `j`,
  `h`, `ks`, `z`, `hp`, `bt`, `vt` are accepted; `r` and `i` mean the
  Johnson-Cousins bands, and the SDSS bands keep their prefix because a bare `g`
  would read as Gaia G;
- `custom` with a `filter_file`.

A band can be in both lists. `auto` needs a transmission curve installed for the
band to have a blackbody fallback: without one, sources outside the relation's
colour range stay unconverted and are reported as such.

Filters come from two directories, read together. The official curves shipped with
the release (Gaia, TESS, CHEOPS, MAUVE and the Ariel channels) live inside the
package. Downloaded and user-added curves live in the per-user data directory,
where an upgrade or reinstall cannot discard them:

| Platform | User filter library |
| --- | --- |
| Windows | `%APPDATA%\photo-cat\filters` |
| macOS | `~/Library/Application Support/photo-cat/filters` |
| Linux | `$XDG_DATA_HOME/photo-cat/filters` (default `~/.local/share/photo-cat/filters`) |

Set `PHOTO_CAT_FILTERS_DIR` to relocate the user library. Adding a mission is just
dropping its official transmission curve there as `<Mission>/<band>.dat`. A filter
left inside the package by an earlier version keeps working, since both
directories are scanned; when the same band key exists in both, the user library
wins, so a locally installed curve replaces a shipped one. More filters can be
pulled from the SVO Filter Profile Service directly in the GUI (the "Download a
filter from SVO" panel picks a facility, lists its filters, and downloads one into
the user library) or with `photo_cat.photometry.svo.download_filter`.

The blackbody path is an approximate, catalogue-level screening estimate: real
stars are not blackbodies, and the reported effective temperature is a
blackbody-equivalent colour temperature, not a physical Teff. The empirical path
reports no temperature at all, because it derives none. The output filter and its
SHA-256 checksum, the relation used with its coefficients and published scatter,
and per-run counts of how many sources each method converted are all copied into
query metadata.

## Save and run pipeline

`Save and run pipeline` writes the current GUI settings to `config.yaml`, then starts the pipeline in a separate console.

The pipeline console shows progress and the final output path.


## Validation before processing

Before PHOTO-CAT starts an expensive build or query, it validates the configuration structure and the main setting types. Search radii and fields of view must be positive, chunk and buffer sizes must be positive integers, and boolean settings must be true or false.

File paths and CSV headers are then checked by the relevant build or query stage so the error message can identify the affected input.

## CLI overrides

Every value in `config.yaml` can also be overridden from the command line for a single run.

Example:

```bash
photo-cat run --config config.yaml --field-of-view-arcsec 60 --delta-mag 4
```

The YAML file is not permanently modified. CLI overrides are derived for one command, while the original loaded configuration remains unchanged. Configuration parsing and validation do not create output folders; build and query runtime resources are created only after validation succeeds. For all available override flags and examples, see [Command-line usage](Command-line.md).
