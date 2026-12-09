# Aziende: cosa funziona e cosa no

File di tracciamento dell'elenco aziende (colonne `azienda`, `ats`, `url_annuncio_esempio` dell'Excel di lavoro).
L'ATS è dedotto dall'indirizzo di esempio, salvo dove è scritto "verificato"; nessun parametro di tracciamento dei link è conservato.

Stati: **FUNZIONA** = attivo nel sito; **IN PROVA** = attivato nel sito, da confermare dal run; **PRONTO** = l'ATS ha già un collegamento, basta aggiungere i dati; **DA VERIFICARE** = ATS non determinato o sito da guardare;
**NON GESTITO** = ATS senza collegamento; **SENZA INDIRIZZO** = manca l'indirizzo di esempio.

Conteggio: FUNZIONA 8, IN PROVA 7 (attivati, in attesa del primo run), DA VERIFICARE 28, NON GESTITO 9, SENZA INDIRIZZO 3 (totale 55).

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
| Kimberly-Clark Italia | Workday (`kimberlyclark.wd1.myworkdayjobs.com`, sito `GLOBAL`) | IN PROVA | Il collegamento Workday esiste: basta aggiungere tenant e sito. |
| Haleon Italia | Workday (`gsknch.wd3.myworkdayjobs.com`, sito `GSKCareers`) | IN PROVA | Come sopra. |
| Yoox Net-a-Porter | Workday (`luxexperience.wd103.myworkdayjobs.com`, sito `LuxExperience_Careers`) | IN PROVA | Il collegamento Workday esiste. |
| Leonardo (Elicotteri) | Workday (`leonardocompany.wd3.myworkdayjobs.com`, sito `LeonardoCareerSite`) | IN PROVA | Il collegamento Workday esiste. |
| Thales Alenia Space Italia | Workday (`thales.wd3.myworkdayjobs.com`, sito `Careers`) | IN PROVA | È il sito del gruppo Thales, non solo Thales Alenia Space. |
| Prysmian Group | Workday (`prysmiangroup.wd3.myworkdayjobs.com`, sito `Careers`) | IN PROVA | Il collegamento Workday esiste. |
| Bosch Italia | SmartRecruiters (`BoschGroup`) | IN PROVA | Il collegamento SmartRecruiters esiste: basta il token. |
| Coca-Cola HBC Italia | `careers.coca-colahellenic.com`, percorso `/ApplicationMethods` | DA VERIFICARE | ATS non determinato. |
| Unilever Italia | `careers.unilever.com`, percorso `/sys/apply` | DA VERIFICARE | ATS non determinato. |
| Lactalis Italia (Galbani) | `jobs.lactalisvaloreitalia.it`, percorso `/jobs/send-cv` | DA VERIFICARE | ATS non determinato; stesso schema di Zegna. |
| Ferrero Italia | `www.ferrerocareers.com/it/it/jobs/...` | DA VERIFICARE | Probabile Phenom (da schema dell'indirizzo, non verificato). |
| Vergani / Autogrill (Avolta) | Pagina propria `www.autogrill.it/.../search-open-positions-...` | DA VERIFICARE | ATS non determinato. |
| Beiersdorf Italia | SuccessFactors classico (`career5.successfactors.eu/career?company=beiersdorfP`) | DA VERIFICARE | Il sito classico non ha sitemap (provato su Barilla). |
| Reckitt Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=reckittb01`) | DA VERIFICARE |  |
| L'Oréal Italia | `careers-apply.loreal.com`, percorso `/Applicationmethods` | DA VERIFICARE | ATS non determinato. |
| Coty Italia | SuccessFactors classico (`career2.successfactors.eu/careers?company=Coty`) | DA VERIFICARE |  |
| Intercos | SuccessFactors classico (`career55.sapsf.eu/careers?company=intercosspP2`) | DA VERIFICARE |  |
| Prada Group | SuccessFactors classico (`career5.successfactors.eu/careers?company=pradaspaP2`) | DA VERIFICARE |  |
| Dolce & Gabbana | SuccessFactors classico (`career2.successfactors.eu/careers?company=dolcegabba`) | DA VERIFICARE |  |
| Versace | SuccessFactors classico, ma con `company=pradaspaP2` | DA VERIFICARE | L'indirizzo è identico a quello di Prada: probabile errore di copia, da ricontrollare. |
| Valentino | SuccessFactors classico (`career2.successfactors.eu/careers?company=valentinos`) | DA VERIFICARE |  |
| Zegna Group | `careers.zegnagroup.com`, percorso `/jobs/send-cv` | DA VERIFICARE | ATS non determinato; stesso schema di Lactalis. |
| Tod's Group | SuccessFactors classico (`career55.sapsf.eu/careers?company=todsspa`) | DA VERIFICARE |  |
| OTB (Diesel) | SuccessFactors classico (`career2.successfactors.eu/careers?company=otbspa`) | DA VERIFICARE |  |
| EssilorLuxottica Italia | SuccessFactors classico (`career5.successfactors.eu/careers?company=LUXGRP`) | DA VERIFICARE | Su SmartRecruiters (slug `essilorluxottica`) c'erano 7 annunci nella prova iniziale: da controllare quale sia la fonte giusta. |
| Safilo | `www.safilogroup.com/apply.html?jobId=` | DA VERIFICARE | ATS non determinato. |
| Pirelli | SuccessFactors classico (`career5.successfactors.eu/careers?company=Pirelli`) | DA VERIFICARE |  |
| Stellantis (uffici Milano) | `jobs.groupe-psa.com` | DA VERIFICARE | ATS non determinato. |
| BMW Italia | SuccessFactors classico (`career5.successfactors.eu/careers?company=bmwag`) | DA VERIFICARE |  |
| Volvo Car Italia | SuccessFactors classico (`career55.sapsf.eu/careers?company=volvoinfor`) | DA VERIFICARE |  |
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
