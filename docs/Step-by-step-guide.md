# Step-by-step guide

[English](Step-by-step-guide.md) · [Italiano](Step-by-step-guide_IT.md)

This guide runs PHOTO-CAT on a small real field, the open cluster M67. It takes about ten minutes. Every step shows the graphical interface first, then the same step from the command line. All screenshots, numbers, and figures come from this run.

You need PHOTO-CAT extracted to a folder (see [Download and usage](Download-and-usage.md)) and a web browser.

| Step | What you do |
|---|---|
| [1](#1-download-the-data) | Download two small Gaia DR3 files |
| [2](#2-choose-the-files) | Choose the files |
| [3](#3-add-proper-motions-optional) | Add proper motions (optional) |
| [4](#4-set-the-search) | Set the search |
| [5](#5-run-the-pipeline) | Run the pipeline |
| [6](#6-read-the-results) | Read the results |
| [7](#7-make-figures) | Make figures |

## 1. Download the data

Open the [Gaia Archive](https://gea.esac.esa.int/archive/), go to **Search → Advanced (ADQL)**, run each query, and download the result as **CSV** into the `data/` folder of PHOTO-CAT.

**Catalogue**: every star with G ≤ 17 within 0.4° of M67. These are the possible contaminants. Save it as `data/m67_catalog.csv`.

```sql
SELECT source_id, ra, dec, phot_g_mean_mag, phot_bp_mean_mag, phot_rp_mean_mag,
       pmra, pmdec, ref_epoch
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', 132.846, 11.814, 0.4))
  AND phot_g_mean_mag <= 17
```

**Targets**: the stars to check, G ≤ 12 within 0.3°. Save it as `data/m67_targets.csv`.

```sql
SELECT source_id, ra, dec, phot_g_mean_mag
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', 132.846, 11.814, 0.3))
  AND phot_g_mean_mag <= 12
```

You get 1317 catalogue stars and 47 targets. The target circle is smaller than the catalogue circle, so every target has its whole neighbourhood in the catalogue.

> [!TIP]
> Do not open and save these files in a spreadsheet: it can round the 19-digit `source_id` values, and then no target is found.

## 2. Choose the files

Start PHOTO-CAT with `START_WINDOWS.bat` (Windows) or `sh START_UNIX.sh` (macOS/Linux). In **Files & columns**:

- **Catalog CSV**: browse to `data/m67_catalog.csv`. The column names are already the Gaia ones, so there is nothing to change.
- **Magnitude bands**: add `gaia_bp` and `gaia_rp`. This is optional; the extra bands are needed only to convert the flux into another band.
- **Targets CSV**, further down: browse to `data/m67_targets.csv`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-files-dark.png">
  <img src="images/gui-files.png" alt="Files & columns with the M67 catalogue and Gaia column names">
</picture>

Command line: the same choices are options of `photo-cat run`, collected in [step 5](#5-run-the-pipeline).

```bash
--input-catalog data/m67_catalog.csv
--magnitude-columns gaia_bp=phot_bp_mean_mag,gaia_rp=phot_rp_mean_mag
--targets-input data/m67_targets.csv
```

## 3. Add proper motions (optional)

Gaia DR3 positions refer to the year 2016.0. To check the field as it will look at the time of your observation, map the three columns below. You can also click **Insert all keys as examples** and remove the `#` in front of each line. Leave the box empty to keep the catalogue positions.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-proper-motions-dark.png">
  <img src="images/gui-proper-motions.png" alt="Proper motions box with pmra, pmdec and ref_epoch">
</picture>

Command line:

```bash
--astrometry-columns pmra=pmra,pmdec=pmdec,ref_epoch=ref_epoch
```

## 4. Set the search

In **Search settings**, use the values of the paper:

| Setting | Value | Meaning |
|---|---|---|
| Max build radius | 120″ | Must cover the aperture plus a 30″ margin when proper motions are used. |
| Query aperture radius | 47″ | Circle around each target in which neighbours count. |
| Delta magnitude | 5 | A neighbour counts if it is at most 5 mag fainter than the target. |
| Observation epoch | 2029.5 | Targets and neighbours are moved to this date with their proper motions. |
| Model mode | `top_hat` | The catalogue flux of each neighbour inside the aperture counts in full. |

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-settings-dark.png">
  <img src="images/gui-settings.png" alt="Search settings with aperture, delta magnitude and observation epoch">
</picture>

Command line:

```bash
--max-radius-arcsec 120 --field-of-view-arcsec 47 --delta-mag 5
--observation-epoch 2029.5 --contamination-model-mode top_hat
```

## 5. Run the pipeline

Click **Save and run pipeline**. A console opens, builds the neighbour index, and checks every target:

```text
Step 1 of 2 - Build neighbour index
Loaded 1317 rows.
[WARN]  9 catalog row(s) lack pmra, pmdec, or ref_epoch; they keep their catalogue position at every observation epoch.
Index saved to: …\data\output
Step 2 of 2 - Query contamination
Loaded 47 target(s) for analysis.
Results saved to: …\data\output\results\m67_targets_FoV47_dmag5_<date>.json
Targets processed: 47 (with contaminants: 34, without contaminants: 13, unresolved: 0)
PHOTO-CAT pipeline is complete.
```

The warning is expected: nine catalogue stars have no proper motion in Gaia DR3, so they stay at their 2016.0 position.

Command line: steps 2 to 5 in one command. The options change this run only; `config.yaml` stays as it is.

```bash
photo-cat run --config config.yaml \
  --input-catalog data/m67_catalog.csv \
  --magnitude-columns gaia_bp=phot_bp_mean_mag,gaia_rp=phot_rp_mean_mag \
  --targets-input data/m67_targets.csv \
  --astrometry-columns pmra=pmra,pmdec=pmdec,ref_epoch=ref_epoch \
  --max-radius-arcsec 120 --field-of-view-arcsec 47 --delta-mag 5 \
  --observation-epoch 2029.5 --contamination-model-mode top_hat
```

## 6. Read the results

Open **Results → Summarize** and click **Run**. The **Result JSON** field already points to the newest result.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-results-dark.png">
  <img src="images/gui-results.png" alt="Summarize panel with the M67 summary in the Tool output console">
</picture>

34 of the 47 targets have at least one contaminant inside 47″. *Selected flux %* is the summed flux of those contaminants as a percentage of the target flux: the median is 17.5 %, and the most crowded target reaches 395 %.

Command line, with the other **Results** panels (Screen / rank, Export, Report):

```bash
photo-cat summarize data/output/results/<result>.json
photo-cat screen    data/output/results/<result>.json --output data/output/screening.csv   # accept / review / reject
photo-cat export    data/output/results/<result>.json --format csv --output data/output/m67.csv
photo-cat report    data/output/results/<result>.json --format html
```

## 7. Make figures

In **Results → Plot**, choose **Kind** `sky-map` and **Format** `png`: the PNG map zooms on the field. The core of M67 is where the targets have more than three contaminants.

![Sky map of the 47 M67 targets coloured by number of contaminants](images/m67-sky-map.png)

**Plot → contamination-vs-magnitude** shows that the fainter targets collect more contamination, and **Publication plots** gives the distribution of contaminants per target:

<table>
  <tr>
    <td><img src="images/m67-contamination-vs-magnitude.png" alt="Selected flux fraction against target magnitude for M67"></td>
    <td><img src="images/m67-contaminant-counts.png" alt="Number of M67 targets by number of contaminants"></td>
  </tr>
</table>

Command line:

```bash
photo-cat plot data/output/results/<result>.json --kind sky-map --format png --output data/output/plots/sky-map.png
photo-cat plot data/output/results/<result>.json --kind contamination-vs-magnitude --format png --output data/output/plots/contamination-vs-magnitude.png
photo-cat publication-plots data/output/results/<result>.json --aperture-arcsec 47 --output-dir data/output/publication_plots
```

**Publication plots** also draws an all-sky map, made for large samples like the one of the paper. To rebuild the figures of the paper, follow [Reproduce the paper results](REPRODUCE_PAPER_RESULT.md). Every setting has a command-line option: see [Command-line usage](Command-line.md).

<sub>Based on Gaia DR3 data (ESA/Gaia/DPAC).</sub>
