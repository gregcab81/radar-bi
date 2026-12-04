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
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = ROOT / "docs"
OUT_HTML = OUT_DIR / "index.html"
SEEN_FILE = OUT_DIR / "seen.json"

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

# Titoli BI / analytics / data (su titolo annuncio).
TITLE_RE = re.compile(
    r"(business intelligence|\bBI\b|power ?bi|analytics|data (engineer|analyst|architect|platform|governance|product)"
    r"|reporting|head of data|data & ai|data and ai|tableau|looker|databricks|fabric)",
    re.IGNORECASE,
)
# Esclude consulenza, stage, freelance.
EXCLUDE_RE = re.compile(
    r"(consult|consulenza|advisory|freelance|contractor|intern\b|stage\b|tirocin|working student|werkstudent)",
    re.IGNORECASE,
)
# Indicatori di remote (località / flag ATS).
REMOTE_RE = re.compile(
    r"(remote|remoto|anywhere|work from home|home.?office|smart.?working|from home)",
    re.IGNORECASE,
)


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bi-job-board/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.load(resp)


def norm(company, title, location, url, updated, remote):
    return {
        "company": company["name"],
        "country": company["country"],
        "title": (title or "").strip(),
        "location": (location or "").strip(),
        "url": url,
        "updated": updated or "",
        "remote": bool(remote),
        "remote_required": company.get("remote_required", True),
    }


def fetch_company(company):
    """Restituisce la lista di annunci normalizzati di una singola azienda."""
    token = company["token"]
    try:
        if company["ats"] == "greenhouse":
            data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs")
            out = []
            for j in data.get("jobs", []):
                loc = (j.get("location") or {}).get("name") or ""
                out.append(norm(company, j.get("title"), loc, j.get("absolute_url"),
                                (j.get("updated_at") or "")[:10], REMOTE_RE.search(loc)))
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
                out.append(norm(company, j.get("text"), loc, j.get("hostedUrl"), day, remote))
            return out

        if company["ats"] == "ashby":
            data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
            out = []
            for j in data.get("jobs", []):
                loc = j.get("location") or ""
                remote = j.get("isRemote") or REMOTE_RE.search(loc)
                out.append(norm(company, j.get("title"), loc, j.get("jobUrl"),
                                (j.get("publishedAt") or "")[:10], remote))
            return out

        if company["ats"] == "workday":
            # Endpoint CXS usato dai siti Workday: ricerca per parole chiave, paginazione a 20.
            host, site = company["host"], company["site"]
            base = f"https://{host}/wday/cxs/{token}/{site}/jobs"
            out = []
            for query in ("business intelligence", "power bi", "analytics"):
                offset = 0
                while offset < 200:
                    payload = json.dumps({"appliedFacets": {}, "limit": 20,
                                          "offset": offset, "searchText": query}).encode()
                    req = urllib.request.Request(base, data=payload, headers={
                        "Content-Type": "application/json", "Accept": "application/json",
                        "User-Agent": "bi-job-board/1.0"})
                    with urllib.request.urlopen(req, timeout=25) as resp:
                        data = json.load(resp)
                    postings = data.get("jobPostings", [])
                    for j in postings:
                        loc = j.get("locationsText") or ""
                        url = company.get("job_base", f"https://{host}/{site}") + j.get("externalPath", "")
                        out.append(norm(company, j.get("title"), loc, url, "", REMOTE_RE.search(loc)))
                    offset += 20
                    if not postings or offset >= (data.get("total") or 0):
                        break
            return out

        if company["ats"] == "smartrecruiters":
            out = []
            for query in ("business intelligence", "power bi", "analytics"):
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
                                        (j.get("releasedDate") or "")[:10], remote))
                    offset += 100
                    if not postings or offset >= (data.get("totalFound") or 0):
                        break
            return out

        print(f"[skip] {company['name']}: ATS '{company['ats']}' non supportato", file=sys.stderr)
        return []
    except Exception as exc:  # un'azienda in errore non blocca le altre
        print(f"[skip] {company['name']}: {exc}", file=sys.stderr)
        return []


def is_bi_remote(job):
    title_ok = bool(TITLE_RE.search(job["title"])) and not EXCLUDE_RE.search(job["title"])
    return title_ok and (job["remote"] or not job["remote_required"])


def career_search_links():
    links = []
    for c in COMPANIES:
        q = f"{c['name']} Business Intelligence remote jobs careers"
        links.append({"name": c["name"],
                      "url": "https://www.google.com/search?q=" + urllib.parse.quote(q)})
    return links


