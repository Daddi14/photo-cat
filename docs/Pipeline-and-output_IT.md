# Pipeline e output

PHOTO-CAT ha due fasi principali di pipeline.

## Fase 1: creazione indice dei vicini

La fase di build legge il catalogo, valida le colonne configurate, converte le coordinate e crea un indice delle sorgenti vicine.

I file indice generati vengono scritti nella cartella indice/output configurata.
L'indice include `index_manifest.json`, che registra l'impronta del catalogo, il
raggio di build, il numero di sorgenti e lo stato di completamento. Checkpoint e
file finali vengono pubblicati in modo atomico, così le build interrotte possono
riprendere senza aggiungere record non confermati. Il formato dell'indice è sicuro
per costruzione: memorizza solo array NumPy senza oggetti e non carica mai payload
pickle eseguibili.

## Fase 2: query contaminazione

La fase di query carica l’indice e processa i target selezionati.

Per ogni target, PHOTO-CAT identifica le sorgenti vicine dentro il raggio
circolare di query configurato (`field_of_view_arcsec`) e applica i criteri di
magnitudine configurati. La query viene rifiutata se questo raggio supera il
raggio rappresentato dall'indice. Il flusso extra e l'elenco dei contaminanti
usano gli stessi filtri di raggio e magnitudine.

