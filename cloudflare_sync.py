#!/usr/bin/env python3
"""Carica gli annunci (docs/jobs.json) nel database Cloudflare D1 tramite l'API REST. Solo libreria standard.

Variabili d'ambiente (secret di GitHub): CLOUDFLARE_API_TOKEN, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_DATABASE_ID.
Se mancano non fa nulla; un errore non blocca il workflow (esce con 0 e stampa il motivo).
Tabelle scritte qui: `annunci` (una riga per annuncio, chiave = indirizzo del primo posto) e `meta` (elenco aziende senza feed,
data di aggiornamento). Le candidature (`stato`) le scrive solo il sito."""
import datetime
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
JOBS_FILE = ROOT / "docs" / "jobs.json"
TOKEN = os.environ.get("CLOUDFLARE_API_TOKEN", "")
ACCOUNT = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")
DB = os.environ.get("CLOUDFLARE_DATABASE_ID", "")
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/d1/database/{DB}/query"

SCHEMA = [   # stesse definizioni di database/schema.sql (le crea anche il workflow del sito)
    """CREATE TABLE IF NOT EXISTS annunci (
         k TEXT PRIMARY KEY, azienda TEXT, titolo TEXT, paesi TEXT, power_bi INTEGER, ral TEXT, livello TEXT,
         modalita TEXT, aggiornato_il TEXT, nuovo INTEGER, scomparso INTEGER, dati TEXT, sync TEXT)""",
    "CREATE TABLE IF NOT EXISTS meta (chiave TEXT PRIMARY KEY, valore TEXT NOT NULL)",
]


def query(sql, params=None, retries=4):
    body = json.dumps({"sql": sql, "params": params or []}).encode()
    for attempt in range(retries):
        req = urllib.request.Request(URL, data=body, method="POST", headers={
            "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.load(resp)
            if not data.get("success"):
                raise RuntimeError(str(data.get("errors")))
            return data
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            if exc.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"HTTP {exc.code}: {detail}")
        except (urllib.error.URLError, TimeoutError):
            if attempt < retries - 1:
                time.sleep(2 ** attempt)
                continue
            raise


def main():
    if not (TOKEN and ACCOUNT and DB):
        print("[d1] secret Cloudflare non impostati: sincronizzazione saltata")
        return
    if not JOBS_FILE.exists():
        print("[d1] docs/jobs.json non trovato: sincronizzazione saltata")
        return
    doc = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
    jobs = doc["jobs"]
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    for sql in SCHEMA:
        query(sql)
    sql = ("INSERT INTO annunci (k, azienda, titolo, paesi, power_bi, ral, livello, modalita, aggiornato_il, nuovo, scomparso, dati, sync) "
           "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(k) DO UPDATE SET azienda=excluded.azienda, titolo=excluded.titolo, "
           "paesi=excluded.paesi, power_bi=excluded.power_bi, ral=excluded.ral, livello=excluded.livello, modalita=excluded.modalita, "
           "aggiornato_il=excluded.aggiornato_il, nuovo=excluded.nuovo, scomparso=excluded.scomparso, dati=excluded.dati, sync=excluded.sync")
    done = 0
    for j in jobs:
        query(sql, [j["places"][0]["url"], j.get("company", ""), j.get("title", ""), ",".join(j.get("countries") or []),
                    1 if j.get("powerbi") else 0, j.get("ral") or "", j.get("level") or "", j.get("mode") or "",
                    j.get("updated") or "", 1 if j.get("isNew") else 0, 1 if j.get("gone") else 0,
                    json.dumps(j, ensure_ascii=False), stamp])
        done += 1
    for chiave, valore in (("aggiornato", doc.get("updated", "")), ("links", json.dumps(doc.get("links", []), ensure_ascii=False).replace("</", "<\\/"))):
        query("INSERT INTO meta (chiave, valore) VALUES (?, ?) ON CONFLICT(chiave) DO UPDATE SET valore = excluded.valore", [chiave, valore])
    removed = query("DELETE FROM annunci WHERE sync <> ?", [stamp])
    n = (removed.get("result") or [{}])[0].get("meta", {}).get("changes", "?")
    print(f"[d1] {done} annunci caricati, {n} rimossi (non piu' presenti)")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:   # la sincronizzazione non deve mai far fallire il run
        print(f"[d1] ERRORE: {exc}")
