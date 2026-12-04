# Riepilogo attività - Radar BI

Data: 2026-12-04

## Obiettivo
Preparare il progetto `radar-bi` (sito statico con annunci di lavoro Business Intelligence
in grandi aziende) e pubblicarlo su GitHub con GitHub Pages.

## Esito
| Voce | Stato |
|---|---|
| File del progetto in posizione corretta | Fatto |
| Titolo e h1 aggiornati | Fatto |
| `.gitignore`, `NOTES.md`, `README.md` | Fatti |
| Commit iniziale | Fatto |
| Repository pubblico su GitHub e push di `main` | Fatto |
| GitHub Pages (branch `main`, cartella `/docs`) | Attivato a mano dall'utente |
| Workflow `build-bi-jobs` lanciato | Esito positivo, **0 annunci** |

## Link
- Repository: https://github.com/gregcab81/radar-bi (pubblico)
- Sito: https://gregcab81.github.io/radar-bi/ (non verificato dall'ambiente di lavoro)
- Run del workflow: https://github.com/gregcab81/radar-bi/actions/runs/47354714790

## Commit
- `afa5afd` - Primo commit: Radar BI
- `2ad0e43` - Aggiorna annunci BI (fatto dal workflow, aggiunge `docs/`)

## Modifiche fatte
- `jobs.yml` spostato in `.github/workflows/`.
- In `build_site.py` cambiati solo `<title>` e `<h1>` in
  "Radar BI - ruoli Business Intelligence nelle grandi aziende". Logica invariata.
- Creati `.gitignore` (`__pycache__/`, `*.pyc`), `NOTES.md` e `README.md`.

## Problemi incontrati
- Cartella di lavoro inizialmente vuota: i due file sono stati forniti dall'utente.
- `GH_TOKEN` dell'ambiente non valido. La sessione non può creare repository pubblici
  né usare GraphQL: il repository è stato creato dall'utente su GitHub e poi collegato.
- L'API di Pages è bloccata dal proxy della sessione: attivazione fatta a mano da
  Settings → Pages.
- Identità git dei commit: `Claude <noreply@anthropic.com>` (già configurata, non impostata
  globalmente da me).

## Da sapere
- **0 annunci:** il workflow è andato a buon fine, ma la pagina mostra 0 annunci. Causa non
  accertata, perché i log non erano leggibili dall'ambiente di lavoro. Le ipotesi sono
  l'endpoint Workday che non risponde (lo script lo riporta solo come `[skip]` su stderr)
  oppure il filtro sui titoli. La logica di filtro non è stata toccata.
- Le chiamate reali a Workday non sono mai state testate.
- Il filtro remote per LEGO è disattivato (`remote_required=False`).
- Campari non ha feed, le altre aziende hanno token `None`.

## Prossimi passi
1. Diagnosticare i 0 annunci: `python build_site.py --debug` in locale, oppure i log del
   passaggio "Genera il sito" nel run.
2. Verificare che il sito sia online e che il deploy di Pages sia verde.
3. Aggiungere altre aziende, verificando prima ATS e token sul sito carriere.
4. Valutare un filtro remote più preciso.
