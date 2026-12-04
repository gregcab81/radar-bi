#!/usr/bin/env python3
"""
Raccoglie annunci Business Intelligence full remote da feed ATS pubblici
(Greenhouse, Lever, Ashby) di grandi aziende e genera un sito statico in docs/.

Solo libreria standard: nessuna dipendenza da installare.
Uso:  python build_site.py
"""
import datetime
import concurrent.futures
import html
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = ROOT / "docs"
OUT_HTML = OUT_DIR / "index.html"
SEEN_FILE = OUT_DIR / "seen.json"
CACHE_FILE = OUT_DIR / "pbi_cache.json"
REPORT_FILE = OUT_DIR / "ultimo_run.json"
ERRORS = {}          # azienda -> messaggio di errore del feed
DETAIL_ERRORS = []   # errori nella lettura del corpo degli annunci

# ---------------------------------------------------------------------------
# Aziende target. "token" = slug del board pubblico dell'ATS:
#   greenhouse -> boards.greenhouse.io/<token>
#   lever      -> jobs.lever.co/<token>
#   ashby      -> jobs.ashbyhq.com/<token>
# token None = azienda senza feed noto (usa solo il link di ricerca carriere).
# I token vanno verificati aprendo la pagina carriere dell'azienda:
# l'URL del board rivela ATS e slug.
# ---------------------------------------------------------------------------
COMPANIES = [
    # --- Feed leggibili (token valorizzato) ---
    # Workday: token = tenant; host e site dall'URL dell'annuncio. remote_required=False
    # perche' la localita' Workday non dice quasi mai "remote".
    {"name": "LEGO", "country": "DK", "ats": "workday", "token": "lego",
     "host": "lego.wd103.myworkdayjobs.com", "site": "LEGO_External", "remote_required": False},
    {"name": "Mondelez", "country": "IT", "ats": "workday", "token": "mdlz",
     "host": "wd3.myworkdaysite.com", "site": "External",
     "job_base": "https://wd3.myworkdaysite.com/recruiting/mdlz/External", "remote_required": False},
    {"name": "Mars", "country": "IT", "ats": "workday", "token": "mars",
     "host": "mars.wd3.myworkdayjobs.com", "site": "External", "remote_required": False},
    {"name": "AbbVie", "country": "IT", "ats": "smartrecruiters", "token": "abbvie", "remote_required": False},
    {"name": "Kiabi", "country": "FR", "ats": "smartrecruiters", "token": "kiabi", "remote_required": False},
    {"name": "Accor", "country": "FR", "ats": "smartrecruiters", "token": "accor", "remote_required": False},
    {"name": "Scalapay", "country": "IT", "ats": "greenhouse", "token": "scalapaysrl", "remote_required": False},
    {"name": "Deliveroo", "country": "UK", "ats": "greenhouse", "token": "deliveroo", "remote_required": False},
    {"name": "Satispay", "country": "IT", "ats": "ashby", "token": "satispay", "remote_required": False},
    {"name": "Qonto", "country": "FR", "ats": "ashby", "token": "qonto", "remote_required": False},
    {"name": "Docebo", "country": "IT", "ats": "ashby", "token": "docebo", "remote_required": False},
    {"name": "Serenis", "country": "IT", "ats": "ashby", "token": "serenis", "remote_required": False},
    {"name": "Alpinestars", "country": "IT", "ats": "lever", "token": "alpinestars", "remote_required": False},
    # --- Solo link di ricerca (nessun feed pubblico semplice) ---
    {"name": "Campari", "country": "IT", "ats": "phenom", "token": None},
    {"name": "Heineken", "country": "NL", "ats": "successfactors", "token": None},
    {"name": "Carlsberg", "country": "DK", "ats": "successfactors", "token": None},
    {"name": "Nestlé", "country": "CH", "ats": "successfactors", "token": None},
    {"name": "Barilla", "country": "IT", "ats": "successfactors", "token": None},
    {"name": "Peroni (Asahi)", "country": "IT", "ats": "successfactors", "token": None},
    {"name": "Coca-Cola HBC", "country": "CH", "ats": "altro", "token": None},
    {"name": "Unilever", "country": "UK", "ats": "talentbrew", "token": None},
    {"name": "Danone", "country": "FR", "ats": "icims", "token": None},
    {"name": "Kraft Heinz", "country": "US", "ats": "eightfold", "token": None},
    {"name": "Lactalis Italia", "country": "IT", "ats": "altro", "token": None},
    {"name": "Ferrero", "country": "IT", "ats": "altro", "token": None},
    {"name": "Autogrill / Avolta", "country": "IT", "ats": "altro", "token": None},
]

