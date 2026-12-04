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
- Le richieste HTTP ritentano su 429 e 503 fino a 4 tentativi, con backoff
  (5s, 10s, 20s) o `Retry-After` se presente. Tra le pagine Workday c'è una pausa di 1,5s.
  Motivo: i run del 4 dicembre davano `HTTP Error 429` su LEGO e Mars, con 0 annunci grezzi.
- `.github/workflows/jobs.yml` esegue lo script ogni giorno alle 06:00 UTC
  e committa `docs/` se cambia qualcosa.

## Cosa non è verificato
- Le chiamate reali ai feed non sono testate dall'ambiente di lavoro: il retry è stato
  verificato solo con risposte finte (mock di `urlopen`).
- Il filtro remote è disattivato per tutte le aziende attive (`remote_required=False`).

## Prossimi passi
- Aggiungere altre aziende, verificando prima il sito carriere (ATS e token reali).
- Valutare un filtro remote più preciso.
