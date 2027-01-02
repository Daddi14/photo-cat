<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-light.png">
  <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-colored.png" alt="PHOTO-CAT logo" width="180">
</picture>

### Photometric Contamination Analyzer Tool

Find out which of your photometric targets share their aperture with other stars,<br>
from a Gaia catalogue to publication-ready figures, on your own computer.

[![RASTI](https://img.shields.io/badge/RASTI-10.1093%2Frasti%2Frzag101-blue)](https://doi.org/10.1093/rasti/rzag101)
[![arXiv](https://img.shields.io/badge/arXiv-2611.27677-b31b1b.svg)](https://arxiv.org/abs/2611.27677)
[![PyPI](https://img.shields.io/pypi/v/photo-cat)](https://pypi.org/project/photo-cat/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22210912.svg)](https://doi.org/10.5281/zenodo.22210912)
[![ascl:2612.006](https://img.shields.io/badge/ascl-2612.006-blue.svg?colorB=262255)](https://ascl.net/2612.006)
[![CI](https://github.com/Daddi14/photo-cat/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Daddi14/photo-cat/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10--3.13-blue)
![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

**[Step-by-step guide](docs/Step-by-step-guide.md)** · [Download](https://github.com/Daddi14/photo-cat/releases/latest) · [Documentation](#documentation) · [Reproduce the paper](docs/REPRODUCE_PAPER_RESULT.md) · [Cite](#citation) · [Italiano](README_IT.md)

</div>

<p align="center">
  <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/paper-sky-map.png" alt="All-sky map of the Gaia DR3 stars with G ≤ 12, coloured by number of contaminants" width="860">
  <br>
  <sub>Every Gaia DR3 star with G ≤ 12, coloured by the number of contaminants inside a 47″ aperture (Galletta et al. 2026).</sub>
</p>

## What it does

PHOTO-CAT checks each target against a catalogue of possible contaminants and reports which neighbours fall inside the aperture and how much flux they add.

1. **Build** a neighbour index from your catalogue, once.
2. **Query** any list of targets against it.
3. **Read** the results: summaries, accept/review/reject screening, tables, reports, and publication figures.

| | |
|---|---|
| **Contamination model** | Circular aperture, magnitude-contrast cut, top-hat or 2D Gaussian PSF weighting. |
| **Other bands** | Convert the flux into another band with a blackbody, PHOENIX/BT-Settl spectra, or published Gaia relations. |
| **Proper motions** | Move targets and neighbours to the observation epoch, with one epoch per run or per target. |
| **Scale** | Built for all-sky catalogues: the paper indexes every Gaia DR3 star to G = 17. |
| **Interface** | Graphical interface and command line, in English and Italian. Every setting has a tooltip and a command-line option. |
| **Reproducibility** | Versioned index manifests, metadata with checksums, catalogue provenance, and reproducible product bundles. |
| **Extras** | Bright-star catalogue merging, validation against reference tables, and runtime benchmarks. |

## Quick start

**With the launchers** (no Python knowledge needed)

1. Download the latest [release ZIP](https://github.com/Daddi14/photo-cat/releases/latest) and extract it.
2. Run `START_WINDOWS.bat` on Windows, or `sh START_UNIX.sh` in a terminal on macOS/Linux.
3. Choose your catalogue CSV, check the column names, and click **Save and run pipeline**.

The launchers install everything inside the project folder and never modify your system Python ([details](docs/Runtime-and-Python.md)).

**With pip** (Python 3.10–3.13)

```bash
python -m pip install photo-cat
photo-cat configure                  # open the graphical interface
photo-cat run --config config.yaml   # or run the pipeline directly
```

> **New to PHOTO-CAT?** The **[step-by-step guide](docs/Step-by-step-guide.md)** runs a real Gaia field with screenshots, in about ten minutes.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/gui-files-dark.png">
    <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/gui-files.png" alt="PHOTO-CAT graphical interface, Files and columns section" width="760">
  </picture>
</p>

## Input

A catalogue CSV, and the targets as a CSV of source IDs or a list typed in the interface.

| Catalogue column | Default name | |
|---|---|---|
| Source ID | `source_id` | required |
| Right ascension and declination, degrees | `ra`, `dec` | required |
| Magnitude | `phot_g_mean_mag` | required |
| Extra bands, stellar parameters, proper motions | for example `phot_bp_mean_mag`, `teff_gspphot`, `pmra` | optional |

Column names must match the CSV header exactly; change them in the interface if yours differ. Files must be comma-separated, use a dot as the decimal separator, and be saved as UTF-8. See [Input data](docs/Input-data.md) and [every column key you can declare](docs/Configuration.md#every-column-key-you-can-declare).

## Model scope

The current 5.1.2 model estimates contamination from **catalogue magnitudes** inside a **circular aperture**.

- **Included:** neighbours that pass the magnitude-contrast cut; optional Gaussian PSF weighting, which also counts the flux spilled in by sources centred outside the aperture; optional conversion into another band; optional proper motions to the observation epoch.
- **Not included:** spatially varying or asymmetric PSFs, detector pixels, scattered light, and parallax.

Treat the output as a screening and risk metric unless calibrated mission inputs support the selected models.

## Output

Each query writes one JSON file with the contamination metrics and the contaminant list of every target, plus a metadata file for reproducibility. The **Results** section of the interface, or the command line, turns it into products:

```bash
photo-cat summarize data/output/results/<result>.json
photo-cat screen    data/output/results/<result>.json --output screening.csv
photo-cat report    data/output/results/<result>.json --format html
photo-cat publication-plots data/output/results/<result>.json --aperture-arcsec 47 --output-dir plots
```

See [Pipeline and output](docs/Pipeline-and-output.md) and [Command-line usage](docs/Command-line.md).

## Documentation

| Using PHOTO-CAT | Maintaining PHOTO-CAT |
|---|---|
| [Step-by-step guide](docs/Step-by-step-guide.md) | [Publishing PHOTO-CAT](docs/PUBLISHING.md) |
| [Download and usage](docs/Download-and-usage.md) | [Architecture and testing boundaries](docs/Architecture.md) |
| [Input data](docs/Input-data.md) | [Public contracts](docs/Public-Contracts.md) |
| [Configuration](docs/Configuration.md) | [Development workflow](docs/Development.md) |
| [Pipeline and output](docs/Pipeline-and-output.md) | [Contributing](CONTRIBUTING.md) |
| [Command-line usage](docs/Command-line.md) | [Changelog](CHANGELOG.md) |
| [Runtime and Python](docs/Runtime-and-Python.md) | |
| [Troubleshooting](docs/Troubleshooting.md) | |
| [Reproduce the paper results](docs/REPRODUCE_PAPER_RESULT.md) | |

<details>
<summary>What is in the release folder</summary>

- `START_WINDOWS.bat`, `START_UNIX.sh`: launchers.
- `config.yaml`: the configuration, managed by the interface.
- `data/`: small example CSV files.
- `docs/`: user and maintainer documentation.
- `src/`: the PHOTO-CAT source code; `scripts/`: launcher helpers; `tests/`: automated tests.
- `LICENSE`, `CITATION.cff`, `REUSE.toml`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`.

The folders `.venv/`, `.runtime/`, logs, and outputs are created locally and should not be committed.

</details>

## Citation

If you use PHOTO-CAT in published work, please cite the paper and include the acknowledgement below.

Citation:

`Galletta, G., Favata, F., Bradley, L., et al. 2026, PHOTO-CAT - Photometric Contamination Analyzer Tool: A High-Performance Framework for Photometric Contamination Assessment, RAS Techniques and Instruments, rzag101, doi:10.1093/rasti/rzag101`

```bibtex
@ARTICLE{2026RASTI.rzag101G,
       author = {{Galletta}, G. and {Favata}, F. and {Bradley}, L. and {Saba}, A. and {Grant}, R. and {McLaren}, J. and {Harvey}, S. and {Tessenyi}, M. and {Micela}, G.},
        title = "{PHOTO-CAT - Photometric Contamination Analyzer Tool: A High-Performance Framework for Photometric Contamination Assessment}",
      journal = {RAS Techniques and Instruments},
         year = 2026,
          eid = {rzag101},
          doi = {10.1093/rasti/rzag101},
archivePrefix = {arXiv},
       eprint = {2611.27677},
 primaryClass = {astro-ph.IM}
}
```

Acknowledgement:

`This research made use of PHOTO-CAT, a Python package for catalogue-level photometric contamination risk assessment and target screening (Galletta et al. 2026, RASTI, doi:10.1093/rasti/rzag101), developed with the support of Blue Skies Space Ltd. (www.bssl.space).`

Published in RAS Techniques and Instruments ([doi:10.1093/rasti/rzag101](https://doi.org/10.1093/rasti/rzag101)); preprint available as [arXiv:2611.27677](https://arxiv.org/abs/2611.27677).

Optionally, to record the exact software version you used, also cite its Zenodo archive: [doi:10.5281/zenodo.22210912](https://doi.org/10.5281/zenodo.22210912) leads to the latest version, and each release has its own DOI listed there.

PHOTO-CAT is also registered in the Astrophysics Source Code Library as [ascl:2612.006](https://ascl.net/2612.006).

## Acknowledgements

The authors gratefully acknowledge:

- E. Drago for key contributions to the software implementation, testing workflow and the technical refinement of PHOTO-CAT.

- J. Burgio for the design and creation of the PHOTO-CAT logo and visual identity.

## License

PHOTO-CAT is distributed under the GNU General Public License v3.0 only. See [`LICENSE`](LICENSE) for the full license text.
