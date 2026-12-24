# Configurazione

PHOTO-CAT salva la configurazione di esecuzione nel file `config.yaml` nella cartella principale.

Il modo consigliato per modificare questo file è usare la configurazione grafica aperta da `START_WINDOWS.bat` o `START_UNIX.sh`.

## Sezioni principali

La configurazione controlla:

- lingua dell'interfaccia (`en` o `it`)
- percorso del catalogo di input
- percorso del file target o target manuali
- mapping delle colonne del catalogo
- cartella di output
- percorsi dell’indice dei vicini
- opzioni della fase di build
- opzioni della fase di query
- modalità di esecuzione

## Lingua dell'interfaccia

Il valore `interface.language` seleziona la lingua mostrata all'utente:

```yaml
interface:
  language: it  # en oppure it
```

Si applica a GUI, tooltip, guida CLI, messaggi della console, avvisi ed errori previsti. Il selettore della lingua nella GUI aggiorna subito l'interfaccia e salva la scelta nella configurazione. Le etichette scientifiche dei grafici restano intenzionalmente in inglese, per mantenere le figure coerenti fra esecuzioni e adatte alla pubblicazione internazionale.

## Gestione percorsi del catalogo

Quando viene selezionato un CSV catalogo nella GUI, PHOTO-CAT può inizializzare percorsi collegati come file target, cartella output/indice e cartella indice per la query.

I valori restano modificabili prima dell’esecuzione.

## Fase di build

La fase di build crea un indice dei vicini dal catalogo.

Usala quando cambiano catalogo, colonne coordinate, raggio di ricerca o cartella output/indice.

Colonne opzionali di magnitudine multi-banda possono essere salvate nell'indice
per confronti successivi di screening:

```yaml
build_neighbors_index:
  io:
    magnitude_columns:
      gaia_g: phot_g_mean_mag
      gaia_bp: phot_bp_mean_mag
      gaia_rp: phot_rp_mean_mag
```

`gaia_g` usa per impostazione predefinita la colonna `phot_g_mean_mag`
configurata. Le bande aggiuntive vengono scritte come array numerici e
registrate in `index_manifest.json`.

I parametri atmosferici per PHOENIX vengono conservati separatamente dalle
magnitudini. Mappa tutte le colonne Gaia disponibili nell'input; i singoli valori
possono essere mancanti perché la conversione applica e registra il fallback per
ogni sorgente:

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

Le colonne opzionali GSP-Spec (`teff_gspspec`, `logg_gspspec`, `mh_gspspec`),
GSP-Phot best library (`teff_gspphot`, `logg_gspphot`, `mh_gspphot`) e FLAME
(`mass_flame`, `radius_flame`) usano la stessa sintassi chiave-colonna.

### Moti propri

I moti propri sono opzionali. Senza di essi ogni posizione resta fissa, esattamente
come nelle versioni precedenti. Con essi una query può spostare i target e i loro
vicini dall'epoca del catalogo all'epoca dell'osservazione:

```yaml
build_neighbors_index:
  io:
    astrometry_columns:
      pmra: pmra            # mas/anno, include cos(dec) come in Gaia
      pmdec: pmdec          # mas/anno
      ref_epoch: ref_epoch  # una colonna, oppure un solo anno giuliano come 2016.0
```

Le tre chiavi vanno indicate insieme. `ref_epoch` indica una colonna con l'epoca di
ogni riga, necessaria per un catalogo che unisce più release (per esempio Gaia DR3
a 2016.0 accanto a una tabella di stelle brillanti a 2000.0), oppure un solo anno
giuliano decimale per tutto il catalogo: `2016.0` per Gaia DR3, `2015.5` per
Gaia DR2. Le righe senza moto proprio o epoca, come le soluzioni Gaia a due
parametri, restano nella posizione del catalogo a ogni epoca. Un moto proprio
totale oltre 20000 mas/anno, o un'epoca fuori da 1800-2300 (un MJD o JD inserito
per errore), interrompe la build indicando le righe responsabili, e lo stesso vale
per un testo in queste colonne (per esempio una virgola decimale, `12,5`). Le epoche
si possono scrivere anche come `J2016.0`. Le tre chiavi devono indicare tre colonne
diverse, nessuna già usata per un'altra grandezza.