HTML_TEMPLATE = r"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>BI full remote - grandi aziende</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#f6f7f9;color:#1d1d1f}
header{background:#1d3557;color:#fff;padding:20px 24px}
header h1{margin:0;font-size:20px}
header p{margin:4px 0 0;opacity:.8;font-size:13px}
main{max-width:980px;margin:0 auto;padding:20px}
.bar{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
input,select{padding:8px 10px;border:1px solid #ccd;border-radius:6px;font-size:14px}
input{flex:1;min-width:220px}
.card{background:#fff;border-radius:8px;padding:12px 14px;margin-bottom:8px;box-shadow:0 1px 2px rgba(0,0,0,.05)}
.card a{color:#1d3557;font-weight:600;text-decoration:none}
.meta{font-size:13px;color:#555;margin-top:3px}
.tag{font-size:11px;background:#e7f1ea;color:#1b5e20;padding:2px 6px;border-radius:4px;margin-left:6px}
.new{background:#fff3cd;color:#7a5b00}
details{margin-top:24px;background:#fff;padding:12px 14px;border-radius:8px}
details a{display:block;padding:3px 0;color:#1d3557}
.empty{color:#777;padding:20px;text-align:center}
</style></head><body>
<header><h1>BI - lavoro full remote in grandi aziende</h1><p>Aggiornato: __UPDATED__ (UTC) - __COUNT__ annunci</p></header>
<main>
<div class="bar">
  <input id="q" placeholder="Filtra per titolo, azienda, localita...">
  <select id="c"><option value="">Tutti i paesi</option></select>
</div>
<div id="list"></div>
<details><summary>Aziende senza feed automatico: cerca sul loro sito carriere</summary><div id="links"></div></details>
</main>
<script>
const JOBS = __DATA__;
const LINKS = __LINKS__;
const q = document.getElementById("q"), c = document.getElementById("c"), list = document.getElementById("list");
[...new Set(JOBS.map(j => j.country).filter(Boolean))].sort().forEach(x => c.add(new Option(x, x)));
function esc(s){return String(s == null ? "" : s).replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));}
function render(){
  const t = q.value.toLowerCase(), k = c.value;
  const rows = JOBS.filter(j => (!k || j.country === k) &&
    (!t || [j.title, j.company, j.location].join(" ").toLowerCase().includes(t)));
  list.innerHTML = rows.length ? rows.map(j =>
    '<div class="card"><a href="' + esc(j.url) + '" target="_blank" rel="noopener">' + esc(j.title) + '</a>' +
    '<span class="tag">' + esc(j.country) + '</span>' +
    (j.isNew ? '<span class="tag new">nuovo</span>' : '') +
    '<div class="meta">' + esc(j.company) + ' - ' + esc(j.location || 'località non indicata') + ' - ' + esc(j.updated) + '</div></div>'
  ).join("") : '<div class="empty">Nessun annuncio con questi filtri.</div>';
}
q.oninput = render; c.onchange = render; render();
document.getElementById("links").innerHTML = LINKS.map(l =>
  '<a href="' + esc(l.url) + '" target="_blank" rel="noopener">' + esc(l.name) + ' - ricerca carriere</a>').join("");
</script></body></html>
"""


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    seen = set(json.loads(SEEN_FILE.read_text())) if SEEN_FILE.exists() else set()

    active = [c for c in COMPANIES if c["token"]]
    raw = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for res in pool.map(fetch_company, active):
            raw.extend(res)

    if "--debug" in sys.argv:
        print(f"[debug] annunci grezzi ricevuti: {len(raw)}", file=sys.stderr)
        for j in raw[:60]:
            print(f"[debug] {j['company']} | {j['title']} | {j['location']} | remote={j['remote']}",
                  file=sys.stderr)
    jobs = [j for j in raw if is_bi_remote(j)]
    unique = {j["url"]: j for j in jobs if j["url"]}
    jobs = sorted(unique.values(), key=lambda j: j["updated"], reverse=True)
    for j in jobs:
        j["isNew"] = j["url"] not in seen

    SEEN_FILE.write_text(json.dumps(sorted(unique.keys()), ensure_ascii=False, indent=0))

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
    data_js = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    links_js = json.dumps(career_search_links(), ensure_ascii=False).replace("</", "<\\/")
    page = (HTML_TEMPLATE
            .replace("__DATA__", data_js)
            .replace("__LINKS__", links_js)
            .replace("__UPDATED__", now)
            .replace("__COUNT__", str(len(jobs))))
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"OK: {len(jobs)} annunci -> {OUT_HTML}")
    if not active:
        print("Nota: nessun token ATS impostato in COMPANIES; compila 'token' per attivare i feed.")


if __name__ == "__main__":
    main()
