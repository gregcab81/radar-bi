# Radar BI

Raccoglie ogni giorno annunci di lavoro Business Intelligence in grandi aziende, leggendo i feed pubblici dei loro
siti carriera (Workday, Greenhouse, Lever, Taleo, Oracle e altri), e li mostra in un sito privato.

## Come è fatto

| Parte | Dove | Cosa fa |
| --- | --- | --- |
| Raccolta | `build_site.py` (solo libreria standard) | Scarica gli annunci, li filtra e scrive `docs/jobs.json` e `docs/ultimo_run.json` |
| Pianificazione | `.github/workflows/jobs.yml` | Ogni giorno alle 06:00 UTC (GitHub lo avvia con ore di ritardo): esegue la raccolta, committa `docs/`, poi carica gli annunci su D1 con `cloudflare_sync.py` |
| Database | Cloudflare D1 `radar-bi` | Annunci, candidature (`stato`), accessi |
| Sito e API | Cloudflare Worker (`sito/`, `wrangler.toml`) | Pagina protetta da password, `/api/dati`, `/api/stato` |
| Pubblicazione del sito | `.github/workflows/sito.yml` | A ogni modifica di `sito/**` crea le tabelle, pubblica il Worker, imposta la password |

Indirizzo: `https://radar-bi.gregcab.workers.dev` (accesso con password).

## Esecuzione locale

```bash
python build_site.py          # raccolta completa (richiede rete verso i siti carriera)
python build_site.py --debug  # stampa gli annunci grezzi per la diagnostica
```

Prova su poche aziende: scrivere i nomi in `PROVA.txt` (uno per riga) prima di un run manuale, poi rimuoverlo.

## Segreti di GitHub (Settings > Secrets and variables > Actions)

`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_DATABASE_ID`, `SITO_PASSWORD` (almeno 12 caratteri).

## Cartelle

- `sito/` Worker, accesso e pagine (`pagine/index.html`, `stile.css`, `app.txt`).
- `database/schema.sql` tabelle D1.
- `docs/` dati dei run (`jobs.json`, cache, `seen.json`, ...): scritti solo dal run.
- `NOTES.md`, `AZIENDE.md` note di lavoro e stato delle aziende.
