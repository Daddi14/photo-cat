<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-light.png">
  <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/assets/photo-cat-logo-colored.png" alt="Logo PHOTO-CAT" width="180">
</picture>

### Photometric Contamination Analyzer Tool

Scopri quali dei tuoi target fotometrici condividono l'apertura con altre stelle,<br>
da un catalogo Gaia fino ai grafici pronti per la pubblicazione, sul tuo computer.

[![RASTI](https://img.shields.io/badge/RASTI-10.1093%2Frasti%2Frzag101-blue)](https://doi.org/10.1093/rasti/rzag101)
[![arXiv](https://img.shields.io/badge/arXiv-2611.27677-b31b1b.svg)](https://arxiv.org/abs/2611.27677)
[![PyPI](https://img.shields.io/pypi/v/photo-cat)](https://pypi.org/project/photo-cat/)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22210912.svg)](https://doi.org/10.5281/zenodo.22210912)
[![ascl:2612.006](https://img.shields.io/badge/ascl-2612.006-blue.svg?colorB=262255)](https://ascl.net/2612.006)
[![CI](https://github.com/Daddi14/photo-cat/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Daddi14/photo-cat/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10--3.13-blue)
![Piattaforme](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

**[Guida passo per passo](docs/Step-by-step-guide_IT.md)** · [Download](https://github.com/Daddi14/photo-cat/releases/latest) · [Documentazione](#documentazione) · [Riprodurre il paper](docs/REPRODUCE_PAPER_RESULT_IT.md) · [Citazione](#citazione) · [English](README.md)

</div>

<p align="center">
  <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/paper-sky-map.png" alt="Mappa a tutto cielo delle stelle Gaia DR3 con G ≤ 12, colorate per numero di contaminanti" width="860">
  <br>
  <sub>Ogni stella di Gaia DR3 con G ≤ 12, colorata per numero di contaminanti entro un'apertura di 47″ (Galletta et al. 2026).</sub>
</p>

## Cosa fa

PHOTO-CAT confronta ogni target con un catalogo di possibili contaminanti e riporta quali vicini cadono nell'apertura e quanto flusso aggiungono.

1. **Costruisci** una volta l'indice dei vicini dal tuo catalogo.
2. **Interroga** l'indice con qualsiasi lista di target.
3. **Leggi** i risultati: riepiloghi, classificazione accept/review/reject, tabelle, report e grafici da pubblicazione.

| | |
|---|---|
| **Modello di contaminazione** | Apertura circolare, taglio sul contrasto di magnitudine, pesatura top-hat o con PSF gaussiana 2D. |
| **Altre bande** | Conversione del flusso in un'altra banda con corpo nero, spettri PHOENIX/BT-Settl o relazioni Gaia pubblicate. |
| **Moti propri** | Target e vicini spostati all'epoca di osservazione, con un'epoca per run o per target. |
| **Scala** | Pensato per cataloghi a tutto cielo: il paper indicizza ogni stella di Gaia DR3 fino a G = 17. |
| **Interfaccia** | Interfaccia grafica e riga di comando, in italiano e inglese. Ogni impostazione ha un suggerimento e un'opzione da riga di comando. |
| **Riproducibilità** | Manifest dell'indice con versione, metadati con checksum, provenienza del catalogo e bundle di prodotti riproducibili. |
| **Extra** | Unione di cataloghi di stelle brillanti, validazione rispetto a tabelle di riferimento e benchmark dei tempi. |

## Avvio rapido

**Con i launcher** (non serve conoscere Python)

1. Scarica lo [ZIP dell'ultima release](https://github.com/Daddi14/photo-cat/releases/latest) ed estrailo.
2. Avvia `START_WINDOWS.bat` su Windows, oppure `sh START_UNIX.sh` da terminale su macOS/Linux.
3. Scegli il CSV del catalogo, controlla i nomi delle colonne e premi **Salva e avvia la pipeline**.

I launcher installano tutto dentro la cartella del progetto e non modificano mai il Python di sistema ([dettagli](docs/Runtime-and-Python_IT.md)).

**Con pip** (Python 3.10–3.13)

```bash
python -m pip install photo-cat
photo-cat configure                  # apre l'interfaccia grafica
photo-cat run --config config.yaml   # oppure avvia direttamente la pipeline
```

> **Nuovo su PHOTO-CAT?** La **[guida passo per passo](docs/Step-by-step-guide_IT.md)** analizza un vero campo Gaia con gli screenshot, in una decina di minuti.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/gui-files-it-dark.png">
    <img src="https://raw.githubusercontent.com/Daddi14/photo-cat/main/docs/images/gui-files-it.png" alt="Interfaccia grafica di PHOTO-CAT, sezione File e colonne" width="760">
  </picture>
</p>

## Input

Un CSV del catalogo, e i target come CSV di source ID oppure come lista scritta nell'interfaccia.

| Colonna del catalogo | Nome predefinito | |
|---|---|---|
| Source ID | `source_id` | obbligatoria |
| Ascensione retta e declinazione, gradi | `ra`, `dec` | obbligatorie |
| Magnitudine | `phot_g_mean_mag` | obbligatoria |
| Bande aggiuntive, parametri stellari, moti propri | per esempio `phot_bp_mean_mag`, `teff_gspphot`, `pmra` | opzionali |

I nomi delle colonne devono coincidere esattamente con l'intestazione del CSV; se i tuoi sono diversi, cambiali nell'interfaccia. I file devono essere separati da virgole, usare il punto come separatore decimale ed essere salvati in UTF-8. Vedi [Dati di input](docs/Input-data_IT.md) e [tutte le chiavi di colonna dichiarabili](docs/Configuration_IT.md#tutte-le-chiavi-di-colonna-dichiarabili).

## Ambito del modello

Il modello attuale di PHOTO-CAT 5.1.2 stima la contaminazione dalle **magnitudini di catalogo** dentro un'**apertura circolare**.

- **Incluso:** i vicini che superano il taglio sul contrasto di magnitudine; la pesatura opzionale con PSF gaussiana, che conta anche il flusso portato dentro da sorgenti centrate fuori dall'apertura; la conversione opzionale in un'altra banda; i moti propri opzionali fino all'epoca di osservazione.
- **Non incluso:** PSF variabili nel campo o asimmetriche, pixel del rivelatore, luce diffusa e parallasse.

Considera l'output una metrica di screening e di rischio, a meno che input di missione calibrati supportino i modelli scelti.

## Output

Ogni query scrive un file JSON con le metriche di contaminazione e la lista dei contaminanti di ogni target, più un file di metadati per la riproducibilità. La sezione **Risultati** dell'interfaccia, o la riga di comando, lo trasforma in prodotti:

```bash
photo-cat summarize data/output/results/<risultato>.json
photo-cat screen    data/output/results/<risultato>.json --output screening.csv
photo-cat report    data/output/results/<risultato>.json --format html
photo-cat publication-plots data/output/results/<risultato>.json --aperture-arcsec 47 --output-dir plots
```

Vedi [Pipeline e output](docs/Pipeline-and-output_IT.md) e [Uso da riga di comando](docs/Command-line_IT.md).

## Documentazione

| Usare PHOTO-CAT | Manutenzione di PHOTO-CAT |
|---|---|
| [Guida passo per passo](docs/Step-by-step-guide_IT.md) | [Pubblicazione PHOTO-CAT](docs/PUBLISHING_IT.md) |
| [Download e utilizzo](docs/Download-and-usage_IT.md) | [Architettura e confini dei test](docs/Architecture_IT.md) |
| [Dati di input](docs/Input-data_IT.md) | [Contratti pubblici](docs/Public-Contracts_IT.md) |
| [Configurazione](docs/Configuration_IT.md) | [Workflow di sviluppo](docs/Development_IT.md) |
| [Pipeline e output](docs/Pipeline-and-output_IT.md) | [Contribuire](CONTRIBUTING.md) |
| [Uso da riga di comando](docs/Command-line_IT.md) | [Changelog](CHANGELOG.md) |
| [Runtime e Python](docs/Runtime-and-Python_IT.md) | |
| [Risoluzione problemi](docs/Troubleshooting_IT.md) | |
| [Riprodurre i risultati del paper](docs/REPRODUCE_PAPER_RESULT_IT.md) | |

<details>
<summary>Cosa contiene la cartella della release</summary>

- `START_WINDOWS.bat`, `START_UNIX.sh`: i launcher.
- `config.yaml`: la configurazione, gestita dall'interfaccia.
- `data/`: piccoli file CSV di esempio.
- `docs/`: documentazione per utenti e manutentori.
- `src/`: il codice sorgente di PHOTO-CAT; `scripts/`: helper dei launcher; `tests/`: test automatici.
- `LICENSE`, `CITATION.cff`, `REUSE.toml`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`.

Le cartelle `.venv/`, `.runtime/`, i log e gli output vengono creati localmente e non vanno inclusi nei commit.

</details>

## Citazione

Se usi PHOTO-CAT in un lavoro pubblicato, cita il paper e includi il ringraziamento qui sotto.

Citazione:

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

Ringraziamento:

`This research made use of PHOTO-CAT, a Python package for catalogue-level photometric contamination risk assessment and target screening (Galletta et al. 2026, RASTI, doi:10.1093/rasti/rzag101), developed with the support of Blue Skies Space Ltd. (www.bssl.space).`

Pubblicato su RAS Techniques and Instruments ([doi:10.1093/rasti/rzag101](https://doi.org/10.1093/rasti/rzag101)); preprint disponibile come [arXiv:2611.27677](https://arxiv.org/abs/2611.27677).

In aggiunta, se vuoi indicare la versione esatta del software usata, puoi citare anche il suo archivio Zenodo: [doi:10.5281/zenodo.22210912](https://doi.org/10.5281/zenodo.22210912) porta all'ultima versione, e lì ogni release ha il proprio DOI.

PHOTO-CAT è registrato anche nell'Astrophysics Source Code Library come [ascl:2612.006](https://ascl.net/2612.006).

## Ringraziamenti

Gli autori ringraziano:

- E. Drago per i contributi fondamentali all'implementazione del software, al processo di testing e al perfezionamento tecnico di PHOTO-CAT.

- J. Burgio per la progettazione e la creazione del logo e dell'identità visiva di PHOTO-CAT.

## Licenza

PHOTO-CAT è distribuito solo con licenza GNU General Public License v3.0. Vedi [`LICENSE`](LICENSE) per il testo completo della licenza.
