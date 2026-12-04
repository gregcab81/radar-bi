# Radar BI

Sito statico che raccoglie annunci di lavoro Business Intelligence in grandi aziende,
leggendo i feed pubblici dei loro siti carriera (Workday, Greenhouse, Lever, Ashby).

## Esecuzione

```bash
python build_site.py          # genera docs/index.html
python build_site.py --debug  # stampa gli annunci grezzi per la diagnostica
```

Serve solo Python 3, nessuna dipendenza.

## Aggiornamento giornaliero
Il workflow `.github/workflows/jobs.yml` ("build-bi-jobs") gira ogni giorno alle 06:00 UTC
(oppure a mano da Actions → workflow_dispatch), esegue lo script e committa `docs/` se è cambiato.

## Pubblicazione
Il sito è servito con GitHub Pages dal branch `main`, cartella `/docs`:
`https://<utente>.github.io/radar-bi/`.
