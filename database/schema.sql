-- Tabelle di radar-bi. Rieseguibile senza perdere dati (CREATE ... IF NOT EXISTS).

-- Annunci: caricati da cloudflare_sync.py a fine run; "dati" e' l'annuncio completo in JSON.
CREATE TABLE IF NOT EXISTS annunci (
  k TEXT PRIMARY KEY, azienda TEXT, titolo TEXT, paesi TEXT, power_bi INTEGER, ral TEXT, livello TEXT,
  modalita TEXT, aggiornato_il TEXT, nuovo INTEGER, scomparso INTEGER, dati TEXT, sync TEXT
);

-- Valori singoli: "links" (aziende senza feed) e "aggiornato" (data dell'ultimo run).
CREATE TABLE IF NOT EXISTS meta (
  chiave TEXT PRIMARY KEY,
  valore TEXT NOT NULL
);

-- Candidature: una riga per annuncio seguito; "dati" e' la voce JSON della pagina, "t" l'istante dell'ultima modifica (ms).
CREATE TABLE IF NOT EXISTS stato (
  k TEXT PRIMARY KEY,
  dati TEXT NOT NULL,
  t INTEGER NOT NULL DEFAULT 0
);

-- Tabella della prima versione (mai usata).
DROP TABLE IF EXISTS candidature;

-- Accessi al sito ancora validi. Del codice nel browser si salva solo l'impronta.
CREATE TABLE IF NOT EXISTS sessioni (
  impronta  TEXT PRIMARY KEY,
  scade     TEXT NOT NULL
);

-- Tentativi di accesso recenti, per fermare chi prova password a caso.
CREATE TABLE IF NOT EXISTS tentativi (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  ip    TEXT NOT NULL,
  data  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