# Titoli BI / analytics / data / insights (solo titolo annuncio).
TITLE_RE = re.compile(
    r"(business intelligence|\bBI\b|power ?bi|analytics|insights|"
    r"data (engineer|analyst|architect|platform|governance|product)"
    r"|reporting|head of data|data & ai|data and ai)",
    re.IGNORECASE,
)
# Esclude consulenza, stage, freelance.
EXCLUDE_RE = re.compile(
    r"(consult|consulenza|advisory|freelance|contractor|intern\b|stage\b|tirocin|working student|werkstudent)",
    re.IGNORECASE,
)
# Power BI e varianti, cercato nel corpo dell'annuncio (non DAX: e' anche un indice di borsa).
PBI_RE = re.compile(r"(power[\s\-_]?bi|powerbi|\bpbi\b|\bpbix\b)", re.IGNORECASE)
# Indicatori di remote (localita' / flag ATS).
REMOTE_RE = re.compile(
    r"(remote|remoto|anywhere|work from home|home.?office|smart.?working|from home)",
    re.IGNORECASE,
)
# Paese dedotto dalla localita' dell'annuncio (euristica: nomi di paesi e alcune citta').
COUNTRY_HINTS = [
    ("IT", r"italy|italia|milan|milano|roma\b|rome\b|torino|turin|bologna|assago|rozzano|bergamo|varese|monza|brescia|verona|padova|napoli|firenze"),
    ("CH", r"switzerland|svizzera|schweiz|suisse|zurich|zürich|lugano|vevey|geneva|ginevra|basel"),
    ("DK", r"denmark|danmark|billund|copenhagen|k.benhavn|aarhus"),
    ("DE", r"germany|deutschland|berlin|munich|m.nchen|hamburg|frankfurt"),
    ("FR", r"france|paris|lyon|marseille"),
    ("ES", r"spain|espa.a|madrid|barcelona"),
    ("NL", r"netherlands|nederland|amsterdam|rotterdam"),
    ("BE", r"belgium|belgi|brussels"),
    ("AT", r"austria|vienna|wien"),
    ("PL", r"poland|polska|warsaw|krak"),
    ("PT", r"portugal|lisbon|porto\b"),
    ("IE", r"ireland|dublin"),
    ("UK", r"united kingdom|\buk\b|england|london|manchester"),
    ("US", r"united states|\busa\b|\bu\.s\.|america"),
]


def guess_country(location, fallback=""):
    for code, pat in COUNTRY_HINTS:
        if re.search(pat, location or "", re.IGNORECASE):
            return code
    return fallback


