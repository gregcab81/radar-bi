# Note di progetto - Radar BI

## Scopo
Sito statico che raccoglie annunci di lavoro Business Intelligence in grandi aziende,
leggendo i feed pubblici dei siti carriera (Workday, Greenhouse, Lever, Ashby).
Lo script `build_site.py` genera `docs/index.html`, pubblicato con GitHub Pages.

## Stato attuale
- `build_site.py` usa solo la libreria standard di Python.
- Feed attivi (token valorizzato) per 13 aziende: LEGO, Mondelez, Mars (Workday);
  AbbVie, Kiabi, Accor (SmartRecruiters); Scalapay, Deliveroo (Greenhouse);
  Satispay, Qonto, Docebo, Serenis (Ashby); Alpinestars (Lever).
  Tutte con `remote_required=False`, perché il campo località non dice quasi mai "remote".
- Campari e Carlsberg (SuccessFactors, `ats: successfactors`, token = host del sito carriere): `fetch_successfactors`
  legge `/sitemap.xml` (tutti gli annunci), apre solo le pagine il cui titolo nell'indirizzo passa il filtro BI e ne
  estrae titolo, sede (`itemprop=streetAddress`, es. "Sesto San Giovanni, Milan, IT, 20099"), data e testo.
  Il feed RSS (`/services/rss/job/?keywords=`) esiste ma restituisce al massimo 20 annunci e ignora la paginazione,
  quindi non si usa. Massimo 80 pagine aperte per run (`max_pages` in `COMPANIES` per cambiarlo: Nestlé 150, perché la
  sitemap ha ~2000 annunci). Se i candidati superano il tetto, il report ha un `avvisi` con il numero.
- Nestlé (`jobdetails.nestle.com`), Barilla (`jobs.barillagroup.com`, ~55 annunci) e Peroni
  (`careersasahiinternational.jobs.hr.cloud.sap`, sitemap di tutto il gruppo Asahi International: si tiene tutto il gruppo e il
  filtro Europa fa il resto; `url_contains` in `COMPANIES` limita a un sottosito se serve) usano lo stesso collegamento. La sede si legge da
  `itemprop=streetAddress`, altrimenti `addressLocality`+`addressCountry`, altrimenti `jobGeoLocation`. Nel log `[sf]` si vedono
  i prefissi della sitemap e `[sf-loc]` segnala le pagine senza sede, per diagnosi.
- Il codice paese a due lettere nella sede si riconosce con la lista ISO completa: un paese extra-Europa (es. PY, PA) viene escluso.
- Heineken (confermato nel run del 9/12: 158 annunci, 1 BI) (`ats: listing`, `careers.theheinekencompany.com`): l'elenco HTML `/job-listing?page=0%2C0%2CN` (pager Drupal a tre posizioni; `?page=N` darebbe sempre la prima pagina; 10 per pagina, tetto 200 pagine, `avvisi` se
  raggiunto) dà indirizzi `/job/<marchio>/<paese>/<titolo>`; il paese si ricava dall'indirizzo, si aprono solo gli annunci con titolo BI e il testo
  si prende dalla pagina a partire da `<h1>` (data non disponibile). La ricerca del sito è Solr in JavaScript e il sito SuccessFactors classico
  è solo JavaScript: nessuno dei due è usato.
- `EXCLUDE_RE` esclude anche `internship`, `stagiaire`, `praktikum`.
- Le altre aziende hanno token `None`: restano solo come link di ricerca carriere.
- Le richieste HTTP ritentano su 429 e 503 fino a 5 tentativi, con backoff
  (10s, 20s, 40s, 80s) o `Retry-After` se più lungo. Tra le pagine Workday c'è una pausa di 1,5s.
  Le aziende Workday (LEGO, Mars, Mondelez) si scaricano una alla volta, non in parallelo.
  Le richieste Workday usano uno User-Agent da browser (`BROWSER_UA`): con `bi-job-board/1.0` LEGO e Mars davano 429
  già alla prima richiesta (run 48338798813). Esito del cambio: vedi sotto "Cosa non è verificato".
  LEGO e Mars fanno solo 2 ricerche (`queries`: business intelligence, power bi) invece di 4: restano fuori i titoli
  trovati solo da "analytics" e "insights". Mondelez ne fa 4.
  Motivo: i run del 4 dicembre davano `HTTP Error 429` su LEGO e Mars, con 0 annunci grezzi.
  Con 4 tentativi (5s–20s) il 429 non si risolveva: il run 47387237963 lo confermava.
