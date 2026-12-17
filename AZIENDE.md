# Aziende: cosa funziona e cosa no

File di tracciamento dell'elenco aziende (colonne `azienda`, `ats`, `url_annuncio_esempio` dell'Excel di lavoro).
L'ATS è dedotto dall'indirizzo di esempio, salvo dove è scritto "verificato"; nessun parametro di tracciamento dei link è conservato.

Stati: **FUNZIONA** = attivo nel sito; **PRONTO** = l'ATS ha già un collegamento, basta aggiungere i dati; **DA VERIFICARE** = ATS non determinato o sito da guardare;
**NON GESTITO** = ATS senza collegamento; **SENZA INDIRIZZO** = manca l'indirizzo di esempio.

Conteggio (primo elenco): FUNZIONA 26, DA VERIFICARE 20 circa, NON GESTITO 9, SENZA INDIRIZZO 3; secondo elenco (95 righe, 10/12): vedi la sezione dedicata. Classici con feed vuoto: Reckitt, Alstom, ATM Milano; EssilorLuxottica in timeout.

## SITUAZIONE AGGIORNATA (16/12, run delle 02:54 UTC) - da tenere aggiornata a ogni verifica o run

**Aggiornamento 16/12 (sera):**
- Tolte dall'elenco su richiesta: Eataly, Intersport, Herno, Hitachi Rail, Sol Group. Restano Iveco (solo LinkedIn, non leggibile da me), Casavo e Open Fiber (nessuna posizione aperta).
- easyJet (Taleo): la richiesta funziona senza cookie; sistemata la colonna sede (`loc_col: 2`). Da confermare nel prossimo run (nei test locali 1 BI: Lead Data Engineer).
- Accuracy: formato link confermato `/recruitment/career/<firm>/<id>` (aggiornato).
- KLM (careers.klm.com/api/v1/jobs): senza cookie la connessione viene chiusa/scade (protezione Akamai), non la aggiro. Air France-KLM resta senza feed.
- Heidelberg, Verallia, Ferrarelle, RCS, Coesia: indirizzi ricevuti ma l'ambiente non ha potuto abilitare i loro host (aggiunta rifiutata dal servizio); da riprovare.
- A2A: restano le 3 business unit note, va bene cosi'.
- Lactalis Italia (16/12): nuovo connettore `altamira` (elenco HTML a pagine `default-cards?...&PagerAnnunci=N`, schede `list_card`); test locale: 28 annunci, 0 BI. Il vecchio sitemap era fermo al 2023 (0 grezzi). Da confermare in un run.
- Air France-KLM Italia (16/12): nuovo connettore `talentsoft_rss` su `recrutement.airfrance.com/handlers/offerRss.ashx` (solo ultime ~20 offerte, limite del sito); test locale: 1 BI ("Data Analyst Commercial", Roissy). KLM (careers.klm.com) resta bloccata: l'API senza cookie viene chiusa dalla protezione anti-bot; i cookie incollati non li uso.
- Unilever: ha gia' un feed funzionante (sitemap, careers.unilever.com): 7 annunci BI nel mondo, tutti fuori Europa. Tolto il duplicato "altro" nella lista.
- Workday 429 (16/12): analisi del log del run delle 02:06: 30 aziende su ~41 saltate; i 429 sono sempre sulla ricerca iniziale, anche dopo 2-3 s dall'avvio (limite per IP del server). Gli annunci non spariscono (si tengono quelli del run precedente). Modifiche: siti Workday in parallelo 4 -> 2 e secondo passaggio a fine fase Workday (pausa 180 s, poi una azienda alla volta con 20 s di pausa, max 30 min, stop dopo 4 fallimenti di fila). Da verificare in un run completo.
- Mercedes-Benz Italia (16/12): sede ora letta dal dettaglio (loc_from_detail). Test locale: 9 annunci BI, 7 fuori Europa (Cina, Malesia, USA, Egitto, Australia) che verranno scartati; restano 2 nel Regno Unito. Da confermare in un run.
- Henkel/MSC (Cornerstone), 17/12: il connettore non leggeva la descrizione (nessun Power BI/RAL). Ora la legge dalla pagina `requisition/<id>` (descrizione nei dati iniziali, JSON con caratteri \\uXXXX): testato su Sr. BI Developer 91477 (PowerBI trovato, RAL mensile €2.100-2.730). Controllo: senza testo salvato risultano Fresenius Kabi (7/7), MSD (4/4, Workday 429) e Coca-Cola HBC (1/2): da verificare.
- Coesia (16/12, dopo): ripristinata; il feed lumesse funziona (108 annunci, 3 con titolo BI nel test locale), il problema era il link, ora nel formato del sito coesia.com. Sede assente nel feed. Da confermare in un run.
Legenda: l'elenco completo delle aziende e' `COMPANIES` in `build_site.py` (260). "0 BI" = il feed funziona ma nessun titolo passa il filtro (non e' un errore).
La tabella piu' sotto e' lo storico del 10/12: dove diverge da questa sezione, vale questa.

### A. Da configurare (nessun feed)
- **Aspettano dati dall'utente:** Heidelberg Materials (chiamata con la chiave Typesense di `api.my-job-shop.com`), Verallia (chiamata Aura), Ferrarelle (chiamata dell'elenco), LVMH, Google (curl da incognito), Autogrill/Avolta, Air France-KLM, Immobiliare.it (16/12: `www.immobiliare.it/info/lavora-con-noi/2422/` risponde 403 con una pagina "Please enable JS": verifica anti-bot, non aggirata), RCS, Fiamm, Gruppo CAP.
- **Bloccata dal sito (403), non aggirata:** Saint-Gobain.
- **Ignorate per ora:** Eataly (chiude la connessione), Intersport (reCAPTCHA), Herno, Iveco, Hitachi Rail, Casavo, Open Fiber, Sol.
- **Indirizzi ricevuti il 16/12:**
  - Funzionano, provati in un run il 16/12 (connettore nuovo `arca24` per Amadori e Sapio, `sitemap_jobs` per Caffeina e Jet HR): Amadori (33 annunci in elenco, 0 BI), Gruppo Sapio (12, 0 BI), Caffeina (11, 0 BI), Jet HR (1 BI tenuto: "Data Scientist - GTM Analytics", RAL €45–65k, sede non indicata).
  - Mandarin Oriental: connettore nuovo `clinch` (ricerca `/jobs/search?block_uid=...&query=...` con `Accept: text/vnd.turbo-stream.html`, senza cookie). Prova locale 16/12: 85 annunci visti con le parole BI/data/analytics/reporting, 0 con titolo BI. Da confermare in un run.
  - Belmond: connettore nuovo `jobs_json` (elenco pubblico `storage.googleapis.com/bapi-prd-careers-public/data/jobs.json`, 346 annunci, 0 con titolo BI nella prova locale; link ai posti su Workable). Da confermare in un run.
  - Starhotels: la chiamata dell'elenco non si trova; resta senza feed.
  - Accuracy: connettore nuovo `bcdirect` (API pubblica `api-accuracy.bc.direct`, 46 annunci, 0 con titolo BI: studio di consulenza, i titoli tipo Analyst/Associate non passano il filtro). Il link dell'annuncio (`...?jobOffer=<id>`) non e' verificato perche' il sito e' una app JavaScript. Da confermare in un run.
  - Bluserena: connettore nuovo `zoho` (la pagina `bluserena.zohorecruit.eu/jobs/Careers` ha l'elenco completo in JSON incorporato). Prova locale: 69 annunci, 0 con titolo BI. Da confermare in un run.
  - Aeroitalia: eliminata dalla lista su richiesta dell'utente (16/12): 403 con verifica Cloudflare, blocco anti-bot non aggirato.
  - Eliminate dalla lista su richiesta dell'utente (16/12): Auxiell, Conad/Coop Lombardia.

### B. Configurate ma da risolvere
Run del 16/12 02:54 UTC: 260 aziende, 226 con feed, 34 senza feed; 79 con annunci tenuti, 116 con feed ok ma 0 annunci BI, 31 in errore (30 Workday 429 + A2A 403).
| Azienda | Situazione | Cosa serve |
|---|---|---|
| Hilti | `careers.hilti.group` risponde 403 (verifica Cloudflare): blocco anti-bot | niente, non lo aggiro (serve un'API pubblica o un altro indirizzo) |
| Autostrade per l'Italia | sito SuccessFactors solo JavaScript, feed XML vuoto, nessuna sitemap | chiamata Fetch/XHR dell'elenco (o forse non ha annunci) |
| A2A | ora via API `www.gruppoa2a.it/api/hr-list?bu=<id>` (senza cookie, 403 solo sul sito Oracle): 3 business unit note (Ambiente 300000002559852, Mercato 300000002560084, Corporate 300000002559796), 7 annunci in tutto, 0 con titolo BI | gli id delle altre business unit (Reti, Generazione...) o l'elenco delle loro pagine |
| Mercedes-Benz Italia | Taleo: mancava il numero `portal` (101430233, preso dalla pagina): ora la ricerca risponde (195 annunci globali, diversi titoli BI). Limite: la sede non e' nei dati della lista, quindi gli annunci non hanno paese e passano il filtro Europa (i titoli in cinese sono scartati) | verificare nel prossimo run; sede dal dettaglio da implementare |
| easyJet | Taleo: HTTP 400 | richiesta reale copiata dal browser (header e body, senza cookie) |
| Coesia | link agli annunci 404 (segmento `FO/<codice>` sbagliato) | un annuncio reale da coesia.com |
| Bulgari | link 200 ma pagina JavaScript | solo un'occhiata a mano |
| SAME Deutz-Fahr | account Workable `sdfgroup` giusto; 1 annuncio letto, 0 BI | niente |
| Neos | sitemap letta, 0 titoli BI | niente |

**Verificate il 16/12, nessun problema (0 BI reale):** Mondadori (Oracle ok, solo 16 annunci in tutto), Qatar Airways (43 risultati, nessun titolo BI) e le sitemap di Leroy Merlin, Zegna, Mediaset, Lactalis, Decathlon, SEA, Saipem, San Donato, ENAV, Fileni, Zignago, Veronesi, SAVE, Mutti, Rana, Trenord, Cremonini, Bauli, Neos (annunci riconosciuti, nessun titolo BI). Enel: 130 annunci letti tutti.

**Risolte il 15-16/12 (confermate dal run del 16/12):** Italgas (27 letti), Humanitas (153 letti, 1 BI), Esselunga (46), Reckitt (469 letti, 1 dopo filtro), ATM (35), Wizz Air (60) ora via sitemap; Alstom con il nuovo `sf_rss` (12 grezzi, 6 dopo filtro); EssilorLuxottica (4021 letti, 5 dopo filtro: timeout risolto); Moncler (38) e Swissport (13) tornati ok; Club Med (letto, 0 BI); Bauli (letto, 0 BI); Siemens (5 dopo filtro); Eni, Siad, Star, Ferrero (5), Vinted (5) funzionano. RAL: corrette zł/PLN e intervalli "9–22k" (si vedono dal prossimo run).

**LVMH (16/12):** connettore nuovo `lvmh` (POST `www.lvmh.com/api/search`, stile Algolia, senza cookie): 4294 annunci nel catalogo mondiale, ricerca per parole BI: 1151 visti, 16 con titolo BI (es. Bulgari "HJ Planner & Business Intelligence Specialist" a Roma, Louis Vuitton "Client Insights Data Analyst" a Parigi, Rimowa, Givenchy, Dior). Il filtro Europa tiene solo quelli europei. Da confermare in un run.
**Saint-Gobain:** la curl ricevuta il 16/12 aveva cookie Cloudflare (`cf_clearance`, `__cf_bm`): non usati; la pagina e' protetta da Cloudflare, resta bloccata.

### C. Workday in 429 (limite per IP, run del 15/12)
LEGO, Mars, Microsoft, Philips, Candy Hoover, Pfizer, Novartis, Bayer, J&J, Fastweb+Vodafone, Bracco, Sandoz, Iliad, Sky, HP, Medtronic, MSD, Richemont, Swarovski, Thales, Prysmian, Gilead, Leonardo, Nike, Biogen, Viatris, Davines (+ Becton Dickinson in parte). Connettore ok: si ricontrolla col run delle 06:00 UTC del 16/12. Non lanciare run ravvicinati.

### D. Feed funzionanti ma con 0 BI al momento (non da fare nulla)
Enel (130 annunci), Leroy Merlin, Zegna, Lactalis, Mediaset, Decathlon, SEA, Saipem, Gruppo San Donato, ENAV, Fileni, Zignago Vetro, Gruppo Veronesi, Giovanni Rana, Mutti, Gruppo SAVE, Trenord, Cremonini/Inalca, Eni (solo "Reporting Analyst" negli Emirati), Siad, Star, BasicNet.

### E. Funzionano con annunci tenuti (ultimo run)
Ferrero 5, Vinted 5, Lufthansa 7, Coesia 2, Bulgari 1, Siemens 8, Lilly, Safilo, Amer Sports, Golden Goose, Dainese, Bending Spoons, DAZN, Oracle e le altre aziende dei connettori standard (vedi NOTES.md).

## Storico 10/12: da chiudere (superato dalla sezione sopra)
1. **Connettore ok, problema da risolvere:** Taleo easyJet e Qatar Airways (HTTP 400), Netflix (403), Intervieweb Bauli/Fileni/ENAV, Club Med (0 annunci), feed XML vuoti (Wizz Air, Autostrade, Italgas, Humanitas, Esselunga, Reckitt, Alstom, ATM), Hilti, Gruppo SAVE, Enel, L'Oréal.
2. **Bloccate da GitHub:** A2A, Ferrero, Eni, Teva, EssilorLuxottica.
3. **Senza connettore:** iCIMS (Danone, Moncler, Schneider), Cornerstone (Henkel, MSC), Workable (SAME), PCRecruiter (Armani), Taleo Mercedes, NCore (SEA, Saipem, San Donato), join-us.it (Edison, WindTre), Allibo (Sol), HumanValue (CAP), Altamira (Trenord, Cremonini), Oracle Italia.
4. **Sito proprio / da identificare:** Ferrarelle, Sapio, Amadori, Autogrill, Safilo, Stellantis, RCS, Carrefour, Decathlon, Fresenius, Lilly, Fiamm, LVMH, Bulgari, Google, Saint-Gobain, Eataly, Conad, Verallia, Neos, Inter, Starhotels, Emirates, Aeroitalia.
5. **Mancano dati:** STMicroelectronics, Micron, Herno, Iveco, Hitachi Rail, Casavo, Open Fiber.

## Elenco

| Azienda | ATS / sito | Stato | Note |
|---|---|---|---|
| Campari Group | SuccessFactors (sito `careers.camparigroup.com`) | FUNZIONA | Sitemap + pagine; 93 annunci, pochi BI. |
| Heineken Italia | Sito `careers.theheinekencompany.com` (Drupal, elenco `/job-listing?page=0%2C0%2CN`, indirizzi `/job/<marchio>/<paese>/<titolo>`) | FUNZIONA | 158 annunci letti, 1 BI (Polonia) nel run del 9/12. Il sito SuccessFactors classico (`career5.successfactors.eu/careers?company=C0000032666P`) è solo JavaScript e non si usa. Data dell'annuncio non disponibile. |
| Carlsberg Italia | SuccessFactors (sito `careers.carlsberg.com`) | FUNZIONA | Sitemap + pagine; 105 annunci, 0 BI nel run del 9/12. |
| Peroni (Asahi) | SuccessFactors (`careersasahiinternational.jobs.hr.cloud.sap`) | FUNZIONA | Tutto il gruppo Asahi International (152 annunci, 11 BI nel run del 9/12, quasi tutti in Repubblica Ceca). Alcune sedi hanno un codice paese sbagliato nella fonte (es. "Prague, GB"). |
| Nestlé Italiana | SuccessFactors (sito `jobdetails.nestle.com`) | FUNZIONA | Sitemap da ~2000 annunci; tetto 150 pagine per run. |
| Mondelez Italia | Workday (`wd3.myworkdaysite.com`, tenant `mdlz`) | FUNZIONA | 4 ricerche per run. |
| Mars Italia | Workday (`mars.wd3.myworkdayjobs.com`, sito `External`) | FUNZIONA | Funziona con User-Agent da browser; 2 ricerche per run. |
| Barilla | SuccessFactors (sito `jobs.barillagroup.com`) | FUNZIONA | Sitemap da ~55 annunci; 0 BI nel run del 9/12. |
| Kimberly-Clark Italia | Workday (`kimberlyclark.wd1.myworkdayjobs.com`, sito `GLOBAL`) | FUNZIONA | Il collegamento Workday esiste: basta aggiungere tenant e sito. |
| Haleon Italia | Workday (`gsknch.wd3.myworkdayjobs.com`, sito `GSKCareers`) | FUNZIONA | Come sopra. |
| Yoox Net-a-Porter | Workday (`luxexperience.wd103.myworkdayjobs.com`, sito `LuxExperience_Careers`) | FUNZIONA | Il collegamento Workday esiste. |
| Leonardo (Elicotteri) | Workday (`leonardocompany.wd3.myworkdayjobs.com`, sito `LeonardoCareerSite`) | FUNZIONA | Il collegamento Workday esiste. |
| Thales Alenia Space Italia | Workday (`thales.wd3.myworkdayjobs.com`, sito `Careers`) | FUNZIONA | È il sito del gruppo Thales, non solo Thales Alenia Space. |
| Prysmian Group | Workday (`prysmiangroup.wd3.myworkdayjobs.com`, sito `Careers`) | FUNZIONA | Il collegamento Workday esiste. |
| Bosch Italia | SmartRecruiters (`BoschGroup`) | FUNZIONA | Il collegamento SmartRecruiters esiste: basta il token. |
| Coca-Cola HBC | Avature (`cchbc.avature.net`) | FUNZIONA | 4 annunci grezzi, 2 in Europa (run del 10/12). |
| Unilever Italia | Sitemap + JSON-LD (`careers.unilever.com`) | FUNZIONA | Verificato nei run del 10/12. |
| Lactalis Italia (Galbani) | Portale `.htm` con sitemap | FUNZIONA | Verificato nei run del 10/12. |
| Ferrero Italia | `www.ferrerocareers.com` | NON GESTITO | Il sito risponde 403 alle richieste da GitHub: non raggiungibile. |
| Vergani / Autogrill (Avolta) | Pagina propria `www.autogrill.it/.../search-open-positions-...` | DA VERIFICARE | ATS non determinato. |
| Beiersdorf Italia | SuccessFactors classico (`career5.successfactors.eu/career?company=beiersdorfP`) | FUNZIONA | Feed XML: 138 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Reckitt Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=reckittb01`) | DA VERIFICARE |  |
| L'Oréal Italia | `careers-apply.loreal.com`, percorso `/Applicationmethods` | DA VERIFICARE | ATS non determinato. |
| Coty Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=Coty`) | FUNZIONA | Feed XML: 131 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Intercos | SuccessFactors classico (`career55.sapsf.eu/careers?company=intercosspP2`) | FUNZIONA | Feed XML: 4 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Prada Group | SuccessFactors classico (`career5.successfactors.eu/careers?company=pradaspaP2`) | FUNZIONA | Feed XML: 263 annunci, include Versace (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Dolce & Gabbana | SuccessFactors classico (`career2.successfactors.eu/careers?company=dolcegabba`) | FUNZIONA | Feed XML: 97 annunci, 0 BI (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Valentino | SuccessFactors classico (`career2.successfactors.eu/careers?company=valentinos`) | FUNZIONA | Feed XML: 59 annunci, 0 BI (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Zegna Group | Portale `.htm` con sitemap | FUNZIONA | Verificato nei run del 10/12. |
| Tod's Group | SuccessFactors classico (`career55.sapsf.eu/careers?company=todsspa`) | FUNZIONA | Feed XML: 11 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| OTB (Diesel) | SuccessFactors classico (`career2.successfactors.eu/careers?company=otbspa`) | FUNZIONA | Feed XML: 140 annunci, 0 BI (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| EssilorLuxottica Italia | SuccessFactors classico (`career5.successfactors.eu/careers?company=LUXGRP`) | DA VERIFICARE | Su SmartRecruiters (slug `essilorluxottica`) c'erano 7 annunci nella prova iniziale: da controllare quale sia la fonte giusta. |
| Safilo | `www.safilogroup.com/apply.html?jobId=` | DA VERIFICARE | ATS non determinato. |
| Pirelli | SuccessFactors classico (`career5.successfactors.eu/careers?company=Pirelli`) | FUNZIONA | Feed XML: 153 annunci, 0 BI (solo stage) (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Stellantis (uffici Milano) | `jobs.groupe-psa.com` | DA VERIFICARE | ATS non determinato. |
| BMW Italia | SuccessFactors classico (`career5.successfactors.eu/careers?company=bmwag`) | FUNZIONA | Feed XML: 280 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Volvo Car Italia | SuccessFactors classico (`career55.sapsf.eu/careers?company=volvoinfor`) | FUNZIONA | Feed XML: 371 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Alstom Italia | SuccessFactors classico (`career5.successfactors.eu/careers?company=ALSTOM`) | DA VERIFICARE |  |
| ATM Milano | SuccessFactors classico (`career2.successfactors.eu/careers?company=aziendatra`) | DA VERIFICARE |  |
| ABB Italia | Phenom (`careers.abb`, refNum `ABB1GLOBAL`) | FUNZIONA | 322 annunci letti, 6 dopo il filtro (run del 10/12). |
| Siemens Italia | Avature (`jobs.siemens.com`) | FUNZIONA | 26 grezzi, 12 in Europa; le sedi "Multiple Locations" restano senza paese. |
| Legrand / BTicino | Oracle Recruiting Cloud (`iadugs.fa.ocs.oraclecloud.com`, sito `CX_1001`) | FUNZIONA | 133 annunci letti, 0 dopo il filtro (run del 10/12). |
| Danone Italia | iCIMS (`enapply-danone.icims.com`) | NON GESTITO | Nessun collegamento iCIMS. |
| Kraft Heinz Italia | Eightfold, API pubblica | FUNZIONA | 209 annunci letti, 0 dopo il filtro (run del 10/12). |
| Henkel Italia | Cornerstone (`henkel.csod.com`) | NON GESTITO | Nessun collegamento. |
| Estée Lauder Italia | Eightfold, API pubblica | FUNZIONA | 209 annunci letti, 0 dopo il filtro (run del 10/12). |
| Giorgio Armani | PCRecruiter (`www2.pcrecruiter.net`) | NON GESTITO | Nessun collegamento. |
| Moncler | iCIMS (`careers-fr-moncler.icims.com`) | NON GESTITO | Nessun collegamento iCIMS. |
| Mercedes-Benz Italia | Taleo (`tas-daimler.taleo.net`) | NON GESTITO | Nessun collegamento Taleo. |
| SEA Aeroporti di Milano | NCore (`app.ncoreplat.com`) | NON GESTITO | Nessun collegamento. |
| Trenord | Altamira (`trenord.altamiraweb.com`) | NON GESTITO | Nessun collegamento. |
| Herno | - | SENZA INDIRIZZO | Manca l'indirizzo di esempio. |
| Iveco Group | - | SENZA INDIRIZZO | Manca l'indirizzo di esempio. |
| Hitachi Rail Italia | - | SENZA INDIRIZZO | Manca l'indirizzo di esempio. |

### Secondo elenco (10/12)

| Azienda | ATS / sito | Stato | Note |
|---|---|---|---|
| Candy Hoover (Haier Europe) | Workday (`haier.wd3.myworkdayjobs.com`) | FUNZIONA | 12 annunci letti, 1 dopo il filtro (run del 10/12). |
| Philips | Workday (`philips.wd3.myworkdayjobs.com`) | FUNZIONA | 291 annunci letti, 2 dopo il filtro (run del 10/12). |
| Novartis Italia | Workday (`novartis.wd3.myworkdayjobs.com`) | FUNZIONA | 186 annunci letti, 1 dopo il filtro (run del 10/12). |
| Sandoz Italia | Workday (`sandoz.wd103.myworkdayjobs.com`) | FUNZIONA | 245 annunci letti, 8 dopo il filtro (run del 10/12). |
| Pfizer Italia | Workday (`pfizer.wd1.myworkdayjobs.com`) | FUNZIONA | 313 annunci letti, 5 dopo il filtro (run del 10/12). |
| Bayer Italia | Workday (`bayer.wd103.myworkdayjobs.com`) | FUNZIONA | 251 annunci letti, 5 dopo il filtro (run del 10/12). |
| Bracco | Workday (`bracco.wd103.myworkdayjobs.com`) | FUNZIONA | 73 annunci letti, 1 dopo il filtro (run del 10/12). |
| Takeda Italia | Workday (`takeda.wd502.myworkdayjobs.com`) | FUNZIONA | 387 annunci letti, 3 dopo il filtro (run del 10/12). |
| Johnson & Johnson Italia | Workday (`jj.wd5.myworkdayjobs.com`) | FUNZIONA | 400 annunci letti, 9 dopo il filtro (run del 10/12). |
| Fastweb + Vodafone | Workday (`swisscom.wd103.myworkdayjobs.com`) | FUNZIONA | 31 annunci letti, 1 dopo il filtro (run del 10/12). |
| Iliad Italia | Workday (`iliad.wd3.myworkdayjobs.com`) | FUNZIONA | 12 annunci letti, 1 dopo il filtro (run del 10/12). |
| Sky Italia | Workday (`sky.wd3.myworkdayjobs.com`) | FUNZIONA | 33 annunci letti, 1 dopo il filtro (run del 10/12). |
| Salesforce Italia | Workday (`salesforce.wd12.myworkdayjobs.com`) | FUNZIONA | 400 annunci letti, 4 dopo il filtro (run del 10/12). |
| HP Italy | Workday (`hp.wd5.myworkdayjobs.com`) | FUNZIONA | 400 annunci letti, 4 dopo il filtro (run del 10/12). |
| Medtronic Italia | Workday (`medtronic.wd1.myworkdayjobs.com`) | FUNZIONA | 66 annunci letti, 0 dopo il filtro (run del 10/12). |
| Alcon Italia | Workday (`alcon.wd5.myworkdayjobs.com`) | FUNZIONA | 19 annunci letti, 1 dopo il filtro (run del 10/12). |
| Menarini (uffici Milano) | Workday (`menarini.wd103.myworkdayjobs.com`) | FUNZIONA | 37 annunci letti, 0 dopo il filtro (run del 10/12). |
| MSD Italia | Workday (`msd.wd5.myworkdayjobs.com`) | FUNZIONA | 380 annunci letti, 3 dopo il filtro (run del 10/12). |
| Gilead Italia | Workday (`gilead.wd1.myworkdayjobs.com`) | FUNZIONA | 312 annunci letti, 3 dopo il filtro (run del 10/12). |
| Richemont Italia | Workday (`richemont.wd3.myworkdayjobs.com`) | FUNZIONA | 188 annunci letti, 5 dopo il filtro (run del 10/12). |
| Swarovski Italia | Workday (`swarovski.wd3.myworkdayjobs.com`) | FUNZIONA | 7 annunci letti, 0 dopo il filtro (run del 10/12). |
| Snam | Workday (`wd103.myworkdaysite.com/snam`) | FUNZIONA | 17 annunci letti, 1 dopo il filtro (run del 10/12). |
| Becton Dickinson Italia | Workday, un sito per paese (17 siti) | FUNZIONA | Verificato nei run del 10/12. |
| IKEA Italia | SmartRecruiters (`InterIKEAGroup`) | FUNZIONA | 53 annunci letti, 1 dopo il filtro (run del 10/12). |
| SAP Italia | SmartRecruiters (`SAPITBusinessSysteme`) | FUNZIONA | 800 annunci letti, 7 dopo il filtro (run del 10/12). |
| Angelini Pharma (uffici Milano) | SmartRecruiters (`AngeliniPharmaSpa`) | FUNZIONA | 133 annunci letti, 1 dopo il filtro (run del 10/12). |
| BASF Italia | SuccessFactors classico, feed XML (`career5`, `C0000159936P`) | FUNZIONA | 523 annunci letti, 12 dopo il filtro (run del 10/12). |
| Boehringer Ingelheim Italia | SuccessFactors classico, feed XML (`career5`, `BoehringerPRD`) | FUNZIONA | 634 annunci letti, 14 dopo il filtro (run del 10/12). |
| Recordati | SuccessFactors classico, feed XML (`career55.sapsf.eu`, `recordatii`) | FUNZIONA | 90 annunci letti, 0 dopo il filtro (run del 10/12). |
| Zambon | SuccessFactors classico, feed XML (`career5`, `zambonspa`) | FUNZIONA | 15 annunci letti, 1 dopo il filtro (run del 10/12). |
| Dentsply Sirona Italia | SuccessFactors classico, feed XML (`career5`, `DENTSPLY`) | FUNZIONA | 170 annunci letti, 1 dopo il filtro (run del 10/12). |
| Alfasigma (uffici Milano) | SuccessFactors classico, feed XML (`career5`, `alfasigmas`) | FUNZIONA | 95 annunci letti, 2 dopo il filtro (run del 10/12). |
| Novo Nordisk Italia | SuccessFactors classico, feed XML (`career2`, `novonordisk`) | FUNZIONA | 139 annunci letti, 1 dopo il filtro (run del 10/12). |
| Webuild | SuccessFactors classico, feed XML (`career5`, `saliniimprP`) | FUNZIONA | 13 annunci letti, 0 dopo il filtro (run del 10/12). |
| Mundys | SuccessFactors classico, feed XML (`career55.sapsf.eu`, `atlantiasp`) | FUNZIONA | 1 annunci letti, 0 dopo il filtro (run del 10/12). |
| Tenova | SuccessFactors classico, feed XML (`career5`, `Techint`) | FUNZIONA | 35 annunci letti, 0 dopo il filtro (run del 10/12). |
| Marelli | SuccessFactors classico, feed XML (`career2`, `Marelli`) | FUNZIONA | 74 annunci letti, 0 dopo il filtro (run del 10/12). |
| Marni | SuccessFactors classico (`career2`, `otbspa`) | FUNZIONA | Stesso sito di OTB (già attivo): Marni è un marchio OTB. |
| Italgas | SuccessFactors classico (`career2`, `italgasret`) | DA VERIFICARE | Il feed XML risponde ma è vuoto. |
| Humanitas | SuccessFactors classico (`career2`, `humanitasm`) | DA VERIFICARE | Il feed XML risponde ma è vuoto. |
| Esselunga | SuccessFactors classico (`career5`, `esselungasP`) | DA VERIFICARE | Il feed XML risponde ma è vuoto. |
| Whirlpool EMEA | Eightfold, API pubblica | FUNZIONA | 67 annunci letti, 0 dopo il filtro (run del 10/12). |
| Saint-Gobain Italia | `joinus.saint-gobain.com` | DA VERIFICARE | ATS non determinato. |
| Mapei | Oracle Recruiting Cloud, API pubblica | FUNZIONA | 34 annunci letti, 0 dopo il filtro (run del 10/12). |
| A2A | Oracle Recruiting Cloud (`hdeh.fa.em3.oraclecloud.com`) | NON GESTITO | Il sito risponde 403 (WAF) alle richieste da GitHub: non raggiungibile. |
| Mondadori | Oracle Recruiting Cloud, API pubblica | FUNZIONA | 0 annunci letti, 0 dopo il filtro (run del 10/12). |
| Nexi | Oracle Recruiting Cloud, API pubblica | FUNZIONA | 1 annunci letti, 1 dopo il filtro (run del 10/12). |
| Dell Technologies Italia | Oracle Recruiting Cloud, API pubblica | FUNZIONA | 212 annunci letti, 0 dopo il filtro (run del 10/12). |
| Hera (uffici Milano) | Oracle Recruiting Cloud, API pubblica | FUNZIONA | 6 annunci letti, 0 dopo il filtro (run del 10/12). |
| Eni | Oracle Recruiting Cloud (`jobs.eni.com (sito `CX_1004`)`) | NON GESTITO | Il certificato del sito non viene accettato (errore TLS): non raggiungibile in modo sicuro. |
| Oracle Italia | Oracle Recruiting Cloud (`careers.oracle.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Saipem | NCore (`app.ncoreplat.com`) | NON GESTITO |  |
| Gruppo San Donato | NCore (`app.ncoreplat.com`) | NON GESTITO |  |
| Edison | join-us.it (`edison.join-us.it`) | NON GESTITO |  |
| WindTre | join-us.it (`windtregroup.join-us.it`) | NON GESTITO |  |
| Enel (uffici Milano) | `jobs.enel.com`, probabile Avature | DA VERIFICARE | Serve il percorso Avature (probe). |
| Sanofi Italia | Sitemap + JSON-LD | FUNZIONA | Verificato nei run del 10/12. |
| AstraZeneca Italia | Eightfold, API pubblica | FUNZIONA | 257 annunci letti, 5 dopo il filtro (run del 10/12). |
| Roche Italia | Phenom, API pubblica | FUNZIONA | 285 annunci letti, 22 dopo il filtro (run del 10/12). |
| Cisco Italia | Phenom, API pubblica | FUNZIONA | 263 annunci letti, 0 dopo il filtro (run del 10/12). |
| GE HealthCare Italia | Phenom, API pubblica | FUNZIONA | 266 annunci letti, 1 dopo il filtro (run del 10/12). |
| Chiesi Italia | SuccessFactors con sitemap | FUNZIONA | Verificato nei run del 10/12. |
| Vodafone Italia | Eightfold, API pubblica | FUNZIONA | 233 annunci letti, 18 dopo il filtro (run del 10/12). |
| Teva Italia | `www.careers.teva`, percorso `/careers/apply?pid=` | NON GESTITO | L'API Eightfold risponde 404 su questo dominio: da riguardare. |
| Microsoft Italia | Eightfold, API pubblica | FUNZIONA | 267 annunci letti, 7 dopo il filtro (run del 10/12). |
| Mediaset (MFE) | Portale `.htm` con sitemap | FUNZIONA | Verificato nei run del 10/12. |
| Gruppo CAP | `jobs.humanvalue.it` | DA VERIFICARE | HumanValue (non verificato). |
| RCS MediaGroup | `cairorcsmedia.it` | DA VERIFICARE | Sito proprio (WordPress). |
| Carrefour Italia | `lavoraconnoi.carrefour.it` | DA VERIFICARE | ATS non determinato. |
| Decathlon Italia | `lavoraconnoi.decathlon-careers.it` | DA VERIFICARE | ATS non determinato. |
| Leroy Merlin Italia | Sitemap annunci | FUNZIONA | Verificato nei run del 10/12. |
| MediaWorld | SuccessFactors con sitemap | FUNZIONA | Verificato nei run del 10/12. |
| Amazon Italia | amazon.jobs, ricerca JSON pubblica (solo paesi europei) | FUNZIONA | 225 annunci letti, 17 dopo il filtro (run del 10/12). |
| Zalando Italia | Sitemap `jobs.zalando.com` + pagine annuncio | FUNZIONA | 5 annunci letti, 5 dopo il filtro (run del 10/12). |
| Google Italia | `google.com/about/careers` | DA VERIFICARE | Sito proprio. |
| Lenovo Italia | Avature (`jobs.lenovo.com`) | FUNZIONA | Verificato nei run del 10/12. |
| STMicroelectronics | - | SENZA INDIRIZZO | L'indirizzo di esempio è di Philips (probabile errore di copia). |
| Micron (Avezzano/Agrate) | - | SENZA INDIRIZZO | L'indirizzo di esempio è `careers.ti.com` (Texas Instruments): probabile errore di copia. |
| Siemens Healthineers Italia | Avature (`jobs.siemens.com`), coperto dal connettore Siemens | FUNZIONA | Verificato nei run del 10/12. |
| Baxter Italia | Sitemap + JSON-LD | FUNZIONA | Verificato nei run del 10/12. |
| Abbott Italia | Sitemap + JSON-LD | FUNZIONA | Verificato nei run del 10/12. |
| Fresenius Kabi Italia | `careers.fresenius.com` | DA VERIFICARE | ATS non determinato. |
| Lilly Italia | `careers.lilly.com` | DA VERIFICARE | ATS non determinato. |
| Autostrade per l'Italia (uffici Milano) | SuccessFactors classico (`career55.sapsf.eu`) | SENZA INDIRIZZO | Nell'indirizzo manca `company=`: serve il codice azienda. |
| Fiamm Energy | `www.fiamm.com` | DA VERIFICARE | Sito proprio. |
| Sol Group | `joblink.allibo.com` | DA VERIFICARE | Allibo (non verificato). |
| Kering Italia | Eightfold, API pubblica | FUNZIONA | 244 annunci letti, 13 dopo il filtro (run del 10/12). |
| LVMH Italia | `www.lvmh.com/en/join-us` | DA VERIFICARE | Sito proprio. |
| Bulgari (uffici Milano) | `bulgari.recruitmentplatform.com` | DA VERIFICARE | ATS non determinato. |

## Attive nel sito ma fuori dall'elenco Excel

| Aziende | ATS | Note |
|---|---|---|
| LEGO | Workday (`lego.wd103.myworkdayjobs.com`) | 2 ricerche per run; funziona con User-Agent da browser, qualche 429 sul dettaglio. |
| AbbVie, Kiabi, Accor | SmartRecruiters | Accor: 22 grezzi, 0 BI nel run del 9/12. |
| Scalapay, Deliveroo | Greenhouse |  |
| Satispay, Qonto, Docebo, Serenis | Ashby | Serenis: 3 grezzi, 0 BI. |
| Alpinestars | Lever | 8 grezzi, 0 BI. |

## Come si aggiorna

Quando l'utente incolla nuove righe dell'Excel si aggiungono qui e si aggiorna lo stato dopo ogni verifica o run.
Lo stato FUNZIONA vale solo se l'azienda compare nel report `docs/ultimo_run.json` con `grezzi` > 0 e senza errore.

## Terzo elenco (10/12)
Prova del 10/12 (grezzi → dopo filtro). FUNZIONA = connettore ok, anche con 0 titoli BI.

| Azienda | Sistema | Stato | Note |
|---|---|---|---|
| Lindt, Nike, Puma, Columbia, Dow, Biogen, Viatris, Visa, Davines | Workday | FUNZIONA | Nike/Viatris/Visa con qualche 429 sui dettagli. |
| Club Med | Workday (`clubmed.wd3`, `External_Career_Site_2024`) | DA VERIFICARE | 0 annunci grezzi: il sito potrebbe essere cambiato. |
| Bonduelle, Lavazza, Amcor, Mondi, Adidas, Asics, NH, Tenaris, Gewiss, Radici, Camozzi, Tetra Pak, IMA, Technogym, Oberalp, ITA Airways | SuccessFactors XML | FUNZIONA | Adidas: feed oltre 8 MB, limite alzato a 30 MB. |
| Wizz Air | SuccessFactors XML | DA VERIFICARE | Il feed non contiene annunci. |
| Hilton, Marriott, IHG, SEW-Eurodrive, Brembo, illycaffè, Cargolux | Oracle | FUNZIONA | |
| Etihad, Glovo (Delivery Hero), Ryanair | SmartRecruiters | FUNZIONA | Glovo usa il gruppo Delivery Hero. |
| Octopus Energy, Serenis | Lever, Ashby | FUNZIONA | |
| Four Seasons, Verisure | Phenom | FUNZIONA | |
| Zignago, Veronesi, Mutti, Giovanni Rana | Altamira (sitemap) | FUNZIONA | Nessun titolo BI. |
| Gruppo SAVE | Altamira | DA VERIFICARE | Sitemap vuota. |
| Hilti | Avature (`hilticareers.avature.net`) | DA VERIFICARE | Il percorso `SearchJobs` non restituisce annunci. |
| Lenovo | Avature (`jobs.lenovo.com`) | IN PROVA | |
| Enel | Avature? | DA VERIFICARE | `jobs.enel.com/en_US/careers` dà 404. |
| L'Oréal | Avature? | DA VERIFICARE | 403 dal runner. |
| Parmalat | Portale Lactalis | FUNZIONA | Coperto da Lactalis Italia. |
| Granarolo, Esprinet | SuccessFactors XML | FUNZIONA | 2 e 3 annunci grezzi, nessun titolo BI. |
| Autostrade per l'Italia | SuccessFactors XML (`company=autostrade`) | DA VERIFICARE | Il feed XML non contiene annunci. |
| Casavo, Open Fiber | - | SENZA INDIRIZZO | |
| Rocco Forte, Volotea, Idealista, Cortilia, Il Santagostino, up2you, Unobravo, Fyul, Tecnica, Juventus | Teamtailor (RSS) | FUNZIONA | Vedi quarto elenco. |
| Schneider Electric | iCIMS | NON GESTITO | Il sito risponde 405 al runner. |
| SAME Deutz-Fahr | Workable (`sdfgroup`) | FUNZIONA | 0 annunci con le ricerche BI (10/12). |
| Altri (Eataly, Conad, Verallia, Neos, Inter, Starhotels, Emirates, Ferrarelle, Sapio, Amadori, ecc.) | portali propri | NON GESTITO | |

## Quarto elenco (10/12)
| Azienda | Sistema | Stato | Note |
|---|---|---|---|
| Disney | Phenom (`join.disneycareers.com`, `TWNTWDUS`) | FUNZIONA | 177 grezzi, 1 dopo il filtro, 19 fuori Europa. |
| Idealista, Fyul | Teamtailor (RSS) | FUNZIONA | 1 e 4 annunci dopo il filtro. |
| Rocco Forte, Volotea, Idealista, Cortilia, Il Santagostino, up2you, Unobravo, Fyul, Tecnica, Juventus | Teamtailor (RSS) | FUNZIONA | Vedi quarto elenco. |
| easyJet, Qatar Airways | Taleo | DA VERIFICARE | La ricerca REST risponde HTTP 400: il corpo della richiesta va corretto. |
| Netflix | Eightfold (`explore.jobs.netflix.net`) | DA VERIFICARE | HTTP 403 dall'API. |
| Bauli, Fileni, ENAV | Intervieweb | DA VERIFICARE | Pagine dietro schermata di accesso. |

| Trenord, Cremonini / Inalca | Altamira (sitemap) | FUNZIONA | Nessun titolo BI (5 e 20 annunci in sitemap). |

## Tentativi del 10/12 sulle piattaforme senza connettore
| Piattaforma | Aziende | Esito |
|---|---|---|
| Taleo (easyJet, Qatar Airways) | | La ricerca REST risponde ancora HTTP 400 ("An Error Occurred in TEE") anche con cookie di sessione, `csrftoken` e intestazioni da browser. Due tentativi, sospeso. |
| Taleo (Mercedes-Benz) | `tas-daimler.taleo.net` | La pagina di ricerca è uno stub di 1,5 KB, nessun codice portale: stesso problema di Taleo. |
| NCore | SEA, Saipem, San Donato | Applicazione web che si carica con JavaScript, nessun elenco leggibile dalla pagina. |
| PCRecruiter | Giorgio Armani | Servono l'indirizzo esatto della pagina carriere dell'azienda (quello disponibile è solo il dominio generico). |

## Aggiunte del 10/12 (da verificare al prossimo run)
| Azienda | Piattaforma | Stato | Note |
|---|---|---|---|
| Giorgio Armani | CareerPuck (`api.careerpuck.com/v1/public/job-boards/armani-corporate`) | DA VERIFICARE | Nuovo connettore `careerpuck`; la fonte originale e' PCRecruiter. |
| STMicroelectronics | Workday `st.wd3.myworkdayjobs.com/STCareers` | DA VERIFICARE | Il probe ha risposto 429 (sito esiste); sito indicato a tentativi. |
| Micron | Eightfold `careers.micron.com` | DA VERIFICARE | Il probe risponde 200. |

## Verifiche del 10/12 (feed vuoti, Mondadori, Club Med)
- Italgas, Wizz Air, Esselunga (e Humanitas, Autostrade): il feed XML SuccessFactors risponde 200 ma con `<Job-Listing></Job-Listing>` vuoto (69 byte); la pagina carriere e' disegnata da JavaScript e non ha link ad annunci. Il feed e' disattivato dall'azienda: serve un'altra fonte (sito proprio o altra piattaforma).
- Mondadori (Oracle): l'API risponde e il sito ha 16 annunci totali; la ricerca per parola chiave BI non trova nulla, quindi 0 grezzi non e' un errore.
- Club Med (Workday): l'API risponde 429 anche con una sola chiamata dai server GitHub; non risolvibile dal codice.

## Notte del 10/12: connettori aggiunti e problemi rimasti
**Aggiunte e funzionanti (leggono gli annunci):** Decathlon Italia (sitemap), SEA, Saipem, Gruppo San Donato (NCore via sitemap condivisa `app.ncoreplat.com`, filtro per slug azienda), Gruppo SAVE (elenco HTML), Qatar Airways (Avature) ed Etihad senza filtro Europa (`no_geo_filter`), ENAV, Fileni e Bauli (Intervieweb: elenco pubblico `/it/career`, Bauli puo' non rispondere perche' la pagina e' dietro login), Armani (CareerPuck), Micron (Eightfold), Lexroom (Ashby), easyJet (Taleo con corpo del browser).
**Aggiunte ma da guardare nel prossimo run:** Teva (Eightfold, API 403), Enel (Avature su `jobs.enel.com/en_US/careers`, la ricerca `SearchJobs` risponde 404: i `JobDetail` esistono ma l'elenco ha un altro percorso).
**Bloccate (non risolvibili dal codice):**
- iCIMS (Danone, Moncler, Schneider): il sito risponde 405 a ogni richiesta non da browser.
- Cornerstone (Henkel, MSC): pagina vuota che si riempie con JavaScript, serve un token dell'API.
- join-us.it (Edison, WindTre): errore di certificato TLS (catena incompleta); non si disattiva la verifica.
- L'Oreal (careers-apply): 403; A2A: 403; Ferrero: 403; Netflix e Teva (Eightfold): 403.
- Feed XML SuccessFactors vuoti: Italgas, Humanitas, Esselunga, Wizz Air, Autostrade, Reckitt, Alstom, ATM.
- Altri senza fonte leggibile: Sol (Allibo, serve il parametro azienda), Gruppo CAP (HumanValue, sitemap con indirizzi vuoti), Stellantis (TalentSoft: RSS da trovare), Fresenius (sitemap vuota), Carrefour (sitemap senza titoli: serve aprire ogni pagina), Safilo, Saint-Gobain, Lilly, Bulgari, RCS, LVMH, Fiamm, Google.
**Senza indirizzo:** Herno, Iveco, Hitachi Rail, Casavo, Open Fiber, STMicroelectronics (Workday risponde 422: nome sito sbagliato).

## 11/12: aggiunte dalla lista completa
- Funzionanti: Aviapartner (Recruitee, 58 annunci grezzi, 0 BI), Beretta Holding (ADP, 4 grezzi, solo titolo/sede/data), Mercedes-Benz (Taleo `ex`: 0 grezzi, servono altri parametri).
- Feed SuccessFactors vuoti: Reckitt, Alstom, ATM; EssilorLuxottica: timeout della lettura.
- Segnaposto senza connettore (58): Henkel, Moncler, Herno, Safilo, Stellantis, Iveco, Hitachi Rail, Saint-Gobain, Eni, Edison, WindTre, RCS, Carrefour, Google, Oracle, Fresenius Kabi, Lilly, CAP, Fiamm, Sol, LVMH, Bulgari, Star, Ferrarelle, Eataly, Conad, Verallia, Amer Sports, Golden Goose, Intersport, Mandarin Oriental, Belmond, Starhotels, Neos, Lufthansa, Emirates, Swissport (iCIMS), DAZN, Sapio, Bending Spoons, Casavo, Immobiliare.it, Schneider, Italcementi, Siad, Coesia, Amadori, Dainese, BasicNet, Bluserena, Aeroitalia, Open Fiber, jethr, accuracy, Auxiell, caffeina, Vinted, Air France-KLM.
- Coperte da altri feed: Marni (OTB, `otbspa`), Parmalat (sito Lactalis Italia).
- Provate e non corrispondenti: Vinted (non Greenhouse), DAZN (non Lever), Mandarin Oriental (non Teamtailor), Golden Goose (non Oracle API), Ferrarelle/Sapio/Amadori (pagine di reindirizzamento).

## 11/12 pomeriggio
- Funzionanti: Henkel e MSC (Cornerstone), Edison e WindTre (join-us.it), Moncler/Schneider (Jibe), Danone (AEM). Fresenius (kundenheimat): da verificare nel run.
- Sol Group: nessuna posizione aperta, ignorata. Gruppo CAP: solo 2 annunci HumanValue nella pagina "altre opportunita'", non letti.
- In sospeso: Carrefour (serve la richiesta dell'elenco; il sito e' dietro Cloudflare), Stellantis (elenco caricato via JavaScript, nessuna richiesta utile), altri iCIMS (servono gli indirizzi di marca), STMicroelectronics (422), Enel (404), A2A/Teva/Netflix/L'Oreal/Ferrero (403).
- RAL vuota da capire: Bracco "Data Scientist - Industrial Analytics", Angelini "Cash Flow Planning", Sanofi "KPI & Performance Analytics Lead" (Geel, Belgio).

### Aggiornamento 15/12 (sera)

**Funzionano (verificati in un run):** Lilly (249 letti, 0 tenuti), Safilo (21/0), Bulgari (98/1), Amer Sports (49/2), Golden Goose (36/0), Dainese (7/0), Bending Spoons (88/0), DAZN (51/0), Lufthansa Group (209/7), BasicNet (43/0), Coesia (113/2), Oracle (288/0).
**Scritti ma non ancora provati in un run:** Eni, Siad, Neos, Vinted (corretto), GBfoods/Star, Ferrero.
**Bloccate dal sito (403), non aggirate:** Saint-Gobain, A2A. (Ferrero ora risponde 200: collegamento scritto.)
**In attesa di dati dall'utente:** Heidelberg Materials (serve la chiamata che da' la chiave Typesense di `api.my-job-shop.com`, la chiave scade in circa un'ora), Verallia (chiamata Aura con l'elenco annunci), Ferrarelle (`jobs.php` risponde solo uno script: serve la chiamata dell'elenco), LVMH e Google (nessuna chiamata Fetch/XHR vista; Google solo con curl da incognito), Autogrill/Avolta, Air France-KLM, Immobiliare.it, RCS, Fiamm, Gruppo CAP.
**Ignorate:** Eataly (chiude la connessione), Intersport (curl di reCAPTCHA), Herno, Iveco, Hitachi Rail, Casavo, Open Fiber, Sol, e il gruppo hotel/ristorazione/startup senza indirizzo.

**Siemens (15/12 tardo pomeriggio):** annuncio "Product Owner Data Factory Analytics" = Amadora e Porto (PT); sede corretta dal dettaglio, da verificare nel prossimo run.

**Run di prova 15/12 14:53 UTC:** Ferrero, Vinted, Eni, Siad, Star, Neos funzionano (0 errori feed). Link Coesia 404 (da correggere, serve un link reale); Bulgari, Lufthansa, Ferrero ok.
