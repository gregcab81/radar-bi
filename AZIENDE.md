# Aziende: cosa funziona e cosa no

File di tracciamento dell'elenco aziende (colonne `azienda`, `ats`, `url_annuncio_esempio` dell'Excel di lavoro).
L'ATS è dedotto dall'indirizzo di esempio, salvo dove è scritto "verificato"; nessun parametro di tracciamento dei link è conservato.

Stati: **FUNZIONA** = attivo nel sito; **PRONTO** = l'ATS ha già un collegamento, basta aggiungere i dati; **DA VERIFICARE** = ATS non determinato o sito da guardare;
**NON GESTITO** = ATS senza collegamento; **SENZA INDIRIZZO** = manca l'indirizzo di esempio.

Conteggio (primo elenco): FUNZIONA 26, DA VERIFICARE 20 circa, NON GESTITO 9, SENZA INDIRIZZO 3; secondo elenco (95 righe, 10/12): vedi la sezione dedicata. Classici con feed vuoto: Reckitt, Alstom, ATM Milano; EssilorLuxottica in timeout.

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
| Coca-Cola HBC Italia | `careers.coca-colahellenic.com`, percorso `/ApplicationMethods` | DA VERIFICARE | ATS non determinato. |
| Unilever Italia | `careers.unilever.com`, percorso `/sys/apply` | DA VERIFICARE | ATS non determinato. |
| Lactalis Italia (Galbani) | `jobs.lactalisvaloreitalia.it`, percorso `/jobs/send-cv` | DA VERIFICARE | ATS non determinato; stesso schema di Zegna. |
| Ferrero Italia | `www.ferrerocareers.com/it/it/jobs/...` | DA VERIFICARE | Probabile Phenom (da schema dell'indirizzo, non verificato). |
| Vergani / Autogrill (Avolta) | Pagina propria `www.autogrill.it/.../search-open-positions-...` | DA VERIFICARE | ATS non determinato. |
| Beiersdorf Italia | SuccessFactors classico (`career5.successfactors.eu/career?company=beiersdorfP`) | FUNZIONA | Feed XML: 138 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Reckitt Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=reckittb01`) | DA VERIFICARE |  |
| L'Oréal Italia | `careers-apply.loreal.com`, percorso `/Applicationmethods` | DA VERIFICARE | ATS non determinato. |
| Coty Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=Coty`) | FUNZIONA | Feed XML: 131 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Intercos | SuccessFactors classico (`career55.sapsf.eu/careers?company=intercosspP2`) | FUNZIONA | Feed XML: 4 annunci (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Prada Group | SuccessFactors classico (`career5.successfactors.eu/careers?company=pradaspaP2`) | FUNZIONA | Feed XML: 263 annunci, include Versace (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Dolce & Gabbana | SuccessFactors classico (`career2.successfactors.eu/careers?company=dolcegabba`) | FUNZIONA | Feed XML: 97 annunci, 0 BI (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Versace | SuccessFactors classico, ma con `company=pradaspaP2` | DA VERIFICARE | L'indirizzo è identico a quello di Prada: probabile errore di copia, da ricontrollare. |
| Valentino | SuccessFactors classico (`career2.successfactors.eu/careers?company=valentinos`) | FUNZIONA | Feed XML: 59 annunci, 0 BI (feed `career?company=...&career_ns=job_listing_summary&resultType=XML`). |
| Zegna Group | `careers.zegnagroup.com`, percorso `/jobs/send-cv` | DA VERIFICARE | ATS non determinato; stesso schema di Lactalis. |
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
| ABB Italia | `careers.abb`, percorso `/global/it/job/` | DA VERIFICARE | Probabile Phenom (non verificato). |
| Siemens Italia | `jobs.siemens.com`, percorso `/externaljobs/ApplicationMethods` | DA VERIFICARE | ATS non determinato. |
| Legrand / BTicino | Oracle Recruiting Cloud (`iadugs.fa.ocs.oraclecloud.com`, sito `CX_1001`) | DA VERIFICARE | Nessun collegamento; Oracle ha di solito un'API pubblica da verificare. |
| Danone Italia | iCIMS (`enapply-danone.icims.com`) | NON GESTITO | Nessun collegamento iCIMS. |
| Kraft Heinz Italia | `jobs.kraftheinz.com`, percorso `/careers/apply?pid=` | NON GESTITO | Probabile Eightfold (da schema dell'indirizzo, non verificato); nessun collegamento. |
| Henkel Italia | Cornerstone (`henkel.csod.com`) | NON GESTITO | Nessun collegamento. |
| Estée Lauder Italia | `careers.elcompanies.com`, percorso `/careers/apply?pid=` | NON GESTITO | Probabile Eightfold (non verificato). |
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
| Becton Dickinson Italia | Workday (`bdx.wd1.myworkdayjobs.com`, sito `EXTERNAL_CAREER_SITE_MALAYSIA`) | FUNZIONA | 13 annunci letti, 0 dopo il filtro (run del 10/12). |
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
| Whirlpool EMEA | `jobs.whirlpool.com`, percorso `/careers?pid=` | NON GESTITO | Probabile Eightfold (non verificato). |
| Saint-Gobain Italia | `joinus.saint-gobain.com` | DA VERIFICARE | ATS non determinato. |
| Mapei | Oracle Recruiting Cloud (`fa-elhu-saasfaprod1.fa.ocs.oraclecloud.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| A2A | Oracle Recruiting Cloud (`hdeh.fa.em3.oraclecloud.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Mondadori | Oracle Recruiting Cloud (`eizj.fa.em2.oraclecloud.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Nexi | Oracle Recruiting Cloud (`fa-ewwx-saasfaprod1.fa.ocs.oraclecloud.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Dell Technologies Italia | Oracle Recruiting Cloud (`enterpriseplatform.dell.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Hera (uffici Milano) | Oracle Recruiting Cloud (`hdbj.fa.em2.oraclecloud.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Eni | Oracle Recruiting Cloud (`jobs.eni.com (sito `CX_1004`)`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Oracle Italia | Oracle Recruiting Cloud (`careers.oracle.com`) | NON GESTITO | Nessun collegamento Oracle: ha di solito un'API pubblica, candidato per il prossimo collegamento (8 aziende). |
| Saipem | NCore (`app.ncoreplat.com`) | NON GESTITO |  |
| Gruppo San Donato | NCore (`app.ncoreplat.com`) | NON GESTITO |  |
| Edison | join-us.it (`edison.join-us.it`) | NON GESTITO |  |
| WindTre | join-us.it (`windtregroup.join-us.it`) | NON GESTITO |  |
| Enel (uffici Milano) | `jobs.enel.com` | DA VERIFICARE | ATS non determinato. |
| Sanofi Italia | `jobs.sanofi.com`, percorso `/sys/apply/` | DA VERIFICARE | ATS non determinato. |
| AstraZeneca Italia | Eightfold (`astrazeneca.eightfold.ai`) | NON GESTITO |  |
| Roche Italia | `careers.roche.com`, percorso `/global/en/apply?jobSeqNo=` | NON GESTITO | Probabile Phenom (non verificato). |
| Cisco Italia | `careers.cisco.com`, percorso `/global/en/apply?jobSeqNo=` | NON GESTITO | Probabile Phenom (non verificato). |
| GE HealthCare Italia | `careers.gehealthcare.com`, percorso `/global/en/apply?jobSeqNo=` | NON GESTITO | Probabile Phenom (non verificato). |
| Chiesi Italia | `careers.chiesi.com` | DA VERIFICARE | ATS non determinato. |
| Vodafone Italia | `jobs.vodafone.com`, percorso `/careers/apply?pid=` | NON GESTITO | Probabile Eightfold (non verificato). |
| Teva Italia | `www.careers.teva`, percorso `/careers/apply?pid=` | NON GESTITO | Probabile Eightfold (non verificato). |
| Microsoft Italia | `apply.careers.microsoft.com`, percorso `/careers/apply?pid=` | NON GESTITO | Probabile Eightfold (non verificato). |
| Mediaset (MFE) | `lavoraconnoi.mediaset.it` | DA VERIFICARE | ATS non determinato (probabile HumanValue). |
| Gruppo CAP | `jobs.humanvalue.it` | DA VERIFICARE | HumanValue (non verificato). |
| RCS MediaGroup | `cairorcsmedia.it` | DA VERIFICARE | Sito proprio (WordPress). |
| Carrefour Italia | `lavoraconnoi.carrefour.it` | DA VERIFICARE | ATS non determinato. |
| Decathlon Italia | `lavoraconnoi.decathlon-careers.it` | DA VERIFICARE | ATS non determinato. |
| Leroy Merlin Italia | `lavoro.leroymerlin.it` | DA VERIFICARE | ATS non determinato. |
| MediaWorld | `careers.mediamarktsaturn.com` | DA VERIFICARE | ATS non determinato. |
| Amazon Italia | `atoz.amazon` | NON GESTITO | Il sito amazon.jobs ha una ricerca JSON pubblica: da verificare. |
| Zalando Italia | `jobs.zalando.com` | DA VERIFICARE | Ha un'API propria: da verificare. |
| Google Italia | `google.com/about/careers` | DA VERIFICARE | Sito proprio. |
| Lenovo Italia | `jobs.lenovo.com` | DA VERIFICARE | ATS non determinato. |
| STMicroelectronics | - | SENZA INDIRIZZO | L'indirizzo di esempio è di Philips (probabile errore di copia). |
| Micron (Avezzano/Agrate) | - | SENZA INDIRIZZO | L'indirizzo di esempio è `careers.ti.com` (Texas Instruments): probabile errore di copia. |
| Siemens Healthineers Italia | `jobs.siemens.com` | DA VERIFICARE | Come Siemens: ATS non determinato. |
| Baxter Italia | `jobs.baxter.com` | DA VERIFICARE | ATS non determinato. |
| Abbott Italia | `www.jobs.abbott` | DA VERIFICARE | ATS non determinato. |
| Fresenius Kabi Italia | `careers.fresenius.com` | DA VERIFICARE | ATS non determinato. |
| Lilly Italia | `careers.lilly.com` | DA VERIFICARE | ATS non determinato. |
| Autostrade per l'Italia (uffici Milano) | SuccessFactors classico (`career55.sapsf.eu`) | SENZA INDIRIZZO | Nell'indirizzo manca `company=`: serve il codice azienda. |
| Fiamm Energy | `www.fiamm.com` | DA VERIFICARE | Sito proprio. |
| Sol Group | `joblink.allibo.com` | DA VERIFICARE | Allibo (non verificato). |
| Kering Italia | `careers.kering.com`, percorso `/careers/<id>` | NON GESTITO | Probabile Eightfold (non verificato). |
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
