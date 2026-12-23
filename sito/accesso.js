// L'accesso al sito con una sola password.
//
// La password sta nel segreto PASSWORD di Cloudflare. Chi la indovina riceve un cookie
// con un codice casuale, valido 90 giorni. Cambiando la password scadono tutti gli accessi.

const GIORNI = 90;
const COOKIE = "__Host-sessione";
// Quanti tentativi in 15 minuti: dallo stesso indirizzo e in totale.
const MASSIMO_PER_IP = 5;
const MASSIMO_TOTALE = 50;

const cookie = (valore, secondi) => `${COOKIE}=${valore}; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=${secondi}`;
const esadecimale = (dati) => [...new Uint8Array(dati)].map((b) => b.toString(16).padStart(2, "0")).join("");
const sha256 = (testo) => crypto.subtle.digest("SHA-256", new TextEncoder().encode(testo));

// L'impronta dipende anche dalla password: se cambia, i vecchi accessi non valgono piu'.
const impronta = async (codice, env) => esadecimale(await sha256(`${codice}:${env.PASSWORD}`));

function codiceNelCookie(richiesta) {
  const cookies = (richiesta.headers.get("Cookie") ?? "").split("; ");
  return cookies.find((c) => c.startsWith(`${COOKIE}=`))?.slice(COOKIE.length + 1);
}

export async function haAccesso(richiesta, env) {
  const codice = codiceNelCookie(richiesta);
  if (!codice || !env.PASSWORD) return false;
  const trovata = await env.DB.prepare("SELECT 1 FROM sessioni WHERE impronta = ? AND scade > CURRENT_TIMESTAMP")
    .bind(await impronta(codice, env)).first();
  return trovata !== null;
}

// Controlla la password. Restituisce il cookie da consegnare, oppure il motivo del rifiuto.
export async function accedi(richiesta, env) {
  if (!env.PASSWORD) return { errore: "La password del sito non e' ancora impostata.", codice: 503 };

  // Il tentativo si registra prima del controllo, cosi' non si aggira provando in parallelo.
  const ip = richiesta.headers.get("CF-Connecting-IP") ?? "locale";
  const [, , conta] = await env.DB.batch([
    env.DB.prepare("DELETE FROM tentativi WHERE data < datetime('now', '-15 minutes')"),
    env.DB.prepare("INSERT INTO tentativi (ip) VALUES (?)").bind(ip),
    env.DB.prepare("SELECT COUNT(*) AS totale, SUM(ip = ?) AS suoi FROM tentativi").bind(ip),
  ]);
  const { totale, suoi } = conta.results[0];
  if (suoi > MASSIMO_PER_IP || totale > MASSIMO_TOTALE) {
    return { errore: "Troppi tentativi. Riprova tra 15 minuti.", codice: 429 };
  }

  const dati = await richiesta.formData().catch(() => null);
  const scritta = String(dati?.get("password") ?? "");
  // Confronto a tempo costante: la durata non rivela quanto ci si e' avvicinati.
  const giusta = crypto.subtle.timingSafeEqual(await sha256(scritta), await sha256(env.PASSWORD));
  if (!giusta) return { errore: "Password sbagliata.", codice: 401 };

  const codice = esadecimale(crypto.getRandomValues(new Uint8Array(32)));
  await env.DB.batch([
    env.DB.prepare("DELETE FROM sessioni WHERE scade <= CURRENT_TIMESTAMP"),
    env.DB.prepare("DELETE FROM tentativi WHERE ip = ?").bind(ip),
    env.DB.prepare("INSERT INTO sessioni (impronta, scade) VALUES (?, datetime('now', ?))")
      .bind(await impronta(codice, env), `+${GIORNI} days`),
  ]);
  return { cookie: cookie(codice, GIORNI * 86_400) };
}

export async function esci(richiesta, env) {
  const codice = codiceNelCookie(richiesta);
  if (codice) await env.DB.prepare("DELETE FROM sessioni WHERE impronta = ?").bind(await impronta(codice, env)).run();
  return { cookie: cookie("", 0) };
}