Quando l'indice contiene i moti propri e la query imposta un'epoca di osservazione
(`observation_epoch`, oppure un'epoca per target tramite `target_epoch_column`),
ogni target e i suoi vicini vengono prima spostati a quell'epoca. Sono incluse le
sorgenti che entrano nel raggio da oltre il raggio di build dell'indice.

## Modello di contaminazione e terminologia

PHOTO-CAT produce metriche di contaminazione a livello di catalogo, simili
a un'apertura circolare. È preferibile interpretarlo come strumento di
valutazione del rischio di contaminazione o di screening dei target, salvo che
un'analisi successiva aggiunga modellazione specifica della missione.

- `field_of_view_arcsec` è il raggio angolare circolare usato dalla query per
  selezionare i vicini attorno a ogni target. Nonostante il nome storico della
  chiave di configurazione, non è automaticamente un campo di vista del
  detector, una larghezza di PSF, un'apertura di estrazione o una scala di
  pixel: usa il valore che corrisponde all'apertura di screening che vuoi
  testare.
- Il raggio esterno di ricerca dei vicini è derivato, non configurato: con
  `gaussian_psf` vale `field_of_view_arcsec + sigma * influence_sigma`, dove
  `sigma = gaussian_fwhm_arcsec / 2.3548`, quindi racchiude sempre l'apertura.
  `top_hat` cerca solo entro l'apertura.
- `delta_mag` è la differenza massima di magnitudine di catalogo ammessa,
  `mag_vicino - mag_target`, perché un vicino venga selezionato.
- Un `contaminant` nell'output JSON è un vicino che supera sia il taglio sul
  raggio circolare configurato sia il taglio `delta_mag`.
- `contamination_model` registra la modalità di pesatura della query. `top_hat`
  è la stima storica non pesata con apertura circolare. `gaussian_psf` applica
  una PSF gaussiana circolare 2D dalla FWHM configurata e pesa ogni sorgente con
  la frazione del suo flusso che cade dentro l'apertura, `eta(d) / eta(0)`
  (energia racchiusa a distanza `d` rispetto a quella del target), e riporta
  inoltre metriche di flusso integrate sull'apertura (`psf_metrics`) calcolate su
  tutte le sorgenti selezionate entro il raggio di influenza, dentro o fuori
  dall'apertura.
- `flux_fraction_selected` viene calcolato sugli stessi contaminanti selezionati
  usati da `num_contaminants`, tramite rapporti di flusso da magnitudini di
  catalogo `10 ** (-0.4 * (mag_vicino - mag_target))`, ed è espresso come
  percentuale del flusso del target.
- `flux_fraction_all_neighbors` usa tutti i vicini validi dentro il raggio
  circolare di query, anche se non superano `delta_mag`.
- `flux_fraction_extra` è un alias di `flux_fraction_selected`.

La pesatura gaussiana opzionale resta un modello radiale circolare, non una
simulazione completa dello strumento. Può stimare il leakage delle sorgenti fra
apertura e raggio di influenza, cioè il flusso che le ali della loro PSF
riversano nell'apertura, ma non modella PSF asimmetriche o variabili,
pixel del detector, diffrazione o luce diffusa. La conversione opzionale può usare
un corpo nero, una relazione Gaia pubblicata o fotometria sintetica su una griglia
locale di atmosfere PHOENIX/BT-Settl. PHOTO-CAT seleziona/interpola spettri modello
esistenti; non esegue fit né genera atmosfere stellari.

## Output JSON

La fase di query scrive un file risultato JSON nella cartella di output configurata.

Ogni risultato target include:

- source ID del target
- coordinate del target
- magnitudine del target, quando disponibile
- frazione di flusso dei contaminanti selezionati
- frazione di flusso di tutti i vicini dentro il raggio
- dizionari opzionali multi-banda per le frazioni di flusso selezionate/tutti i vicini
- metriche opzionali nella banda di missione convertita, magnitudini di
  target/contaminanti, temperatura efficace e stato di conversione per target
- per PHOENIX, parametri atmosferici e provenienza, flusso target relativo,
  fattore di normalizzazione, qualità, flag di estinzione e motivo del fallback
- frazioni di flusso pesate dentro l'apertura, fuori dall'apertura e totali
- conteggi e record delle sorgenti selezionate fuori dall'apertura
- numero di vicini dentro il raggio circolare
- numero di contaminanti selezionati
- lista delle sorgenti contaminanti
- coordinate, magnitudini e separazioni dei contaminanti
- in una query con epoca di osservazione: `observation_epoch` (null per un target
  valutato con le posizioni del catalogo) e `ref_epoch`, `pmra` e `pmdec` del
  target; coordinate e separazioni di target e contaminanti sono allora quelle
  all'epoca di osservazione

Per la riproducibilità, ogni query scrive anche un metadata sidecar JSON in
`INDEX_DIR/results/metadata/`. Il sidecar registra versione di PHOTO-CAT, valori
di configurazione selezionati, numero di target, manifest dell'indice, SHA-256
del catalogo usato nella build e le note sull'ambito del modello riportate sopra.
Il sidecar include anche il checksum del filtro di conversione fotometrica opzionale
e, quando si usa un'epoca di osservazione, le impostazioni dei moti propri.
Il JSON dei risultati rimane una lista semplice di target.

Per impostazione predefinita, gli ID target invalidi o assenti dall'indice
vengono saltati con avvisi. Imposta `include_missing_targets: true` o passa
`--include-missing-targets` per conservarli nel JSON come righe con `status`
uguale a `missing_from_index` o `invalid_target_id` e metriche scientifiche
impostate a `null`.

## Riassunti, plot, report e benchmark derivati

Dopo una query, i risultati possono essere convertiti in prodotti riproducibili
adatti anche a un articolo:

```bash
photo-cat summarize INDEX_DIR/results/result.json --format json --output summary.json
photo-cat export INDEX_DIR/results/result.json --format csv --output result.csv
photo-cat plot INDEX_DIR/results/result.json --kind contaminant-counts --output counts.svg
photo-cat plot INDEX_DIR/results/result.json --kind sky-map --backend matplotlib --output sky-map.png
photo-cat plot INDEX_DIR/results/result.json --kind separations-normalized --output separations_area_norm.svg
photo-cat plot INDEX_DIR/results/result.json --kind flux-vs-separation --output flux_vs_separation.svg
photo-cat plot INDEX_DIR/results/result.json --kind sky-map --output sky-map.svg
photo-cat publication-plots INDEX_DIR/results/result.json --aperture-arcsec 47 --output-dir publication_plots
photo-cat report INDEX_DIR/results/result.json --format html --output report.html
photo-cat report INDEX_DIR/results/result.json --format pdf --output report.pdf
photo-cat provenance data/catalog.csv --output catalog_provenance.json
photo-cat benchmark --config config.yaml --output benchmark.json
photo-cat benchmark-table benchmark.json --output benchmark_table.md
photo-cat reproduce --result-json INDEX_DIR/results/result.json --output-dir reproduction
photo-cat merge-bright-stars data/gaia.csv data/bright.csv --output data/merged_catalog.csv
photo-cat screen INDEX_DIR/results/result.json --output screening.csv
photo-cat validate-results INDEX_DIR/results/result.json data/reference.csv --output validation.json --matched-output residuals.csv
```

`summarize` produce conteggi aggregati dei target, conteggi dei contaminanti
selezionati, conteggi di tutti i vicini, statistiche sulle frazioni di flusso e
statistiche sulle separazioni. `plot` scrive SVG senza dipendenze aggiuntive per
conteggi dei contaminanti, frazioni di flusso, separazioni o una semplice mappa
RA/Dec; `--backend matplotlib` abilita output più ricchi da pubblicazione,
incluse separazioni normalizzate per area e scatter plot
flusso-vs-separazione. `export` scrive tabelle target piatte CSV o Parquet.
`report` scrive un documento HTML, Markdown o PDF multipagina con riassunto e plot. `provenance`
registra checksum del catalogo e statistiche di input di base. `benchmark`
esegue le fasi selezionate e registra tempo di esecuzione più picco di
allocazioni Python via `tracemalloc`; se `psutil` è installato campiona anche la
memoria nativa RSS. Una tabella benchmark Markdown o CSV pronta per l'articolo
può essere generata con `benchmark-table`. `reproduce` raccoglie prodotti e checksum in un
manifest di riproduzione per l'articolo. `merge-bright-stars` crea un catalogo
de-duplicato da una tabella in stile Gaia più una tabella supplementare di
stelle brillanti.
`screen` crea una tabella ordinata e motivata di decisioni accept/review/reject.
`validate-results` quantifica l'accordo con una tabella esterna di contaminazione
di missione/riferimento e può esportare i residui abbinati.
`publication-plots` genera dallo stesso risultato a singola apertura la distribuzione
dei conteggi, quella delle separazioni e la mappa del cielo colourblind-safe del
manoscritto. Produce anche la separazione normalizzata per area anulare e salva
checksum di input e output in un manifest.

## Output console

La console della pipeline mostra:

- fase corrente della pipeline
- barre di progresso
- percorso di salvataggio del risultato
- riepilogo finale dei target

Il percorso del JSON salvato è evidenziato nella console, così è più facile trovarlo dopo il completamento dell’esecuzione.