- Filtri sugli annunci: titolo BI (vedi `TITLE_RE`), esclusi consulenza/stage/**junior** (`EXCLUDE_RE`)
  e tenuti solo annunci con almeno una sede in Italia/Europa (`EUROPE`) o con paese non riconosciuto.
  Il paese viene dalla località di ogni annuncio, non dal paese scritto in `COMPANIES`; per
  SmartRecruiters si legge anche il codice finale (", US", ", GB"→UK). Il report ha `fuori_europa` per azienda.
- Sul sito ogni annuncio è una riga sola: logo azienda (favicon dal campo `domain` di `COMPANIES`, via Google),
  titolo con bandiera del paese (flagcdn.com), azienda, località (con più sedi: "N sedi", clic per l'elenco),
  data, e pill: livello (Head/Director/Lead/Manager/Senior, dal titolo), modalità di lavoro, RAL.
- RAL: estratta dal testo (`extract_ral`), sempre in migliaia (`€40–50k`, `$122–168k`). Accetta come separatore delle
  migliaia punto, virgola, apostrofo (`40'000`, anche `’`) e spazio. Spesso vuota, soprattutto in Italia.
  Colore dal valore centrale, senza convertire la valuta: verde > 75, rosso < 60, giallo in mezzo
  (`RAL_GREEN_K`, `RAL_RED_K`).
- Modalità di lavoro (Remoto / Ibrido / In sede), in ordine di priorità: campo dell'ATS (Lever e Ashby
  `workplaceType`, SmartRecruiters `location.hybrid/remote`, Workday `remoteType` del dettaglio) >
  località "remote" > testo dell'annuncio. Dal testo si leggono anche i giorni da remoto ("2 days remote",
  "2 giorni da remoto"); se c'è solo "3 giorni in ufficio" i giorni da remoto sono 5 meno quelli, e la pill
  mostra `~`. Il report ha `modalita_lavoro`, `modalita_fonte` (ATS / località / testo) e `ibridi_con_giorni`.
- `docs/pbi_cache.json` salva per annuncio `{"v": 3, pbi, ral, mode, days, derived, src}`; le voci di
  versione diversa vengono ricalcolate.
- `.github/workflows/jobs.yml` esegue lo script ogni giorno alle 06:00 UTC
  e committa `docs/` se cambia qualcosa.

## Tracciamento aziende
- `AZIENDE.md` elenca le aziende dell'Excel di lavoro con stato FUNZIONA / PRONTO / DA VERIFICARE / NON GESTITO / SENZA INDIRIZZO.
  Va aggiornato a ogni verifica o run. Gli indirizzi di esempio si conservano senza parametri di tracciamento.

## Verifica dei siti carriere (SuccessFactors e simili)
- `probe_careers.py` + workflow manuale `probe-career-sites` (solo lettura, non committa nulla): per Campari,
  Heineken, Carlsberg, Nestlé, Barilla, Peroni riconosce l'ATS, cerca sitemap e annunci e controlla se le pagine
  hanno i dati strutturati JobPosting (JSON-LD). L'esito si legge nel log del job. Gli indirizzi iniziali sono
  tentativi: se non raggiungibili si passano con l'input `extra_urls` (`Nome=URL;Altro=URL`).
- Esito della verifica (run 48343167134 e successivi): Campari e Carlsberg sono SuccessFactors con sitemap completa (93 e 105
  annunci); Heineken ha un sito diverso (`/job-listing`, `/search-result`, nessuna sitemap di annunci); Nestlé e Barilla
  davano 403 sugli indirizzi provati dai server GitHub; Peroni non ha un indirizzo noto.

## Cosa non è verificato
- Le chiamate reali ai feed non sono testate dall'ambiente di lavoro: il retry è stato
  verificato solo con risposte finte (mock di `urlopen`).
- Il filtro remote è disattivato per tutte le aziende attive (`remote_required=False`).
- Logo e bandiere dipendono da servizi esterni (Google favicons, flagcdn): non verificati da qui.
- RAL e giorni da remoto sono estratti con espressioni regolari, provate solo con testi finti.
- I nomi dei campi di modalità di lavoro degli ATS (soprattutto Workday `remoteType` e Ashby `workplaceType`) non sono verificati: si vede da `modalita_fonte` nel report.

- Se LEGO e Mars danno ancora 429 con lo User-Agent da browser, il blocco è sull'IP dei server GitHub.

## Prossimi passi
- Aggiungere altre aziende, verificando prima il sito carriere (ATS e token reali).
- Valutare un filtro remote più preciso.

- Attivate in prova (da confermare dal run): Kimberly-Clark, Haleon, Yoox Net-a-Porter, Leonardo, Thales, Prysmian (Workday, 4 ricerche, una azienda alla volta) e Bosch (SmartRecruiters `BoschGroup`).
- Interfaccia: al posto della stella, una piccola icona Power BI (SVG inline, costante JS `PBI`, classe `.pbi`) nelle card, nell'intestazione e nel filtro "Solo Power BI".
- Pausa tra i dettagli Workday: `fetch_text` li legge uno alla volta con `WORKDAY_DETAIL_PAUSE` (1,2 s) per ridurre i 429 sul dettaglio.
- Modalita' prova: se nella radice esiste `PROVA.txt` (un nome azienda per riga, `#` = commento), un run manuale scarica solo quelle
  aziende e le altre riusano i dati dell'ultimo `docs/index.html` (nel report: `riusato: true` e un `avvisi`). Il run pianificato
  delle 06:00 UTC e `--completo` la ignorano (run completo). Nomi sconosciuti o sito precedente illeggibile -> run completo con avviso.
  Per tornare al normale basta cancellare `PROVA.txt`. Il flag `isNew` e i conteggi `modalita_fonte` delle aziende riusate non si ricalcolano.
- SuccessFactors classico (`ats: sfxml`): feed XML `https://<host>/career?company=<codice>&career_ns=job_listing_summary&resultType=XML` con tutti gli annunci e il testo (token = host, `sf_company` = codice). Letto con regex (il feed puo' avere caratteri non validi), limite 8 MB; sede = filtro Country, nessuna data. Attivi: Pirelli, Beiersdorf, Prada (con Versace), Coty, Dolce & Gabbana, OTB, Valentino, BMW, Intercos, Tod's, Volvo Car. Feed vuoto: Reckitt, Alstom, ATM.
- SmartRecruiters: la RAL si legge anche dal campo `compensation` del dettaglio (cache v4 per questi annunci).
- Workday: per gli annunci senza paese nella sede si legge il paese dal dettaglio (cache `geo:<url>`); se il dettaglio da' 429 l'annuncio resta senza paese e viene tenuto (limite noto).
- Il report ha `scartati` (titoli scartati per le aziende con 0 annunci).
- Velocita': dettagli Workday con un solo nuovo tentativo (10 s) e stop dopo 3 429 di fila sullo stesso sito (`WORKDAY_MAX_FAILS`; i saltati non vanno in cache e si riprendono al run dopo); le aziende Workday girano in parallelo alle altre (restano una alla volta tra loro). Prima ogni 429 sul dettaglio costava ~150 s di attese.
- Filtro paese Workday: dalla prima risposta si leggono i filtri (`locationCountry`, anche annidato in `locationMainGroup`) e si chiede al sito solo i paesi europei o non riconosciuti (`workday_europe_ids`); gli annunci cosi' ottenuti hanno `geo_eu` e non servono dettagli per il paese. I siti senza quel filtro (es. Mars) usano ancora il paese del dettaglio.
- Workday: `total` arriva solo nella prima pagina (prima la paginazione si fermava a 40 risultati per ricerca: corretto), tetto `WORKDAY_MAX_OFFSET` = 100 per ricerca; 4 siti in parallelo, un dettaglio alla volta per sito.
- Secondo elenco Excel (10/12): 40 aziende attive (23 Workday, 3 SmartRecruiters, 14 SuccessFactors XML). Prossimo collegamento candidato: Oracle Recruiting Cloud (8 aziende), poi Eightfold/Phenom.
- Oracle Recruiting Cloud (`ats: oracle`): GET `https://<host>/hcmRestApi/resources/latest/recruitingCEJobRequisitions?...finder=findReqs%3BsiteNumber=<sito>,limit=25,offset=N,keyword="..."`; `;` va scritto `%3B` (la sonda usa `;` come separatore). Dettaglio: `recruitingCEJobRequisitionDetails` (testo nei campi `*Str`). A2A risponde 403 (WAF) da GitHub; Eni ha un certificato non valido.
- Eightfold (`ats: eightfold`, `ef_domain`): `/api/pcsx/search?domain=..&query=..&start=N` (10 per pagina), dettaglio `/api/pcsx/position_details`; l'API vecchia `/api/apply/v2/jobs` da' 403. Sedi con codice ISO (se piu' sedi si sceglie quella europea). Microsoft puo' dare 429.
- Phenom (`ats: phenom`, `refnum`): POST `https://<host>/widgets` con `ddoKey=refineSearch`; testo letto dalla pagina `/<ph_path>/job/<jobSeqNo>`.
- `docs/` filtra gia' per paese via la sede; i titoli con "Consultant" (es. Dell: grado, non consulenza) sono esclusi dal filtro consulenza.
- Amazon (`ats: amazon`): `amazon.jobs/en/search.json` con filtro paesi europei (`AMAZON_EUROPE`, codici ISO3), testo gia' nella risposta. Zalando (`ats: sitemap_jobs`): sitemap con `/en/jobs/<id>-<titolo>`, si aprono solo i titoli BI; l'API `/api/jobs` risponde 500. ABB e' Phenom (refNum `ABB1GLOBAL`), Legrand e' Oracle (`CX_1001`). Ferrero: 403 da GitHub.

## Interfaccia (colonne e filtri)
- Colonne fisse (griglia CSS): logo, azienda, annuncio, bandiere, icona Power BI, sede, data, livello, RAL, modalità. Ogni pill ha la sua colonna.
- Filtri a tendina personalizzati (Paese con bandiera, Azienda, Livello, Modalità, RAL) con conteggi e "azzera filtri"; più ricerca testuale e "Solo Power BI".
- RAL in valuta estera convertita in EUR con il cambio BCE del giorno (mensili x12); cache dettagli v4/v5.
- Connettore sitemap_jobs (JSON-LD): Unilever, Sanofi, Baxter, Abbott dànno risultati; Leroy Merlin, Lactalis, Zegna, Mediaset restano a 0 grezzi (da indagare).

## Avature e Workday multi-sito
- `ats: "avature"` (Siemens, Coca-Cola HBC): pagina `SearchJobs/<parola>` con elenco server-side; paginazione `folderOffset` (Siemens, 6 per pagina) o `jobOffset` (CCHBC, `jobRecordsPerPage=50`); link `JobDetail` o `ProjectDetail`. Il dettaglio si apre solo per i titoli BI.
- Workday con `sites: [...]`: un sito per paese (Becton Dickinson, 17 siti, i 404 sono saltati); l'avviso del run riporta gli annunci per sito.
- Probe: `rawfind:URL|PAROLA` mostra l'HTML grezzo attorno a una parola.

## Candidature e nascosti (lato browser)
- Stato in `localStorage` (`radarbi_state`), chiave = azienda|primo URL dell'annuncio. Per ogni annuncio: nascosto, stato (Candidatura inviata, Colloquio HR, Colloquio tecnico, Offerta, Rifiutato, Ritirato), storico con date modificabili, note.
- Filtro "Stato": con candidatura, per stato, nascosti (di default i nascosti non si vedono).
- Gli annunci seguiti che spariscono dal feed restano visibili (copia salvata, barrati).
- Esporta/Importa JSON. Sync opzionale: token GitHub classic con solo permesso `gist`, dati in un gist segreto "radar-bi tracking"; merge per timestamp. Il token resta nel browser.

## Altri connettori e dettagli recenti
- Teamtailor (`ats: "teamtailor"`): feed RSS `https://<host>/jobs.rss`. Workable (`ats: "workable"`): POST `apply.workable.com/api/v3/accounts/<token>/jobs`, dettaglio via API v2. Taleo (`ats: "taleo"`): REST `searchjobs`, ancora HTTP 400 (easyJet, Qatar Airways): serve la richiesta reale copiata dal browser (headers e body).
- sfxml: la sede si legge dai campi `mfieldN`/`filterN` ("Country / Location", "Job Location(s)-City/Country") e da `<Location>`; `sf_limit` alzato per feed grandi (Adidas).
- `COUNTRY_HINTS` include ~30 paesi extra-europei (HK, TW, IN, SA, QA, IL...) per escludere gli annunci fuori Europa.
- RAL: `_NUM`/`_amount` accettano decimali ("31.053,60 - 46.580,40 €"); il RAL e' nella cache dettagli, quindi ogni modifica a `extract_ral` richiede di alzare `ver` in `check()` (ora 5, SmartRecruiters 6).
- Grafica: tema scuro denso; Sync/Esporta/Importa sono icone con tooltip (`data-tip`); l'intestazione e' sticky dentro `.scroll`; la riga con candidatura ha pannello compatto (chip per passaggio, accento verde).

## Connettori aggiunti il 10-11/12 (dettagli tecnici)
- `careerpuck` (`api.careerpuck.com/v1/public/job-boards/<token>`), `recruitee` (`https://<host>/api/offers/`), `adp` (`adp_cid`, `adp_ccid`), `jibe` (`/api/jobs?keywords=&limit=100&page=`), `aemcf` (AEM `cfsearch`, `cf_path`), `kundenheimat` (`kh_api`: `<api>/job-search`, Fresenius).
- `cornerstone` (`<host>/ux/ats/careersite/<cs_site>/home?c=<corp>`): la pagina pubblica contiene un token anonimo e l'indirizzo cloud; si chiama `rec-job-search/external/jobs` (25 per pagina, fino a 120 pagine). `cs_site` va preso dall'indirizzo reale (MSC = 4).
- `joinus` (join-us.it / HCMS): POST su `jus_api` con `x-api-key` (`jus_key`, la chiave pubblica che usa il sito); annuncio = `https://<host>/advert/<Id>`; campi `Titolo`, `Sedi` (lista), `Descrizione`, `Data`, `ModalitaLavoro`.
- `sitemap_jobs`: opzione `index_html` (pagine elenco da cui prendere i link) e modalita' senza `title` nel `job_re` (si aprono le pagine e si filtra sul titolo).
- `no_geo_filter: True` salta il filtro Europa (Qatar Airways, Etihad). `infer_country` deduce il paese da titolo/testo quando la sede e' vuota (cache `geo2:`).
- TLS: i server con catena incompleta (join-us.it) si aprono con `tlsfix.py`: l'intermedio si scarica dall'indirizzo AIA del certificato e si aggiunge solo per quella richiesta; la verifica non e' mai disattivata.
- Cache `docs/pbi_cache.json`: ogni modifica a `extract_ral` o all'estrazione del testo richiede un aumento di `ver` in `check()`. Se la lettura del dettaglio fallisce (429, troncamento) si tiene il vecchio dato; i testi vuoti di `sitemap_jobs` non si salvano.
- Phenom: la descrizione si legge dai campi JSON della pagina (`description`...), perche' `strip_html` scarta i blocchi `<script>`.
- RAL: oltre agli intervalli, si legge un importo unico dopo parole come salary/compensation/retribuzione/RAL (valuta obbligatoria, anche "euro", CA$/US$, "68.6K").
- Regola: non si usano cookie di sessione/anti-bot (es. `cf_clearance`) ne' intestazioni da browser per superare blocchi 403/405.

## Stato al 15/12 pomeriggio (per riprendere in una nuova sessione)

**Protocollo (invariato):** modifico `build_site.py`, push su main, lancio `build-bi-jobs` (`jobs.yml`) SOLO se nessun run e' in corso (`gh run list --workflow=jobs.yml -L1 --json status` deve dire `completed`: un push durante un run fa fallire il commit del bot), poi `git pull`, leggo `docs/ultimo_run.json` e riporto esito, totali, Power BI, grezzi/dopo-filtro per azienda ed errori feed. Test: `python -m py_compile build_site.py` e lo script di prova con dati finti (deve stampare "TUTTO OK"; poi `git checkout docs/jobs_text.json`, il test lo sovrascrive). Non modificare il workflow senza chiedere. Non toccare `docs/` a mano.

**Sicurezza:** niente aggiramento di blocchi anti-bot (403/405) senza conferma esplicita. Mai usare cookie di sessione/anti-bot incollati dall'utente (cf_clearance, __cf_bm, SID/SAPISID di Google...): dire all'utente di ritenerli compromessi e di rimandare le curl senza `-b`. Mai disattivare la verifica TLS (`tlsfix.py` aggiunge solo l'intermedio mancante). Le scritture su gist non passano dal proxy dell'ambiente.

**Nuovi connettori (15/12), tutti in `fetch_company`:**
- `safilo` (`/api/job-offers`), `lumesse` (Bulgari, Coesia: REST `/fo/rest/jobs` con utente ospite pubblico `lm_user`, `lm_api`, opz. `lm_origin`), `talentadore` (Amer Sports, `ta_id`), `pinpoint` (DAZN `/postings.json`), `bendingspoons` (`__NEXT_DATA__` della home), `gh_careers` (Vinted: buildId dalla pagina `/jobs`, limite 8 MB, poi `/_next/data/<id>/en/jobs.json`, `jobs.dataMap`), `lufthansa` (`api-apply.lufthansagroup.careers/search/`, pagine da 100), `strapi_basic` (BasicNet), `siad` (Liferay, `macroAreaId=-1`), `cardlist` (Dainese: blocchi `job-single-position-container`), `gbfoods` (schede `career-card-style`), `ferrero` (Drupal `/it/it/jobs?page=N`, righe `views-row`).
- Aziende riconfigurate con connettori esistenti: Lilly (phenom, `careers.lilly.com`, refnum `LILLUS`, `ph_path us/en`), Oracle Italia (oracle `eeho.fa.us2.oraclecloud.com` `CX_45001`), Golden Goose (oracle `iaagmj.fa.ocs.oraclecloud.com` `CX_1`), Eni (oracle `fa-evkm-saasfaprod1.fa.ocs.oraclecloud.com` `CX_1004`), Neos (sitemap_jobs Intervieweb `neosair.intervieweb.it/neosair/it/career`, job_re con `/(?:it|en)/`).
- `career_search_links()` non elenca piu' le aziende che hanno gia' una riga con token.
- Siemens: `strip_html` toglie le immagini `data:...;base64`; chiave cache `geo3:` (rifa' la ricerca del paese per gli annunci senza sede). Ancora aperto: "Product Owner Data Factory Analytics" (Siemens) con sede "Multiple Locations".
- Protezione errori: se il feed di un'azienda va in errore, si tengono gli annunci del run precedente (`kept_on_error`).

**Problema aperto principale:** dal run delle ~10:47 UTC del 15/12 circa 30 aziende Workday (Pfizer, Novartis, Bayer, Philips, Sandoz, Mars, LEGO, J&J, Fastweb/Vodafone, Iliad, Sky, HP, Medtronic, MSD, Richemont, Thales, Prysmian, Leonardo, Nike, Gilead, Biogen, Viatris, Davines, Swarovski, Candy Hoover, Bracco, Microsoft...) rispondono 429: probabilmente limite per IP dopo troppi run ravvicinati. Run delle 01:23 aveva 343 annunci e 3 errori; 10:47: 299 e 29 errori; 13:45: 308 e 32. NON rilanciare di continuo: lasciare riposare qualche ora o aspettare il run delle 06:00 UTC e controllare se rientra. Altri errori: A2A (403), EssilorLuxottica (timeout), Moncler/Swissport (404 transitorio, Swissport poi ok), Vinted (corretto, da verificare).

**Verdetti di idoneita':** `docs/verdetti.json` (solo etichetta C/R/S + categoria) letto da `build_site.py`; chip colorato e filtro "Idoneita'" sul sito. Compilato dall'attivita' pianificata "Radar BI: giudizio idoneita' annunci" (trigger `trig_01B1RMCEYfTEoidKf8AziUdf`, ogni giorno 08:18 ora italiana, prompt con il profilo dell'utente, mai nel repo). L'utente ha chiesto di sospendere per ora la discussione sui verdetti; l'attivita' pero' e' ancora attiva (da mettere in pausa se richiesto). Profilo, criteri e calibrazioni sono nel prompt dell'attivita'. Prossimi passi concordati: correzioni dell'utente, poi meccanismo che nasconde gli scarti, poi CV e lettera su richiesta.

**Dashboard candidature:** riga sopra la tabella con conteggi per stato (cliccabili); ordine tabella: prima Power BI, poi per data di aggiornamento decrescente.

**Ancora da provare nel prossimo run:** Eni, Siad, Neos, Vinted, GBfoods (Star), Ferrero, piu' Lilly/Safilo/Bulgari/Amer Sports/Golden Goose/Dainese/Bending Spoons/DAZN/BasicNet/Coesia (gia' letti ma con 0-7 annunci tenuti; i link a Bulgari/BasicNet/Coesia/Lufthansa da verificare).

## Aggiornamento 15/12 (tardo pomeriggio)
- Ultimo run (13:45 UTC): Workday ancora in 429 (30 aziende), 308 annunci, 32 errori feed. Nessun nuovo run lanciato: si attende il run delle 06:00 UTC del 16/12.
- Siemens "Product Owner Data Factory Analytics": non era un problema di filtro. Le sedi reali sono Amadora e Porto (Portogallo, quindi Europa: giusto tenerlo). L'elenco dava "Multiple Locations" e il dettaglio (pagina > 1 MB) era troncato a 600 kB. `fetch_avature` ora legge fino a 2,5 MB e, con sede "Multiple/Various" o vuota, prende le sedi da `<ul class="list--locations">` del dettaglio. Da verificare nel prossimo run.
- Filtro "Solo nuovi" (casella `#nw`, accanto a "Solo Power BI"): mostra gli annunci con `isNew`, cioè comparsi negli ultimi 3 giorni (`NEW_DAYS`). `docs/seen.json` ora è `{indirizzo: data di prima comparsa}`; il vecchio formato (lista) vale 'già visto'. Al primo run dopo il cambio nessun annuncio risulta nuovo.

## Run di prova 15/12 14:53 UTC (PROVA.txt, ora rimosso)
- Nuovi connettori: Ferrero 398 grezzi/5 dopo filtro; Vinted 104/5 (corretto); Eni 25/0 (unico BI: "Reporting Analyst (UAE nationals only)", Abu Dhabi); Siad 42/0; Star 47/0 (scartato "Junior Data Engineer"); Neos 0/0 (sitemap 65 indirizzi, 15 annunci, nessun titolo BI). Nessun errore feed.
- Link: Lufthansa 200, Ferrero 200, Bulgari 200 (pagina JS, titolo "Bulgari"); **Coesia 404** (`emea3.recruitmentplatform.com/FO/<lm_user>/details.html?jobId=N`: il segmento FO di Coesia non e' quello giusto, serve un link reale dal sito coesia.com); BasicNet: 44 grezzi, 0 dopo filtro, nessun link da verificare.

- Regola: AZIENDE.md, sezione "SITUAZIONE AGGIORNATA", va riscritta a ogni verifica o run (e' la fonte per capire cosa configurare). `get_text` e `open_with_retry` accettano `timeout`; per i feed sfxml enormi si usano `sf_limit` e `sf_timeout` (EssilorLuxottica: 40 MB, 120 s).
- Diagnosi 15/12: i feed XML SuccessFactors vuoti sono 69 byte (`<Job-Listing></Job-Listing>`), non un errore di rete; avature con `SearchJobs` che rimanda a `/Profile` = login richiesto.
- 16/12: `sf_rss` (Alstom: `sitemap.xml` e' un feed RSS Google Jobs, 25 MB); Italgas/Humanitas/Esselunga/Reckitt/ATM/Wizz Air passati da `sfxml` a `successfactors` (sitemap); Club Med = `sitemap_jobs` con `index_html` sulle ricerche Radancy (`job_re` con `/2748/<id>`); Bauli = `index_html` sul sito `bauligroup.com`. `TITLE_RE`: `\bBI\b(?!-)` per evitare "BI-LINGUAL". Hilti: 403 Cloudflare, non aggirato.
- 16/12 RAL: `extract_ral` riconosce `zł`/`zl` (= PLN), un intervallo con la k solo sul secondo numero ("9–22k", "€40–50k": prima non veniva letto) e tratta come mensili gli importi PLN con massimo <= 60000 ("9–22k zł gross" Lufthansa = PLN9–22k/m = circa €25–62k annui). Cache dettagli alzata a v14 (SmartRecruiters v15): al prossimo run le RAL si rileggono.
- 16/12: Mercedes-Benz Taleo: aggiunto `portal` 101430233 (senza, la ricerca restituiva 0). Righe Taleo con 2 colonne (titolo, vuota): sede non disponibile in lista.
- 16/12: connettore `arca24` (Amadori, Sapio; Ferrarelle probabilmente uguale): elenco `/jobs.php?page=N`, blocchi `singleResult`, dettaglio `job/view-job.php`. Il sito risponde con una pagina quasi vuota agli User-Agent sconosciuti (`bi-job-board/1.0`), non a quello standard di urllib: si usa `Python-urllib/3.12` (non e' un User-Agent da browser). Caffeina e Jet HR: `sitemap_jobs` con `index_html` (link `/jobs/<slug>`, `/join/<slug>`).
- 16/12: ogni riga di `COMPANIES` con token deve avere `"remote_required": False`: senza, `is_bi` scarta gli annunci non remoti (successo a Jet HR: 1 grezzo e 0 dopo il filtro). Controllo: nessuna riga con token ne e' priva. Prova del 16/12 (PROVA.txt rimosso): Amadori, Sapio, Caffeina, Jet HR ok.
- 16/12: connettore `clinch` (Mandarin Oriental): GET `/jobs/search?<ts_params>&page=N&query=...` con `Accept: text/vnd.turbo-stream.html`, link `/jobs/<titolo>-<sede>`, dettaglio JSON-LD. Funziona senza cookie ne' User-Agent da browser. Belmond ha forse la stessa piattaforma (servirebbe la sua chiamata).
- 16/12: connettore `bcdirect` (Accuracy): GET `https://<bc_api>/api/jobOffers/public/paginated/<bc_firm>?page=N&limit=50`, sede da `offices[].display/countryId`; link annuncio non verificato.
- 16/12: connettore `zoho` (Bluserena: JSON `Posting_Title`... in un campo nascosto della pagina `/jobs/Careers`, link `/jobs/Careers/<id>`). Auxiell e Conad/Coop Lombardia eliminate da `COMPANIES` su richiesta esplicita dell'utente.
- 16/12: connettore `jobs_json` (Belmond: lista JSON pubblica con title/url/created_at/location, senza testo).
- 16/12: Aeroitalia eliminata da `COMPANIES` su richiesta esplicita dell'utente (blocco Cloudflare).
- 16/12: A2A passa da `oracle` (403) a `a2a_hr`: `https://www.gruppoa2a.it/api/hr-list?bu=<id>` (JSON `finalResult`, senza testo). Business unit note: Ambiente 300000002559852, Mercato 300000002560084, Corporate 300000002559796 (l'id si legge da `field_business_unit` nella pagina `/it/carriere/opportunita-lavoro-nostre-career-areas/bu-<nome>`). Senza `bu` l'API risponde vuoto.
- 16/12: connettore `lvmh` (POST `/api/search`, Algolia multi-query, `filters: category:job`, `query`, pagine da 100, link verso gli ATS delle maison). Funziona senza cookie ne' User-Agent da browser.
- 16/12 UI: colori per stato candidatura (`STC` in JS): Candidatura inviata blu, Colloquio HR viola, Colloquio tecnico ciano, Offerta verde, Rifiutato rosso, Ritirato grigio; applicati al menu a tendina nella scheda e ai contatori della dashboard. Immobiliare.it: 403 con verifica JS, non aggirata.

- 16/12: candidature su una sola riga: tolto il campo Note e la seconda riga; nuova colonna "Candidatura" (data dell'ultimo stato, modificabile; storico nel tooltip). Per azzerare: Stato -> "Stato...". Visibile dopo il prossimo run.
- 16/12: scrollbar nascoste (orizzontale e verticale); si scorre con rotella/trackpad/touch.
- 16/12 sera: tolte 5 aziende ignorate; easyJet loc_col=2; link Accuracy /<id>; KLM bloccata (Akamai).
- 16/12 sera: tolte Iveco, RCS, Ferrarelle, Verallia, Italcementi/Heidelberg, Coesia su richiesta (Coesia era il connettore lumesse: recuperabile da git, commit 64da0e8). Prova easyJet+accuracy lanciata.
- 16/12: Coesia ripristinata. Problema era solo il LINK (usava emea3.recruitmentplatform.com/FO/..., 404): nuovo campo `lm_link` (template con {id} e {title}) -> www.coesia.com/modules/custom/coesia_talentlink/vendor/fo/details.html?jobId=<id>&jobTitle=<titolo>; ID confermato dall'esempio dell'utente (12805). Sede vuota nel feed. Da confermare in un run.
- 16/12: connettori altamira (Lactalis) e talentsoft_rss (Air France); rimossi duplicati placeholder Unilever/Lactalis. KLM ancora bloccata (Akamai).
- 16/12: Workday 429: WORKDAY_PARALLEL=2 e secondo passaggio (run_workday_all: WAIT 180s, GAP 20s, BUDGET 30min, MAX_BAD 4). Testato con funzioni finte (recupero, errore non-429 non ritentato, stop dopo 4 fallimenti); non testato su Workday reale.
- 16/12: colonne piu' strette (min-width 1330 invece di 1550): il tasto Nascondi finiva fuori schermo, irraggiungibile senza scrollbar.
- 16/12: LVMH: link di dettaglio https://www.lvmh.com/en/join-us/our-job-offers/<objectID> (la 'link' dell'API porta al modulo di candidatura). Verificato 200 con il titolo giusto; visibile dopo il prossimo run.
- 16/12: RAL francese ('salaire ... entre 48 000 € et 55 000 €': separatori et/à/und/bis/y, parole salaire/rémunération/Gehalt/Vergütung); Air France legge il testo dalla pagina di dettaglio (la Rémunération non e' nel feed RSS); ver cache 15 (SR 16). Mercedes: la sede non e' nel dettaglio server-side (campi vuoti, riempiti da JS): serve la chiamata di rete della pagina (senza cookie).
- 16/12: LVMH 'Chinese Mainland' non era riconosciuto come Cina (annuncio mostrato in Europa): aggiunto a CN; aggiunto anche Monaco (MC). Gli annunci gia' presenti spariranno al prossimo run.
- 16/12: Mercedes (Taleo): sede letta dal dettaglio (flag loc_from_detail): nei dati della pagina jobdetail.ftl i campi sono separati da '!|!' e la sede 'Paese-Regione-Citta' compare due volte di fila (almeno 2 trattini, per non confondere il nome societa'). Test: 9 annunci, 9 sedi; 7 fuori Europa -> verranno scartati al prossimo run. Nessun cookie usato (il JSESSIONID incollato dall'utente va considerato compromesso).
- 16/12: sedi Mercedes in formato 'Milton Keynes, Regno Unito' (taleo_loc_it, IT_COUNTRY). guess_country riconosce ora anche i nomi italiani dei paesi (altrimenti 'Cairo, Egitto' sarebbe rimasto senza paese e quindi tenuto).
- 16/12: colonna Stato 132 -> 156px (Candidatura inviata tagliato), recuperati 16px dall'annuncio e 8 dall'azienda; larghezza totale invariata.
- 17/12: doppioni 'annuncio non piu' online' (riga barrata) dopo il cambio link LVMH/Coesia: la chiave di una candidatura e' azienda|primo link, quindi cambiando il link la candidatura restava sul vecchio. Aggiunto campo job.alias (vecchio link) e migrazione nel JS (le candidature passano alla nuova chiave). Vale per LVMH e Coesia; per altri cambi di link futuri valorizzare job['alias']. Visibile dopo un run che rigenera LVMH e Coesia.
- 17/12: i due barrati dell'utente erano Abbott (Senior Data Analyst, Kilkenny, id 31162593: sparito dal feed) e Vinted (Manager of Data Science & Analytics, Vinted Pay: ripubblicato con nuovo id 5077780101 -> 5077786101). Aggiunta migrazione JS per titolo+azienda (annunci ripubblicati con nuovo id): la candidatura passa sul nuovo annuncio.
- 17/12: Abbott 'Senior Data Analyst' (31162593): resta nel sitemap ma la pagina non ha piu' il JSON-LD JobPosting (annuncio chiuso lato Phenom): il connettore lo scarta (titolo vuoto), quindi la riga barrata e' corretta. Vinted: ripubblicato con nuovo id, risolto dalla migrazione per titolo (pubblicata nel run light delle 08:45 UTC).
- 17/12: EXCLUDE_RE: 'Interns' (plurale) non veniva escluso (intern\b): ora interns?\b, stages?\b, stagist[ai]. Nel sito attuale era solo Salesforce 'Data Analyst Interns'.
- 17/12: paese: prefisso ISO3 ('COL - Cundinamarca - Bogota' MSD -> CO), Bogota -> CO; sf_rss e cornerstone in modalita' ISO e separatore ';' (Henkel/Alstom: Egitto, USA, Filippine, Turchia, Thailandia non riconosciuti e quindi tenuti); piu' sedi in una stringa: vale la sede europea se c'e'. Simulato sul sito attuale: spariscono 10 annunci non europei (9 Henkel/Alstom + MSD Colombia), nessuno europeo perso.
- 17/12: Workday annunci '3 Locations' (Pfizer, MSD): si leggono tutte le sedi dal dettaglio (jobPostingInfo.location + additionalLocations, cache geo4:); l'annuncio resta solo se almeno una sede e' in Europa, e la colonna Sede mostra l'elenco reale. Non testato su Workday reale (host non raggiungibile da qui).
- 17/12: Cornerstone (Henkel, MSC): detail_url = pagina requisition e fetch_text legge la descrizione dalle stringhe JSON della pagina (job-detail); ver cache 16 (SR 17). Annunci senza testo salvato dopo l'ultimo run: Fresenius 7/7 (kundenheimat senza testo), MSD 4/4, Coca-Cola HBC 1/2.
- 17/12: nuovo ordine elenco: 1) nuovi senza stato, 2) candidature in corso (Offerta > Colloquio tecnico > Colloquio HR > Candidatura inviata; a parita' data dello stato piu' vecchia prima), 3) tutti gli altri nell'ordine di prima, 4) in fondo Rifiutato e Ritirato. Logica provata con dati finti (node).
- 17/12: RAL mensili con un decimale ('€2.1–2.7k/m' -> €25-32k annui invece di €24-36k per l'arrotondamento prima del x12); ral_to_eur accetta decimali; ver cache 17 (SR 18). Run light 13:06 UTC su Henkel+MSC: Henkel 7 annunci tutti con Power BI; MSC 149 grezzi, 0 BI.
- 17/12: Workday senza paese e dettaglio non letto (429): paese dalla sede nell'indirizzo (/job/USA---New-Jersey---Rahway/): serve a scartare gli annunci non europei anche quando il dettaglio e' in 429. Run light 16:26 UTC (Salesforce, MSD, Pfizer, Alstom, Henkel, Lufthansa): ok; MSD 'Spclst, Data Architect - Clinical Data Mgmt' (3 sedi USA) rimasto per 429 sul dettaglio -> risolto da questa modifica al prossimo run.
- 17/12 17:01: run light su MSD NON verificato: MSD in 429 gia' sulla prima ricerca, anche dopo il secondo passaggio (2 serie di 4 tentativi, 10 minuti in tutto); annunci MSD del run precedente tenuti. Probabile causa: MSD scaricato 2 volte in 15 minuti (16:26 e 16:41): non rilanciare Workday a ridosso. Il paese dall'indirizzo si vedra' al prossimo run in cui MSD risponde.

- Favicon: PNG 64x64 (barre blu, generata con stdlib) incorporata come data-URI nel <head> del template in build_site.py (nessun file in docs/).
- 21/12: Kraft Heinz (Eightfold, sede vuota nel feed) -> `infer_country` riconosce gli USA da "401(k)" / "salary range: $NNN,NNN" (cache `geo5:`); RAL mensile singola ("Starting salary from: 3 800 EUR brutto / Month", Dell Slovacchia) -> "€3.8k/m" (ver 18/19).
- ATTENZIONE: non pushare su main mentre un run e' in corso: il passo finale `git push` del workflow viene rifiutato (fetch first) e tutti i dati del run vanno persi (successo il 21/12: run pianificato e run light falliti per questo motivo).
- 22/12: log con tempo trascorso `[t+MM:SS]` (stderr, flush) e `FASE ...`; `fetch_company` e' un wrapper che registra le aziende lente (>60s) o in errore; tetti: `RUN_DEADLINE_FETCH` 140 min (aziende non ancora scaricate saltate con errore "saltata: tempo massimo", restano i vecchi annunci) e `RUN_DEADLINE_DETAIL` 170 min (dettagli rimandati). `docs/ultimo_run.json` ha `durata_min` e `fasi_secondi`. Il workflow non ha `timeout-minutes` (da chiedere).
- I run pianificati GitHub partono con ore di ritardo (11:44-14:43 UTC invece delle 06:00). Un run Workday completo dura ~2h15 (94 min primo passaggio con i 429, 30 min secondo passaggio, ~11 min dettagli).
- Ordine front end (22/12): per le voci senza candidatura (nuovi e altri) si ordina prima per Power BI, poi per paese (Italia, poi alfabetico per nome italiano, senza paese in fondo); a parita' resta l'ordine originale.
- 23/12: dati separati dalla pagina. Ogni run scrive `docs/jobs.json` ({updated, jobs}); `python build_site.py --solo-pagina` rigenera `docs/index.html` da quel file senza rete (e riapplica `verdetti.json`). Prima volta, senza jobs.json, legge i dati dalla vecchia pagina. `previous_jobs()` (modalita' prova) preferisce jobs.json. Manca ancora un workflow che lanci `--solo-pagina` a ogni push (da concordare, vedi sotto).
- 23/12: nuovo workflow `.github/workflows/pagina.yml` (rigenera-pagina): a ogni push che tocca build_site.py (o a mano) esegue `--solo-pagina` e committa docs/ (salta se build-bi-jobs e' in corso: in quel caso la pagina nuova esce col run). `jobs.yml` ora fa `git pull --rebase` prima del `git push` (evita il push rifiutato se main si muove durante il run). Attenzione: un run gia' partito usa il codice del momento in cui e' partito.
- 23/12: Cloudflare = solo database D1 (nessun deploy del sito): lo scrive un workflow GitHub Actions via API REST con i secret `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_DATABASE_ID`. Il sito resta su GitHub Pages.
- 23/12: `cloudflare_sync.py` (stdlib) carica docs/jobs.json su D1 (tabelle annunci e candidature, upsert + rimozione dei non piu presenti). Passo finale di jobs.yml (continue-on-error) e workflow manuale sync-d1.yml.
- 23/12: **migrazione su Cloudflare (sito privato con password, come FOMS)**. Repo pubblico (Actions gratis e illimitate). `wrangler.toml` + `sito/worker.js` (pagine e API `/api/dati`, `/api/stato`), `sito/accesso.js` (password, sessioni 90 gg su D1), `database/schema.sql`, `.github/workflows/sito.yml` (secret: CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_DATABASE_ID, SITO_PASSWORD). Le pagine in `sito/pagine/` (index.html, stile.css, app.txt) si GENERANO con `python build_site.py --sito` dal template e vanno committate: rilanciare il comando dopo ogni modifica al template. Gli annunci arrivano da D1 (li scrive `cloudflare_sync.py` a fine run); le candidature stanno nella tabella `stato` (sostituiscono il gist). Il sito GitHub Pages resta acceso finche' il nuovo non e' provato.
