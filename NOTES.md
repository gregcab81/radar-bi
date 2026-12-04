# Note di progetto - Radar BI

## Scopo
Sito statico che raccoglie annunci di lavoro Business Intelligence in grandi aziende,
leggendo i feed pubblici dei siti carriera (Workday, Greenhouse, Lever, Ashby).
Lo script `build_site.py` genera `docs/index.html`, pubblicato con GitHub Pages.

## Stato attuale
- `build_site.py` usa solo la libreria standard di Python.
- Attivo solo LEGO (Workday, tenant `lego`, host `lego.wd103.myworkdayjobs.com`,
  site `LEGO_External`) con `remote_required=False`, perché il campo località di Workday
  non indica quasi mai "remote".
- Campari ha ats `phenom` e nessun feed: resta solo come link di ricerca.
- Le altre aziende hanno token `None` e vengono saltate.
- `.github/workflows/jobs.yml` esegue lo script ogni giorno alle 06:00 UTC
  e committa `docs/` se cambia qualcosa.

## Cosa non è verificato
- Le chiamate reali a Workday non sono state testate dall'ambiente di lavoro.
- Il filtro remote per LEGO è disattivato (`remote_required=False`).
- Campari non ha feed.

## Prossimi passi
- Aggiungere altre aziende, verificando prima il sito carriere (ATS e token reali).
- Valutare un filtro remote più preciso.