def strip_html(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


RETRY_STATUS = (429, 503)   # rate limit / servizio momentaneamente non disponibile
MAX_ATTEMPTS = 5            # tentativi totali per richiesta
BACKOFF_SECONDS = 10        # attesa iniziale; raddoppia a ogni tentativo (10, 20, 40, 80s)
WORKDAY_PAUSE = 1.5         # pausa tra due pagine Workday consecutive


def open_with_retry(req):
    """Apre la richiesta con retry su 429/503: rispetta Retry-After, altrimenti backoff esponenziale."""
    delay = BACKOFF_SECONDS
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return urllib.request.urlopen(req, timeout=25)
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS or attempt == MAX_ATTEMPTS:
                raise
            wait = delay
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after and retry_after.isdigit():
                wait = max(wait, int(retry_after))
            print(f"[retry] {req.full_url}: HTTP {exc.code}, nuovo tentativo tra {wait}s "
                  f"({attempt}/{MAX_ATTEMPTS - 1})", file=sys.stderr)
            time.sleep(wait)
            delay *= 2


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bi-job-board/1.0"})
    with open_with_retry(req) as resp:
        return json.load(resp)


def norm(company, title, location, url, updated, remote, req_id=None, text="", detail_url=None, ats_id=None):
    return {
        "company": company["name"],
        "country": "",
        "title": (title or "").strip(),
        "location": (location or "").strip(),
        "url": url,
        "updated": updated or "",
        "remote": bool(remote),
        "remote_required": company.get("remote_required", True),
        "req_id": req_id,          # id della requisition, se il feed lo da (serve a raggruppare)
        "text": text or "",        # corpo dell'annuncio, se gia' nel feed
        "detail_url": detail_url,  # URL del dettaglio, se il corpo va letto a parte
        "ats_id": ats_id,
        "ats": company["ats"],
    }


def fetch_company(company):
    """Restituisce la lista di annunci normalizzati di una singola azienda."""
    token = company["token"]
    try:
        if company["ats"] == "greenhouse":
            data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true")
            out = []
            for j in data.get("jobs", []):
                loc = (j.get("location") or {}).get("name") or ""
                out.append(norm(company, j.get("title"), loc, j.get("absolute_url"),
                                (j.get("updated_at") or "")[:10], REMOTE_RE.search(loc),
                                req_id=j.get("requisition_id"), text=strip_html(j.get("content")),
                                ats_id=j.get("id")))
            return out

        if company["ats"] == "lever":
            data = get_json(f"https://api.lever.co/v0/postings/{token}?mode=json")
            out = []
            for j in data:
                cats = j.get("categories") or {}
                loc = cats.get("location") or ""
                created = j.get("createdAt")
                day = ""
                if created:
                    day = datetime.datetime.fromtimestamp(created / 1000, datetime.timezone.utc).date().isoformat()
                remote = j.get("workplaceType") == "remote" or REMOTE_RE.search(loc)
                body = (j.get("descriptionPlain") or "") + " " + " ".join(
                    (l.get("text") or "") + " " + strip_html(l.get("content")) for l in j.get("lists", []))
                out.append(norm(company, j.get("text"), loc, j.get("hostedUrl"), day, remote,
                                text=body, ats_id=j.get("id")))
            return out

        if company["ats"] == "ashby":
            data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
            out = []
            for j in data.get("jobs", []):
                loc = j.get("location") or ""
                remote = j.get("isRemote") or REMOTE_RE.search(loc)
                body = j.get("descriptionPlain") or strip_html(j.get("descriptionHtml"))
                out.append(norm(company, j.get("title"), loc, j.get("jobUrl"),
                                (j.get("publishedAt") or "")[:10], remote, text=body, ats_id=j.get("id")))
            return out

        if company["ats"] == "workday":
            # Endpoint CXS dei siti Workday: ricerca per parola chiave, paginazione a 20.
            host, site = company["host"], company["site"]
            api = f"https://{host}/wday/cxs/{token}/{site}"
            out = []
            for query in ("business intelligence", "power bi", "analytics", "insights"):
                offset = 0
                while offset < 200:
                    payload = json.dumps({"appliedFacets": {}, "limit": 20,
                                          "offset": offset, "searchText": query}).encode()
                    req = urllib.request.Request(api + "/jobs", data=payload, headers={
                        "Content-Type": "application/json", "Accept": "application/json",
                        "User-Agent": "bi-job-board/1.0"})
                    with open_with_retry(req) as resp:
                        data = json.load(resp)
                    time.sleep(WORKDAY_PAUSE)  # pausa tra le pagine, per non farsi limitare da Workday
                    postings = data.get("jobPostings", [])
                    for j in postings:
                        loc = j.get("locationsText") or ""
                        path = j.get("externalPath", "")
                        url = company.get("job_base", f"https://{host}/{site}") + path
                        # l'ultimo pezzo del percorso dopo "_" e' l'id della requisition (uguale tra sedi)
                        req_id = path.rsplit("_", 1)[-1] if "_" in path else None
                        out.append(norm(company, j.get("title"), loc, url, "", REMOTE_RE.search(loc),
                                        req_id=req_id, detail_url=api + path))
                    offset += 20
                    if not postings or offset >= (data.get("total") or 0):
                        break
            return out

        if company["ats"] == "smartrecruiters":
            out = []
            for query in ("business intelligence", "power bi", "analytics", "insights"):
                offset = 0
                while offset < 200:
                    data = get_json(f"https://api.smartrecruiters.com/v1/companies/{token}/postings"
                                    f"?q={urllib.parse.quote(query)}&limit=100&offset={offset}")
                    postings = data.get("content", [])
                    for j in postings:
                        loc = j.get("location") or {}
                        place = ", ".join(x for x in (loc.get("city"), (loc.get("country") or "").upper()) if x)
                        remote = loc.get("remote") or REMOTE_RE.search(place)
                        url = f"https://jobs.smartrecruiters.com/{token}/{j.get('id')}"
                        out.append(norm(company, j.get("name"), place, url,
                                        (j.get("releasedDate") or "")[:10], remote,
                                        req_id=j.get("refNumber"),
                                        detail_url=f"https://api.smartrecruiters.com/v1/companies/{token}/postings/{j.get('id')}"))
                    offset += 100
                    if not postings or offset >= (data.get("totalFound") or 0):
                        break
            return out

        print(f"[skip] {company['name']}: ATS '{company['ats']}' non supportato", file=sys.stderr)
        return []
    except Exception as exc:  # un'azienda in errore non blocca le altre
        print(f"[skip] {company['name']}: {exc}", file=sys.stderr)
        ERRORS[company["name"]] = str(exc)
        return []


def fetch_text(job):
    """Legge il corpo dell'annuncio quando il feed non lo include (Workday, SmartRecruiters)."""
    if job["text"] or not job["detail_url"]:
        return job["text"]
    try:
        data = get_json(job["detail_url"])
        if job["ats"] == "workday":
            return strip_html((data.get("jobPostingInfo") or {}).get("jobDescription"))
        if job["ats"] == "smartrecruiters":
            sections = ((data.get("jobAd") or {}).get("sections") or {}).values()
            return strip_html(" ".join((s or {}).get("text", "") for s in sections))
    except Exception as exc:
        print(f"[detail] {job['company']} {job['title']}: {exc}", file=sys.stderr)
        DETAIL_ERRORS.append(f"{job['company']}: {exc}")
    return ""


def is_bi(job):
    title_ok = bool(TITLE_RE.search(job["title"])) and not EXCLUDE_RE.search(job["title"])
    return title_ok and (job["remote"] or not job["remote_required"])


def group_jobs(jobs):
    """Unisce gli annunci identici con piu' sedi: chiave = requisition id, se c'e', altrimenti azienda + titolo."""
    groups = {}
    for j in jobs:
        if not j["url"]:
            continue
        key = (j["company"], j["req_id"] or j["title"].lower())
        g = groups.get(key)
        place = {"loc": j["location"], "url": j["url"], "country": guess_country(j["location"])}
        if g is None:
            j = dict(j)
            j["places"] = [place]
            groups[key] = j
        elif all(p["url"] != j["url"] for p in g["places"]):
            g["places"].append(place)
            g["updated"] = max(g["updated"], j["updated"])
    for g in groups.values():
        g["countries"] = sorted({p["country"] for p in g["places"] if p["country"]})
    return list(groups.values())


def career_search_links():
    return [{"name": c["name"],
             "url": "https://www.google.com/search?q=" + urllib.parse.quote(f"{c['name']} business intelligence careers")}
            for c in COMPANIES if not c["token"]]


HTML_TEMPLATE = r"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radar BI - ruoli Business Intelligence nelle grandi aziende</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d1d1f}
header{background:#1d3557;color:#fff;padding:20px 24px}
header h1{margin:0;font-size:20px}
header p{margin:4px 0 0;opacity:.8;font-size:13px}
main{max-width:980px;margin:0 auto;padding:20px}
.bar{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px;align-items:center}
input,select{padding:8px 10px;border:1px solid #ccd;border-radius:6px;font-size:14px}
input[type=text]{flex:1;min-width:220px}
label{font-size:14px}
.card{background:#fff;border-radius:8px;padding:12px 14px;margin-bottom:8px;box-shadow:0 1px 2px rgba(0,0,0,.05)}
.card a{color:#1d3557;font-weight:600;text-decoration:none}
.meta{font-size:13px;color:#555;margin-top:3px}
.star{color:#e0a100;margin-right:4px}
.tag{font-size:11px;background:#e7f1ea;color:#1b5e20;padding:2px 6px;border-radius:4px;margin-left:6px}
.new{background:#fff3cd;color:#7a5b00}
.places{font-size:13px;margin-top:4px}
.places a{font-weight:400;margin-right:10px}
details{margin-top:24px;background:#fff;padding:12px 14px;border-radius:8px}
details a{display:block;padding:3px 0;color:#1d3557}
.empty{color:#777;padding:20px;text-align:center}
</style></head><body>
<header><h1>Radar BI - ruoli Business Intelligence nelle grandi aziende</h1><p>Aggiornato: __UPDATED__ (UTC) - __COUNT__ annunci - &#9733; = Power BI citato nell'annuncio</p></header>
<main>
<div class="bar">
  <input type="text" id="q" placeholder="Filtra per titolo, azienda, localita...">
  <select id="c"><option value="">Tutti i paesi</option></select>
  <label><input type="checkbox" id="p"> Solo Power BI &#9733;</label>
</div>
<div id="list"></div>
<details><summary>Aziende senza feed automatico: cerca sul loro sito carriere</summary><div id="links"></div></details>
</main>
<script>
const JOBS = __DATA__;
const LINKS = __LINKS__;
const q = document.getElementById("q"), c = document.getElementById("c"), p = document.getElementById("p"), list = document.getElementById("list");
[...new Set(JOBS.flatMap(j => j.countries))].sort().forEach(x => c.add(new Option(x, x)));
function esc(s){return String(s == null ? "" : s).replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));}
function render(){
  const t = q.value.toLowerCase(), k = c.value;
  const rows = JOBS.filter(j => (!k || j.countries.includes(k)) && (!p.checked || j.powerbi) &&
    (!t || [j.title, j.company, j.places.map(x => x.loc).join(" ")].join(" ").toLowerCase().includes(t)));
  list.innerHTML = rows.length ? rows.map(j => {
    const first = j.places[0];
    const places = j.places.length > 1
      ? '<div class="places">' + j.places.map(x => '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.loc || 'sede n.d.') + '</a>').join("") + '</div>'
      : "";
    return '<div class="card">' + (j.powerbi ? '<span class="star" title="Power BI citato">&#9733;</span>' : '') +
      '<a href="' + esc(first.url) + '" target="_blank" rel="noopener">' + esc(j.title) + '</a>' +
      j.countries.map(x => '<span class="tag">' + esc(x) + '</span>').join("") +
      (j.isNew ? '<span class="tag new">nuovo</span>' : '') +
      '<div class="meta">' + esc(j.company) + ' - ' +
      esc(j.places.length > 1 ? j.places.length + ' sedi' : (first.loc || 'località non indicata')) +
      ' - ' + esc(j.updated) + '</div>' + places + '</div>';
  }).join("") : '<div class="empty">Nessun annuncio con questi filtri.</div>';
}
q.oninput = render; c.onchange = render; p.onchange = render; render();
document.getElementById("links").innerHTML = LINKS.map(l =>
  '<a href="' + esc(l.url) + '" target="_blank" rel="noopener">' + esc(l.name) + ' - ricerca carriere</a>').join("");
</script></body></html>
"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()
    cache = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}

    active = [c for c in COMPANIES if c["token"]]
    # Workday si scarica una azienda alla volta: il suo limite di richieste e' il piu' stretto.
    workday = [c for c in active if c["ats"] == "workday"]
    others = [c for c in active if c["ats"] != "workday"]
    raw = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(fetch_company, others):
            raw.extend(res)
    for c in workday:
        raw.extend(fetch_company(c))

    if "--debug" in sys.argv:
        print(f"[debug] annunci grezzi ricevuti: {len(raw)}", file=sys.stderr)
        for j in raw[:60]:
            print(f"[debug] {j['company']} | {j['title']} | {j['location']} | req={j['req_id']}", file=sys.stderr)

    raw_count = {}
    for j in raw:
        raw_count[j["company"]] = raw_count.get(j["company"], 0) + 1
    jobs = group_jobs([j for j in raw if is_bi(j)])

    # Power BI nel corpo: solo sugli annunci che hanno passato il filtro sul titolo.
    def check(job):
        key = job["places"][0]["url"]
        if key in cache:
            return key, cache[key]
        text = job["title"] + " " + fetch_text(job)
        return key, bool(PBI_RE.search(text))

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for job, (key, flag) in zip(jobs, pool.map(check, jobs)):
            job["powerbi"] = flag
            cache[key] = flag

    for j in jobs:
        j["isNew"] = j["places"][0]["url"] not in seen
        for k in ("text", "detail_url", "ats_id", "remote", "remote_required", "url", "location", "country", "ats", "req_id"):
            j.pop(k, None)
    jobs.sort(key=lambda j: j["updated"], reverse=True)
    jobs.sort(key=lambda j: not j["powerbi"])

    SEEN_FILE.write_text(json.dumps(sorted(j["places"][0]["url"] for j in jobs), ensure_ascii=False, indent=0))
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False))

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
    kept = {}
    for j in jobs:
        kept[j["company"]] = kept.get(j["company"], 0) + 1
    report = {
        "eseguito_utc": now,
        "annunci_totali": len(jobs),
        "annunci_con_power_bi": sum(j["powerbi"] for j in jobs),
        "per_azienda": {c["name"]: {"grezzi": raw_count.get(c["name"], 0), "dopo_filtro": kept.get(c["name"], 0)}
                        for c in active},
        "errori_feed": ERRORS,
        "errori_dettaglio": DETAIL_ERRORS[:20],
        "errori_dettaglio_totali": len(DETAIL_ERRORS),
    }
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    data_js = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    links_js = json.dumps(career_search_links(), ensure_ascii=False).replace("</", "<\\/")
    page = (HTML_TEMPLATE
            .replace("__DATA__", data_js)
            .replace("__LINKS__", links_js)
            .replace("__UPDATED__", now)
            .replace("__COUNT__", str(len(jobs))))
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"OK: {len(jobs)} annunci ({sum(j['powerbi'] for j in jobs)} con Power BI) -> {OUT_HTML}")
    if not active:
        print("Nota: nessun token ATS impostato in COMPANIES; compila 'token' per attivare i feed.")


if __name__ == "__main__":
    main()
