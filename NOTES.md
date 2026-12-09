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
- Le altre aziende hanno token `None`: restano solo come link di ricerca carriere.
- Le richieste HTTP ritentano su 429 e 503 fino a 5 tentativi, con backoff
  (10s, 20s, 40s, 80s) o `Retry-After` se più lungo. Tra le pagine Workday c'è una pausa di 1,5s.
  Le aziende Workday (LEGO, Mars, Mondelez) si scaricano una alla volta, non in parallelo.
  Motivo: i run del 4 dicembre davano `HTTP Error 429` su LEGO e Mars, con 0 annunci grezzi.
  Con 4 tentativi (5s–20s) il 429 non si risolveva: il run 47387237963 lo confermava.
- Filtri sugli annunci: titolo BI (vedi `TITLE_RE`), esclusi consulenza/stage/**junior** (`EXCLUDE_RE`)
  e tenuti solo annunci con almeno una sede in Italia/Europa (`EUROPE`) o con paese non riconosciuto.
  Il paese viene dalla località di ogni annuncio, non dal paese scritto in `COMPANIES`; per
  SmartRecruiters si legge anche il codice finale (", US", ", GB"→UK). Il report ha `fuori_europa` per azienda.
- Sul sito ogni annuncio ha: logo azienda (favicon dal campo `domain` di `COMPANIES`, via Google),
  bandiera del paese (flagcdn.com), pill del livello (Head/Director/Lead/Manager/Senior, dal titolo)
  e pill della RAL, estratta dal testo dell'annuncio (`extract_ral`): spesso vuota, soprattutto in Italia.
  Le regole di colore delle pill sono da definire (classi `.pill.lvl-*` e `.pill.ral`).
- `docs/pbi_cache.json` ora salva `{"pbi": bool, "ral": str}` per annuncio.
- `.github/workflows/jobs.yml` esegue lo script ogni giorno alle 06:00 UTC
  e committa `docs/` se cambia qualcosa.

## Cosa non è verificato
- Le chiamate reali ai feed non sono testate dall'ambiente di lavoro: il retry è stato
  verificato solo con risposte finte (mock di `urlopen`).
- Il filtro remote è disattivato per tutte le aziende attive (`remote_required=False`).
- Logo e bandiere dipendono da servizi esterni (Google favicons, flagcdn): non verificati da qui.
- L'estrazione della RAL è per espressioni regolari e provata solo con testi finti.

## Prossimi passi
- Aggiungere altre aziende, verificando prima il sito carriere (ATS e token reali).
- Valutare un filtro remote più preciso.