L'indice dei vicini viene comunque costruito sulle posizioni del catalogo, quindi
un solo indice serve per qualunque epoca di osservazione.

### Tutte le chiavi di colonna dichiarabili

I riquadri della GUI in **File e colonne** e le mappe YAML qui sopra accettano una
riga `chiave=colonna_catalogo` per voce. Il pulsante **Inserisci tutte le chiavi
come esempi** sotto ogni riquadro aggiunge tutte le chiavi accettate come righe
commentate, già compilate con il nome della colonna dell'archivio Gaia; togli il `#`
davanti alle righe presenti nel tuo catalogo e correggi i nomi delle colonne. Le
righe che iniziano con `#` sono ignorate.

| Riquadro / mappa YAML | Chiavi |
|---|---|
| Bande di magnitudine / `magnitude_columns` | `gaia_bp`, `gaia_rp` (servono alle conversioni di banda) e qualsiasi nome di banda di output letto direttamente da una colonna, per esempio `tess`, `2mass_j`, `2mass_h`, `2mass_ks` |
| Parametri stellari / `stellar_parameter_columns` | `teff_gspphot_phoenix`, `logg_gspphot_phoenix`, `mh_gspphot_phoenix`; `teff_gspspec`, `logg_gspspec`, `mh_gspspec`; `teff_gspspec_ann`, `logg_gspspec_ann`, `mh_gspspec_ann`; `teff_gspphot`, `logg_gspphot`, `mh_gspphot`; `mass_flame`, `radius_flame`; `azero_gspphot_phoenix`; `libname_best_gspphot`, `logposterior_gspphot_phoenix`, `mcmcaccept_gspphot_phoenix`; i limiti `_lower`/`_upper` dei tre parametri PHOENIX |
| Moti propri / `astrometry_columns` | `pmra`, `pmdec`, `ref_epoch` (nome di colonna oppure un solo anno giuliano) |

## Fase di query

La fase di query legge un indice esistente e processa i target selezionati.

Usala quando l’indice esiste già e devi solo interrogare target o modificare opzioni di query.

Il modello di contaminazione predefinito è `top_hat`, che conserva la stima
storica catalogo/apertura. In alternativa si può selezionare una PSF gaussiana
circolare 2D, che pesa ogni sorgente con la frazione del suo flusso che cade dentro l'apertura:

```yaml
query_contamination_from_index:
  settings:
    field_of_view_arcsec: 47.0       # apertura di estrazione/screening
    contamination_bands: [gaia_g, gaia_bp, gaia_rp]
    contamination_model:
      mode: gaussian_psf
      gaussian_fwhm_arcsec: 2.0      # larghezza a metà altezza della PSF
      influence_sigma: 5.0           # quanti sigma di leakage considerare
```

Con `gaussian_psf` ogni sorgente a distanza angolare `d` dal centro
dell'apertura è pesata con `eta(d; R, sigma) / eta(0; R, sigma)`, dove `eta` è la
frazione della sua PSF gaussiana circolare che cade dentro l'apertura di raggio
`R` (l'energia racchiusa, una CDF chi-quadro non centrale con due gradi di
libertà) e `sigma = gaussian_fwhm_arcsec / 2.3548`. Viene contato solo il flusso
che entra davvero nell'apertura, rispetto al flusso del target raccolto
dall'apertura.

Il raggio esterno di influenza **non si configura direttamente**: si ricava come
`field_of_view_arcsec + sigma * influence_sigma`, perché una sorgente centrata
fuori dall'apertura vi riversa ancora flusso finché le ali della sua PSF
raggiungono il bordo dell'apertura. Con i valori qui sopra `sigma = 0.849"`,
l'estensione della PSF è `4.25"` e il raggio di influenza è `51.25"`. Se supera
il raggio di build dell'indice, PHOTO-CAT ricalcola i vicini direttamente dal
catalogo per i target interrogati, operazione più lenta per target.

`top_hat` non ha una scala PSF, quindi cerca solo entro il raggio di apertura.

Oltre ai pesi, `gaussian_psf` riporta anche metriche integrate sull'apertura
(`effective_target_flux`, `effective_contaminating_flux`, `contamination_ratio`,
`target_purity`), che integrano la gaussiana circolare sull'apertura disassata.

