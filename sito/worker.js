// Sito e API di radar-bi: pagine protette da password, annunci e candidature su D1.
import { haAccesso, accedi, esci } from "./accesso.js";
import paginaAccesso from "./pagine/accesso.html";
import html from "./pagine/index.html";
import css from "./pagine/stile.css";
import app from "./pagine/app.txt";   // JavaScript per il browser: .txt evita che venga eseguito nel Worker

const PAGINE = {
  "/": [html, "text/html"],
  "/stile.css": [css, "text/css"],
  "/app.js": [app, "text/javascript"],
};

const INTESTAZIONI = {
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "same-origin",
  // Script solo dal sito; stile inline ammesso (la pagina colora gli stati con style=""); immagini: bandiere e logo delle aziende.
  "Content-Security-Policy":
    "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; " +
    "img-src 'self' data: https://flagcdn.com https://www.google.com https://*.gstatic.com; " +
    "form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
};

const MASSIMO_CORPO = 2_000_000;   // byte accettati in un invio di candidature
const MASSIMO_VOCI = 3000;

class Errore extends Error {
  constructor(messaggio, codice = 400) { super(messaggio); this.codice = codice; }
}

const json = (dati, codice = 200) => Response.json(dati, { status: codice, headers: INTESTAZIONI });
const jsonGrezzo = (testo) => new Response(testo, { headers: { ...INTESTAZIONI, "Content-Type": "application/json; charset=utf-8" } });
const pagina = (testo, tipo = "text/html", codice = 200) =>
  new Response(testo, { status: codice, headers: { ...INTESTAZIONI, "Content-Type": `${tipo}; charset=utf-8` } });
const vaiAllInizio = (cookie) =>
  new Response(null, { status: 303, headers: { ...INTESTAZIONI, Location: "/", "Set-Cookie": cookie } });

// Annunci e valori della pagina. Il JSON salvato in D1 si incolla senza rileggerlo (il piano gratuito ha 10 ms di CPU).
async function datiPagina(env) {
  const [annunci, meta] = await env.DB.batch([
    env.DB.prepare("SELECT dati FROM annunci ORDER BY power_bi DESC, aggiornato_il DESC, rowid"),
    env.DB.prepare("SELECT chiave, valore FROM meta"),
  ]);
  const m = Object.fromEntries(meta.results.map((r) => [r.chiave, r.valore]));
  return `{"updated":${JSON.stringify(m.aggiornato ?? "")},"links":${m.links ?? "[]"},"jobs":[${annunci.results.map((r) => r.dati).join(",")}]}`;
}

async function leggiStato(env) {
  const { results } = await env.DB.prepare("SELECT k, dati FROM stato").all();
  return `{${results.map((r) => `${JSON.stringify(r.k)}:${r.dati}`).join(",")}}`;
}

// Salva le candidature ricevute; per ogni annuncio vince la modifica piu' recente (campo t).
async function scriviStato(richiesta, env) {
  const testo = await richiesta.text();
  if (testo.length > MASSIMO_CORPO) throw new Errore("Troppi dati", 413);
  let voci;
  try { voci = JSON.parse(testo); } catch { throw new Errore("JSON non valido"); }
  const chiavi = Object.keys(voci ?? {});
  if (!voci || typeof voci !== "object" || Array.isArray(voci) || chiavi.length > MASSIMO_VOCI) throw new Errore("Formato non valido");
  for (const k of chiavi) {
    const v = voci[k];
    if (k.length > 1000 || !v || typeof v !== "object" || Array.isArray(v) || !Number.isFinite(v.t ?? 0)) throw new Errore("Voce non valida");
  }
  if (chiavi.length) {
    // Una sola istruzione: il piano gratuito concede 50 query per richiesta.
    await env.DB.prepare(
      "INSERT INTO stato (k, dati, t) SELECT key, value, COALESCE(json_extract(value, '$.t'), 0) FROM json_each(?) WHERE true " +
      "ON CONFLICT(k) DO UPDATE SET dati = excluded.dati, t = excluded.t WHERE excluded.t > stato.t",
    ).bind(testo).run();
  }
  return json({ ok: true, voci: chiavi.length });
}

async function rispondi(richiesta, env) {
  const url = new URL(richiesta.url);
  const azione = `${richiesta.method} ${url.pathname}`;

  // Gli invii sono accettati solo dalle pagine di questo sito.
  if (richiesta.method === "POST" && richiesta.headers.get("Origin") !== url.origin) throw new Errore("Richiesta non consentita", 403);

  if (azione === "POST /accedi") {
    const esito = await accedi(richiesta, env);
    return esito.cookie ? vaiAllInizio(esito.cookie) : pagina(paginaAccesso.replace("<!--errore-->", esito.errore), "text/html", esito.codice);
  }
  // Senza accesso si vedono solo la pagina della password e il suo aspetto.
  if (azione !== "GET /stile.css" && !(await haAccesso(richiesta, env))) {
    if (azione === "GET /") return pagina(paginaAccesso);
    throw new Errore("Accesso scaduto. Ricarica la pagina.", 401);
  }
  if (azione === "POST /esci") return vaiAllInizio((await esci(richiesta, env)).cookie);

  if (richiesta.method === "GET" && Object.hasOwn(PAGINE, url.pathname)) return pagina(...PAGINE[url.pathname]);

  // Le API. Sempre valori passati con bind(), mai incollati nel testo SQL.
  if (azione === "GET /api/dati") return jsonGrezzo(await datiPagina(env));
  if (azione === "GET /api/stato") return jsonGrezzo(await leggiStato(env));
  if (azione === "POST /api/stato") return scriviStato(richiesta, env);
  throw new Errore("Pagina non trovata", 404);
}

export default {
  async fetch(richiesta, env) {
    try {
      return await rispondi(richiesta, env);
    } catch (errore) {
      if (errore instanceof Errore) return json({ errore: errore.message }, errore.codice);
      console.error(errore);
      return json({ errore: "Qualcosa e' andato storto. Riprova tra poco." }, 500);
    }
  },
};
