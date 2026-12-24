# Dati di input

PHOTO-CAT lavora con file CSV in input.

## Catalogo CSV

Il CSV catalogo è la tabella sorgente principale usata per creare l’indice dei vicini.

Le colonne attese di default sono:

- `source_id`
- `ra`
- `dec`
- `phot_g_mean_mag`

I valori `source_id` devono essere univoci anche dopo la normalizzazione numerica
(`1` e `001` sono ambigui). `ra` deve essere finito e compreso in `[0, 360)`,
`dec` in `[-90, 90]` e `phot_g_mean_mag` deve essere finito.

Per la conversione PHOENIX includi e mappa le colonne atmosferiche Gaia
disponibili. La terna preferita è `teff_gspphot_phoenix`,
`logg_gspphot_phoenix` e `mh_gspphot_phoenix`; gli intervalli `_lower`/`_upper`
e `azero_gspphot_phoenix` sono opzionali. Le colonne GSP-Spec, GSP-Phot best
library, massa/raggio FLAME e BP/RP abilitano i fallback documentati. A differenza
dei quattro campi obbligatori del catalogo, i valori atmosferici possono mancare
nelle singole righe.

Per spostare le posizioni a un'epoca di osservazione, includi e mappa i moti
propri: `pmra` e `pmdec` in mas/anno (`pmra` include cos(dec), come in Gaia) e
l'epoca di ogni posizione, `ref_epoch`, come anno giuliano decimale. `ref_epoch`
può essere una colonna, necessaria quando il catalogo unisce release con epoche
diverse, oppure un solo anno per tutto il file. I moti propri possono mancare
nelle singole righe; quelle sorgenti restano dove le colloca il catalogo.

## CSV target

Il CSV target identifica le sorgenti da interrogare usando l’indice dei vicini creato.

La colonna identificatore target predefinita è:

- `source_id`

I valori target devono corrispondere agli ID del catalogo.

Una colonna opzionale, indicata con `target_epoch_column`, può dare a ogni target
la propria epoca di osservazione come anno giuliano decimale (per esempio
`2029.5`). Le celle vuote usano `observation_epoch`. Lo stesso target può
comparire su più righe con epoche diverse.

## Target manuali

PHOTO-CAT può anche usare una lista manuale di source ID target invece di un CSV target.

È utile per controlli rapidi o piccole liste di target.

## Nomi colonne

I nomi delle colonne sono case-sensitive. Devono corrispondere esattamente all’header del CSV.

Se il tuo catalogo usa nomi diversi, configurali nella configurazione grafica prima di eseguire la pipeline.

## Come PHOTO-CAT controlla i file

Entrambi i file CSV devono essere testo UTF-8, separati da virgole, con il punto
come separatore decimale. PHOTO-CAT li controlla prima di usarli:

- Una riga con più o meno campi dell'header interrompe l'esecuzione e viene
  mostrata. Di solito indica una virgola decimale (`12,5`) o una virgola dentro un
  valore senza virgolette, che altrimenti sposterebbe il resto della riga nelle
  colonne sbagliate.
- Un file salvato con un'altra codifica, o separato da punti e virgola o
  tabulazioni, interrompe l'esecuzione con le istruzioni per salvarlo di nuovo come
  CSV UTF-8.
- Una riga del catalogo con RA, Dec o magnitudine mancanti, testuali o fuori
  intervallo viene scartata con un avviso che indica il numero di riga. Le
  magnitudini fuori da -5 a 35 sono fuori intervallo: sono segnaposto come 99 o
  -9999, che altrimenti dominerebbero la contaminazione.
- Testo, infiniti o magnitudini segnaposto nelle colonne facoltative (bande extra,
  parametri stellari) vengono trattati come mancanti, con un avviso che indica le
  righe.
- Gli ID dei target vengono letti come testo, quindi una cella vuota non trasforma
  più `2` in `2.0`.
- Le impostazioni sconosciute in `config.yaml`, di solito errori di battitura,
  vengono elencate in un avviso.

## File di esempio

La cartella `data/` include piccoli file di esempio:

- `example_catalog.csv`
- `example_targets.csv`

Servono solo a testare il workflow. Sostituiscili con cataloghi e target reali per l’analisi.

## Selezioni di catalogo riproducibili

PHOTO-CAT registra il digest SHA-256 del CSV catalogo nel manifest dell'indice,
ma non può dedurre come quel CSV sia stato prodotto. Per analisi
pubblicabili o verificabili, conserva la provenienza del catalogo accanto alla
run:

- release e servizio di catalogo esatti, per esempio una tabella Gaia DR/EDR;
- query esatta, tagli di qualità, limiti di magnitudine, regione di cielo e
  limiti di righe;
- eventuali input di cross-match, per esempio selezioni dal Bright Star Catalog;
- nome del CSV esportato e checksum;
- `config.yaml` o comando CLI usato per build e query.

Usa `photo-cat --version`, `photo-cat build-index ...` e `photo-cat query ...`
in script o notebook in modo che la sequenza di comandi sia rieseguibile. I
metadata sidecar in `INDEX_DIR/results/metadata/` registrano versione di PHOTO-CAT,
impostazioni della query, manifest dell'indice e ambito del modello per ogni
file risultato.

Vedi `docs/gaia_selection_example.txt` per un template testuale da compilare con
le selezioni Gaia/Bright Star Catalog esatte usate da un articolo. La cartella
`examples/reproducibility/` contiene anche template ADQL/config e un piccolo script per
rigenerare riassunti, plot SVG e report da un JSON di risultati query.