Resta un'approssimazione a livello di catalogo per lo screening, salvo che la
FWHM provenga da una calibrazione PSF specifica dello strumento.

### Epoca di osservazione

Con un indice costruito con `astrometry_columns`, imposta l'epoca in cui il campo
viene osservato, come anno giuliano decimale:

```yaml
query_contamination_from_index:
  io:
    target_epoch_column: obs_epoch   # opzionale: un'epoca per target nel CSV dei target
  settings:
    observation_epoch: 2029.5        # usata da ogni target senza una propria epoca
```

Un target con un'epoca, dalla sua cella del CSV o da `observation_epoch`, viene
valutato spostando a quell'epoca sé stesso e tutti i vicini; coordinate e
separazioni riportate sono quelle all'epoca di osservazione. Un target senza
nessuna delle due usa le posizioni del catalogo. Chiedere un'epoca su un indice
senza moti propri è un errore, non viene ignorato in silenzio.

Le sorgenti che entrano nel raggio d'influenza da oltre il raggio di build
dell'indice vengono trovate senza ricostruire l'indice: PHOTO-CAT aggiunge ogni
sorgente che si muove più del margine lasciato tra il raggio di build e il raggio
d'influenza più il moto del target stesso. Quando quel margine è sotto i 30
arcosecondi, i target interessati vengono cercati direttamente nel catalogo, che
carica in memoria gli array completi delle coordinate. Per restare sul percorso a
bassa memoria, costruisci l'indice con `max_radius_arcsec` almeno pari al raggio
d'influenza più 30 arcosecondi più il moto massimo dei target (moto proprio per
gli anni fra le epoche).

Il modello di moto è un moto rettilineo nello spazio con velocità radiale nulla.
Parallasse annua, accelerazione prospettica e incertezze dei moti propri non sono
modellate.

### Conversione fotometrica di banda

Per default la contaminazione è stimata nella banda del catalogo. Una conversione
opzionale la stima invece in una banda di missione:

```yaml
query_contamination_from_index:
  settings:
    photometric_conversion:
      output_band: tess          # un filtro integrato, una banda con relazione
                                 # Gaia pubblicata (johnson_v, 2mass_ks, ...),
                                 # o "custom"
      conversion_method: blackbody   # blackbody | gaia_empirical | auto | phoenix
      filter_file:               # serve solo quando output_band è custom
      catalog: gaia_dr3
      phoenix_grid_path: data/phoenix_grid  # obbligatorio per phoenix
      apply_extinction: false
      extinction_rv: 3.1
```

La banda di uscita selezionata diventa la banda di riferimento per il taglio in
differenza di magnitudine, la lista dei contaminanti, le frazioni di flusso
principali, i conteggi e le metriche PSF. Se quella banda esatta è già presente
nell'indice (per esempio `gaia_bp` o `gaia_rp`), PHOTO-CAT usa direttamente le
magnitudini nominali del catalogo e non esegue alcuna conversione.

Altrimenti la conversione viene eseguita. Blackbody e conversione empirica
richiedono le bande colore del catalogo (BP, RP) memorizzate con
`magnitude_columns` durante la build. PHOENIX richiede solo Gaia G e una terna
atmosferica completa; BP/RP sono opzionali e abilitano il fallback di temperatura
e il fallback finale blackbody. PHOTO-CAT carica automaticamente questi input:
non è necessario ripeterli in `contamination_bands`.

#### Metodi di conversione

| `conversion_method` | Cosa fa | Quando usarlo |
| --- | --- | --- |
| `blackbody` (default) | Conversione approssimata basata sulla SED: il colore BP-RP fornisce una temperatura equivalente di corpo nero e quello spettro viene integrato nella curva di trasmissione della banda. | Qualsiasi banda con una curva di trasmissione, comprese le bande di missione e i profili forniti dall'utente. |
| `gaia_empirical` | Trasformazione empirica basata sul colore, calibrata sulla fotometria Gaia per uno specifico sistema fotometrico pubblicato. Non assume alcun modello spettrale. | I sistemi fotometrici per cui Gaia pubblica relazioni, entro il loro intervallo di colore calibrato. |
| `auto` | Usa la trasformazione empirica Gaia quando esiste una relazione calibrata e la sorgente rientra nel suo intervallo di validità; altrimenti ricade sulla conversione blackbody. | Cataloghi misti, in cui alcune sorgenti cadono fuori dall'intervallo di colore calibrato. |
| `phoenix` | Interpola uno spettro PHOENIX/BT-Settl locale in Teff/logg/[M/H], applica opzionalmente l'estinzione, lo normalizza su Gaia G e integra il filtro target esistente. | Conversione SED fisica per sorgenti con parametri atmosferici; applica per sorgente il fallback blackbody esistente. |

