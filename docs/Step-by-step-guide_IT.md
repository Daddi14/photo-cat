# Guida passo per passo

[English](Step-by-step-guide.md) · [Italiano](Step-by-step-guide_IT.md)

Questa guida usa PHOTO-CAT su un piccolo campo reale, l'ammasso aperto M67. Richiede una decina di minuti. Ogni passo mostra prima l'interfaccia grafica e poi lo stesso passo da riga di comando. Screenshot, numeri e grafici vengono tutti da questa run.

Serve PHOTO-CAT estratto in una cartella (vedi [Download e utilizzo](Download-and-usage_IT.md)) e un browser.

| Passo | Cosa fai |
|---|---|
| [1](#1-scarica-i-dati) | Scarichi due piccoli file da Gaia DR3 |
| [2](#2-scegli-i-file) | Scegli i file |
| [3](#3-aggiungi-i-moti-propri-opzionale) | Aggiungi i moti propri (opzionale) |
| [4](#4-imposta-la-ricerca) | Imposti la ricerca |
| [5](#5-avvia-la-pipeline) | Avvii la pipeline |
| [6](#6-leggi-i-risultati) | Leggi i risultati |
| [7](#7-crea-i-grafici) | Crei i grafici |

## 1. Scarica i dati

Apri il [Gaia Archive](https://gea.esac.esa.int/archive/), vai in **Search → Advanced (ADQL)**, esegui ciascuna query e scarica il risultato in formato **CSV** nella cartella `data/` di PHOTO-CAT.

**Catalogo**: tutte le stelle con G ≤ 17 entro 0,4° da M67. Sono i possibili contaminanti. Salvalo come `data/m67_catalog.csv`.

```sql
SELECT source_id, ra, dec, phot_g_mean_mag, phot_bp_mean_mag, phot_rp_mean_mag,
       pmra, pmdec, ref_epoch
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', 132.846, 11.814, 0.4))
  AND phot_g_mean_mag <= 17
```

**Target**: le stelle da controllare, G ≤ 12 entro 0,3°. Salvalo come `data/m67_targets.csv`.

```sql
SELECT source_id, ra, dec, phot_g_mean_mag
FROM gaiadr3.gaia_source
WHERE 1 = CONTAINS(POINT('ICRS', ra, dec), CIRCLE('ICRS', 132.846, 11.814, 0.3))
  AND phot_g_mean_mag <= 12
```

Ottieni 1317 stelle di catalogo e 47 target. Il cerchio dei target è più piccolo di quello del catalogo, così ogni target ha tutto il suo intorno nel catalogo.

> [!TIP]
> Non aprire e salvare questi file con un foglio di calcolo: può arrotondare i `source_id` da 19 cifre, e a quel punto nessun target viene trovato.

## 2. Scegli i file

Avvia PHOTO-CAT con `START_WINDOWS.bat` (Windows) o `sh START_UNIX.sh` (macOS/Linux). In **File e colonne**:

- **CSV del catalogo**: scegli `data/m67_catalog.csv`. I nomi delle colonne sono già quelli di Gaia, quindi non c'è niente da cambiare.
- **Bande di magnitudine**: aggiungi `gaia_bp` e `gaia_rp`. È opzionale: le bande in più servono solo per convertire il flusso in un'altra banda.
- **CSV dei target**, più in basso: scegli `data/m67_targets.csv`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-files-it-dark.png">
  <img src="images/gui-files-it.png" alt="File e colonne con il catalogo M67 e i nomi delle colonne Gaia">
</picture>

Da riga di comando: le stesse scelte sono opzioni di `photo-cat run`, riunite al [passo 5](#5-avvia-la-pipeline).

```bash
--input-catalog data/m67_catalog.csv
--magnitude-columns gaia_bp=phot_bp_mean_mag,gaia_rp=phot_rp_mean_mag
--targets-input data/m67_targets.csv
```

## 3. Aggiungi i moti propri (opzionale)

Le posizioni di Gaia DR3 si riferiscono all'anno 2016,0. Per controllare il campo com'è al momento della tua osservazione, associa le tre colonne qui sotto. Puoi anche premere **Inserisci tutte le chiavi come esempi** e togliere il `#` davanti a ogni riga. Lascia il riquadro vuoto per tenere le posizioni del catalogo.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-proper-motions-it-dark.png">
  <img src="images/gui-proper-motions-it.png" alt="Riquadro dei moti propri con pmra, pmdec e ref_epoch">
</picture>

Da riga di comando:

```bash
--astrometry-columns pmra=pmra,pmdec=pmdec,ref_epoch=ref_epoch
```

## 4. Imposta la ricerca

In **Impostazioni di ricerca** usa i valori del paper:

| Impostazione | Valore | Significato |
|---|---|---|
| Raggio massimo di costruzione | 120″ | Deve coprire l'apertura più un margine di 30″ quando si usano i moti propri. |
| Raggio dell'apertura di query | 47″ | Cerchio attorno a ogni target in cui i vicini contano. |
| Differenza di magnitudine | 5 | Un vicino conta se è al massimo 5 mag più debole del target. |
| Epoca di osservazione | 2029,5 | Target e vicini vengono spostati a questa data con i loro moti propri. |
| Modalità del modello | `top_hat` | Il flusso di catalogo di ogni vicino dentro l'apertura conta per intero. |

Nei campi della GUI i decimali si scrivono con il punto (`2029.5`).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-settings-it-dark.png">
  <img src="images/gui-settings-it.png" alt="Impostazioni di ricerca con apertura, differenza di magnitudine ed epoca di osservazione">
</picture>

Da riga di comando:

```bash
--max-radius-arcsec 120 --field-of-view-arcsec 47 --delta-mag 5
--observation-epoch 2029.5 --contamination-model-mode top_hat
```

## 5. Avvia la pipeline

Premi **Salva e avvia la pipeline**. Si apre una console che costruisce l'indice dei vicini e controlla ogni target:

```text
Fase 1 di 2 - Costruzione dell'indice dei vicini
Caricate 1317 righe.
[AVVISO]  9 righe del catalogo non hanno pmra, pmdec o ref_epoch; mantengono la posizione del catalogo a ogni epoca di osservazione.
Fase 2 di 2 - Calcolo della contaminazione
Risultati salvati in: …\data\output\results\m67_targets_FoV47_dmag5_<data>.json
Target elaborati: 47 (con contaminanti: 34, senza contaminanti: 13, non risolti: 0)
La pipeline PHOTO-CAT è terminata.
```

L'avviso è previsto: nove stelle del catalogo non hanno moto proprio in Gaia DR3, quindi restano nella loro posizione del 2016,0.

Da riga di comando, i passi da 2 a 5 in un solo comando. Le opzioni valgono solo per questa run; `config.yaml` resta com'è.

```bash
photo-cat --language it run --config config.yaml \
  --input-catalog data/m67_catalog.csv \
  --magnitude-columns gaia_bp=phot_bp_mean_mag,gaia_rp=phot_rp_mean_mag \
  --targets-input data/m67_targets.csv \
  --astrometry-columns pmra=pmra,pmdec=pmdec,ref_epoch=ref_epoch \
  --max-radius-arcsec 120 --field-of-view-arcsec 47 --delta-mag 5 \
  --observation-epoch 2029.5 --contamination-model-mode top_hat
```

## 6. Leggi i risultati

Apri **Risultati → Riassumi** e premi **Esegui**. Il campo **JSON dei risultati** punta già al risultato più recente.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/gui-results-it-dark.png">
  <img src="images/gui-results-it.png" alt="Pannello Riassumi con il riepilogo di M67 nella console degli strumenti">
</picture>

34 dei 47 target hanno almeno un contaminante entro 47″. Il *flusso selezionato %* è la somma del flusso di quei contaminanti in percentuale del flusso del target: la mediana è 17,5 % e il target più affollato arriva al 395 %.

Da riga di comando, insieme agli altri pannelli dei **Risultati** (Filtra / classifica, Esporta, Report):

```bash
photo-cat summarize data/output/results/<risultato>.json
photo-cat screen    data/output/results/<risultato>.json --output data/output/screening.csv   # accept / review / reject
photo-cat export    data/output/results/<risultato>.json --format csv --output data/output/m67.csv
photo-cat report    data/output/results/<risultato>.json --format html
```

## 7. Crea i grafici

In **Risultati → Grafico** scegli **Tipo** `sky-map` e **Formato** `png`: la mappa PNG ingrandisce sul campo. Il nucleo di M67 è dove i target hanno più di tre contaminanti.

![Mappa del cielo dei 47 target di M67 colorati per numero di contaminanti](images/m67-sky-map.png)

**Grafico → contamination-vs-magnitude** mostra che i target più deboli raccolgono più contaminazione, e **Grafici da pubblicazione** dà la distribuzione dei contaminanti per target:

<table>
  <tr>
    <td><img src="images/m67-contamination-vs-magnitude.png" alt="Frazione di flusso selezionato rispetto alla magnitudine del target per M67"></td>
    <td><img src="images/m67-contaminant-counts.png" alt="Numero di target di M67 per numero di contaminanti"></td>
  </tr>
</table>

Da riga di comando:

```bash
photo-cat plot data/output/results/<risultato>.json --kind sky-map --format png --output data/output/plots/sky-map.png
photo-cat plot data/output/results/<risultato>.json --kind contamination-vs-magnitude --format png --output data/output/plots/contamination-vs-magnitude.png
photo-cat publication-plots data/output/results/<risultato>.json --aperture-arcsec 47 --output-dir data/output/publication_plots
```

**Grafici da pubblicazione** disegna anche una mappa a tutto cielo, pensata per campioni grandi come quello del paper. Per rifare le figure del paper segui [Riprodurre i risultati del paper](REPRODUCE_PAPER_RESULT_IT.md). Ogni impostazione ha un'opzione da riga di comando: vedi [Uso da riga di comando](Command-line_IT.md).

<sub>Basato su dati Gaia DR3 (ESA/Gaia/DPAC).</sub>