Con `blackbody`, `m_out = m_anchor - 2.5*log10(R)` con
`R = F_out(Teff)/F_anchor(Teff)`. Poiché la contaminazione usa solo rapporti di
flusso nella stessa banda, lo zero-point di uscita si cancella e si mantiene
quello della banda di ancoraggio.

Con `gaia_empirical` si valuta direttamente il polinomio pubblicato
`G - X = sum(c_n * (BP-RP)^n)`, quindi `X = G - polinomio(BP-RP)`. Le relazioni,
i loro intervalli di validità in colore e la dispersione pubblicata provengono
dalla documentazione Gaia DR3, Sez. 5.5.1, Tabelle 5.9-5.10 (Riello et al. 2021,
A&A 649, A3). Nulla viene estrapolato: una sorgente il cui colore cade fuori
dall'intervallo pubblicato viene riportata con
`conversion_status: colour_outside_valid_range` e lasciata non convertita, e una
banda senza relazione pubblicata viene rifiutata già in fase di configurazione.

Non esiste alcuna relazione Gaia verso le bande di missione. Ariel, MAUVE, TESS,
CHEOPS e i filtri SVO si convertono con `blackbody` (o con `auto`, che lo
seleziona automaticamente per loro); `gaia_empirical` su una banda simile è un
errore, non una scelta della relazione più vicina.

#### Griglia PHOENIX locale

`phoenix_grid_path` indica una cartella contenente `grid_index.csv` (oppure il CSV
stesso). L'indice richiede queste colonne:

```text
teff,logg,mh,filename
```

Ogni filename è relativo all'indice e identifica uno spettro a due colonne
lunghezza d'onda/flusso. Le colonne opzionali `wavelength_unit` (`nm`, `angstrom`,
`micron`) e `flux_kind` (`energy`, il valore predefinito per F-lambda PHOENIX,
oppure `photon`) rendono esplicita la preparazione della griglia. PHOTO-CAT carica
gli spettri su richiesta e li mantiene in cache; non interroga SVO durante la query.

L'interpolazione usa Teff, logg e [M/H]. Una cella è valida solo se esistono tutti
i vertici necessari all'interpolazione trilineare, evitando di attraversare buchi
di una griglia BT-Settl irregolare. I parametri vengono scelti nell'ordine:
terna Gaia GSP-Phot PHOENIX, terna GSP-Spec, terna GSP-Phot best library, poi i
fallback per parametro ([M/H] solare, massa/raggio FLAME per logg, temperatura da
BP-RP). Se la terna resta incompleta, è fuori griglia o produce fotometria
sintetica non valida, viene usata la conversione blackbody esistente quando BP/RP
sono disponibili.

L'estinzione opzionale usa `azero_gspphot_phoenix` e una legge CCM89 con
`extinction_rv` configurabile. Gli output conservano `sed_model`, Teff/logg/[M/H]
e le loro provenienze, `normalization_factor`, `quality` e `fallback_reason`. Gli
intervalli lower/upper PHOENIX configurati vengono conservati per una futura
propagazione delle incertezze; questa versione calcola solo il valore nominale.

#### Bande di uscita

`output_band` può essere:

- la chiave di un filtro integrato: `gaia_g`, `gaia_bp`, `gaia_rp`, `tess`,
  `cheops`, `mauve` e i canali Ariel `ariel_fgs1`, `ariel_fgs2`, `ariel_visphot`,
  `ariel_airs_ch0`, `ariel_airs_ch1`, `ariel_nirspec`;
- una banda con relazione Gaia pubblicata: `johnson_b`, `johnson_v`, `johnson_r`,
  `cousins_i` (Johnson-Cousins), `2mass_j`, `2mass_h`, `2mass_ks` (2MASS),
  `sdss_g`, `sdss_r`, `sdss_i`, `sdss_z` (SDSS12), `hipparcos_hp` (Hipparcos),
  `tycho_bt`, `tycho_vt` (Tycho-2). Sono accettate anche le forme brevi `b`, `v`,
  `r`, `i`, `j`, `h`, `ks`, `z`, `hp`, `bt`, `vt`; `r` e `i` indicano le bande
  Johnson-Cousins e le bande SDSS mantengono il prefisso perché una `g` isolata
  si leggerebbe come la G di Gaia;
- `custom` con un `filter_file`.

Una banda può comparire in entrambi gli elenchi. Perché `auto` abbia un fallback
blackbody serve una curva di trasmissione installata per quella banda: senza,
le sorgenti fuori dall'intervallo di colore della relazione restano non convertite
e vengono riportate come tali.

I filtri arrivano da due cartelle, lette insieme. Le curve ufficiali distribuite
con la release (Gaia, TESS, CHEOPS, MAUVE e i canali Ariel) stanno dentro il
package. Le curve scaricate e quelle aggiunte dall'utente stanno nella cartella
dati dell'utente, dove un aggiornamento o una reinstallazione non può cancellarle:

| Piattaforma | Libreria filtri utente |
| --- | --- |
| Windows | `%APPDATA%\photo-cat\filters` |
| macOS | `~/Library/Application Support/photo-cat/filters` |
| Linux | `$XDG_DATA_HOME/photo-cat/filters` (default `~/.local/share/photo-cat/filters`) |

Imposta `PHOTO_CAT_FILTERS_DIR` per spostare la libreria utente. Aggiungere una
missione significa solo mettere lì la sua curva ufficiale come
`<Missione>/<banda>.dat`. Un filtro lasciato dentro il package da una versione
precedente continua a funzionare, perché entrambe le cartelle vengono scandite; se
la stessa chiave di banda esiste in entrambe vince la libreria utente, così una
curva installata localmente sostituisce una distribuita. Altri filtri si possono
scaricare dal SVO Filter Profile Service direttamente nella GUI (il pannello
"Scarica un filtro da SVO" sceglie una facility, ne elenca i filtri e ne scarica
uno nella libreria utente) o con `photo_cat.photometry.svo.download_filter`.

Il percorso blackbody è una stima approssimata a livello di catalogo per lo
screening: le stelle reali non sono corpi neri e la temperatura efficace riportata
è una temperatura di colore equivalente di corpo nero, non una Teff fisica. Il
percorso empirico non riporta alcuna temperatura, perché non ne deriva nessuna.
Il filtro di uscita con il suo checksum SHA-256, la relazione usata con i suoi
coefficienti e la dispersione pubblicata, e i conteggi per run di quante sorgenti
ha convertito ciascun metodo finiscono tutti nei metadata della query.

## Salva e avvia la pipeline

`Salva e avvia la pipeline` scrive le impostazioni correnti della GUI in `config.yaml`, poi avvia la pipeline in una console separata.

La console della pipeline mostra il progresso e il percorso finale dell’output.


## Validazione prima dell’elaborazione

Prima di avviare una build o una query costosa, PHOTO-CAT valida la struttura della configurazione e i tipi delle principali impostazioni. I raggi di ricerca e il campo visivo devono essere positivi, le dimensioni di chunk e buffer devono essere interi positivi e le impostazioni booleane devono essere true o false.

I percorsi dei file e le intestazioni CSV vengono poi controllati dalla fase build o query interessata, così il messaggio di errore può identificare l’input coinvolto.

## Override CLI

Ogni valore in `config.yaml` può anche essere sovrascritto da riga di comando per una singola esecuzione.

Esempio:

```bash
photo-cat run --config config.yaml --field-of-view-arcsec 60 --delta-mag 4
```

Il file YAML non viene modificato permanentemente. Gli override CLI vengono derivati per un solo comando, mentre la configurazione originale caricata rimane invariata. L'interpretazione e la validazione della configurazione non creano cartelle di output; le risorse runtime di build e query vengono create solo dopo una validazione riuscita. Per tutti i flag di override disponibili e gli esempi, vedi [Uso da riga di comando](Command-line_IT.md).
