#!/usr/bin/env python3
"""
Verifica dei siti carriere senza feed (SuccessFactors e simili). Solo lettura: non scrive nulla nel repo.
Per ogni azienda prova alcuni indirizzi, riconosce l'ATS dalla pagina, cerca la sitemap e gli annunci,
e controlla se una pagina di annuncio contiene i dati strutturati JobPosting (JSON-LD).
Solo libreria standard.

Uso:  python probe_careers.py
      EXTRA_URLS="Nome=https://sito;Altro=https://altro" python probe_careers.py   (indirizzi aggiuntivi)
Gli indirizzi di base sono tentativi: quelli non raggiungibili vengono segnalati e si passano a mano con EXTRA_URLS.
"""
import concurrent.futures
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0.0.0 Safari/537.36")
MAX_BYTES = 600_000

# Indirizzi di partenza (tentativi: il primo noto e' quello di Campari, visto in un link di annuncio).
SITES = {
    "Campari": ["https://careers.camparigroup.com", "https://people.camparigroup.com"],
    "Heineken": ["https://careers.theheinekencompany.com", "https://www.theheinekencompany.com/careers"],
    "Carlsberg": ["https://careers.carlsberggroup.com", "https://www.carlsberggroup.com/careers/"],
    "Nestlé": ["https://www.nestle.com/jobs", "https://jobs.nestle.com", "https://www.nestle.it/jobs"],
    "Barilla": ["https://www.barillagroup.com/en/careers", "https://careers.barillagroup.com"],
    "Peroni (Asahi)": ["https://www.birraperoni.it/lavora-con-noi", "https://careers.asahigroup-holdings.com"],
}

SIGNATURES = {
    "SuccessFactors": r"successfactors|jobs2web|sfcareer|/careersection/|career_ns=|rmk-map",
    "Phenom": r"phenompeople|phenom\.com|ph-widget|phApp|data-ph-id",
    "Workday": r"myworkdayjobs|myworkdaysite",
    "SmartRecruiters": r"smartrecruiters",
    "Greenhouse": r"greenhouse\.io",
    "iCIMS": r"icims\.com",
    "Taleo": r"taleo\.net",
    "Eightfold": r"eightfold\.ai",
    "Oracle Recruiting": r"oraclecloud\.com/hcmUI|candidateexperience",
    "Beamery/Avature": r"avature\.net|beamery",
}


def fetch(url, accept="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "en-US,en;q=0.9"})
    try:
        try:
            resp_cm = urllib.request.urlopen(req, timeout=20)
        except urllib.error.URLError as exc:
            import tlsfix
            if not tlsfix.is_chain_error(exc):
                raise
            resp_cm = tlsfix.urlopen_fixed(req, timeout=20)   # catena incompleta: intermedio da AIA, verifica attiva
        with resp_cm as resp:
            body = resp.read(MAX_BYTES).decode("utf-8", errors="replace")
            return {"status": resp.status, "url": resp.geturl(), "ctype": resp.headers.get("Content-Type", ""),
                    "server": resp.headers.get("Server", ""), "text": body}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "url": url, "error": f"HTTP {exc.code}", "text": ""}
    except Exception as exc:
        return {"status": None, "url": url, "error": f"{type(exc).__name__}: {exc}", "text": ""}


def detect(text, extra=""):
    blob = (text or "") + " " + extra
    return [name for name, pat in SIGNATURES.items() if re.search(pat, blob, re.IGNORECASE)]


def locs(xml):
    return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml or "")


def job_posting(html_text):
    """Cerca il JSON-LD con @type JobPosting; restituisce i campi presenti."""
    for m in re.finditer(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html_text or "", re.S | re.I):
        try:
            data = json.loads(m.group(1))
        except Exception:
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for it in items:
            if isinstance(it, dict) and "JobPosting" in str(it.get("@type")):
                loc = it.get("jobLocation")
                loc = loc[0] if isinstance(loc, list) and loc else loc
                addr = (loc or {}).get("address", {}) if isinstance(loc, dict) else {}
                return {"campi": sorted(k for k in it if not k.startswith("@")),
                        "titolo": it.get("title"), "data": it.get("datePosted"),
                        "paese": addr.get("addressCountry") if isinstance(addr, dict) else None,
                        "tipo_luogo": it.get("jobLocationType"), "ha_stipendio": "baseSalary" in it,
                        "lunghezza_descrizione": len(str(it.get("description") or ""))}
    return None


def probe_site(name, bases):
    out = {"azienda": name, "tentativi": [], "ats": [], "origine": None}
    origin = None
    for base in bases:
        r = fetch(base)
        out["tentativi"].append({"url": base, "status": r["status"], "finale": r["url"], "errore": r.get("error")})
        if r["status"] and r["status"] < 400 and not origin:
            parts = urllib.parse.urlsplit(r["url"])
            origin = f"{parts.scheme}://{parts.netloc}"
            out["ats"] = detect(r["text"], r["url"] + " " + r.get("server", ""))
            out["link_home"] = sorted(set(re.findall(r'href="([^"#]*(?:job|search|career|vacan|opening)[^"]*)"', r["text"])))[:12]
    if not origin:
        return out
    out["origine"] = origin
    robots = fetch(origin + "/robots.txt", accept="text/plain,*/*")
    out["robots_sitemap"] = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots["text"])[:6]
    prefix = urllib.parse.urlsplit(bases[0]).path.strip("/").split("/")[0] if bases else ""
    sm_candidates = [origin + "/sitemap.xml"] + ([f"{origin}/{prefix}/sitemap.xml"] if prefix else []) + out["robots_sitemap"][:2]
    # sitemap (anche indice di sitemap): si usa la prima che contiene indirizzi
    sm = {"status": None, "text": "", "error": "nessuna"}
    for cand in sm_candidates:
        sm = fetch(cand, accept="application/xml,text/xml,*/*")
        if locs(sm["text"]):
            out["sitemap_usata"] = cand
            break
    entry = {"status": sm["status"], "errore": sm.get("error")}
    urls = locs(sm["text"])
    if urls and all(u.endswith(".xml") or "sitemap" in u for u in urls[:5]):
        children = urls[:3]
        urls = []
        for ch in children:
            urls += locs(fetch(ch, accept="application/xml,text/xml,*/*")["text"])
        entry["indice_con_figli"] = children
    job_urls = [u for u in urls if re.search(r"/job/|/jobs?/|/vacancy|/position", u, re.I)]
    entry.update({"url_totali": len(urls), "url_annunci": len(job_urls), "esempi": job_urls[:3], "esempi_tutti": urls[:8]})
    out["sitemap"] = entry
    # pagina di ricerca e feed possibili
    sr = fetch(origin + "/search/?q=analytics")
    out["ricerca"] = {"status": sr["status"], "errore": sr.get("error"),
                      "link_annunci": len(re.findall(r'href="[^"]*/job/', sr["text"]))}
    feeds = {}
    for path in ("/services/rss/job/?locale=en_US&keywords=analytics", "/feed", "/jobs.rss", "/rss"):
        fr = fetch(origin + path, accept="application/rss+xml,application/xml,*/*")
        feeds[path] = {"status": fr["status"], "tipo": fr.get("ctype", "")[:40],
                       "item": len(re.findall(r"<item[ >]", fr["text"]))}
    out["feed"] = feeds
    # esempio di feed RSS (formato SuccessFactors/jobs2web) e prova di paginazione
    base_rss = origin + "/services/rss/job/?locale=en_US&keywords=analytics"
    rr = fetch(base_rss, accept="application/rss+xml,application/xml,*/*")
    items = re.findall(r"<item[ >].*?</item>", rr["text"], re.S)
    pages = {}
    for extra in ("&startrow=20", "&startrow=25", "&start=20", "&page=2"):
        r2 = fetch(base_rss + extra, accept="application/rss+xml,application/xml,*/*")
        its = re.findall(r"<item[ >].*?</item>", r2["text"], re.S)
        links = lambda xs: {m.group(1) for x in xs for m in [re.search(r"<link>\s*([^<\s]+)", x)] if m}
        pages[extra] = {"status": r2["status"], "item": len(its), "nuovi_rispetto_alla_prima": len(links(its) - links(items))}
    first = items[0] if items else ""
    no_desc = re.sub(r"<description>.*?</description>", "<description>...</description>", first, flags=re.S)
    out["rss_esempio"] = {"item_prima_pagina": len(items), "paginazione": pages,
                          "tag_item": sorted(set(re.findall(r"<([a-zA-Z:]+)[ >]", first))),
                          "primo_item_senza_descrizione": no_desc[:900]}
    # una pagina di annuncio: dati strutturati
    sample = (job_urls or re.findall(r'href="([^"]*/job/[^"]+)"', sr["text"]))[:1]
    if sample:
        jp = fetch(urllib.parse.urljoin(origin + "/", sample[0]))
        html_ = jp["text"]
        body = re.sub(r"\s+", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html_, flags=re.S | re.I))
        text_only = re.sub(r"<[^>]+>", " ", body)
        out["pagina_annuncio"] = {"url": jp["url"], "status": jp["status"], "errore": jp.get("error"),
                                  "jobposting": job_posting(html_),
                                  "title_tag": (re.search(r"<title>(.*?)</title>", html_, re.S) or [None, ""])[1].strip()[:200],
                                  "meta": re.findall(r'<meta[^>]+(?:property|name)="((?:og:|twitter:)?(?:title|description|locale)[^"]*)"[^>]*content="([^"]{0,200})"', html_)[:6],
                                  "itemprop": re.findall(r'itemprop="([^"]+)"(?:[^>]*content="([^"]{0,80})")?', html_)[:20],
                                  "classi_utili": sorted(set(re.findall(r'class="([^"]*(?:job|location|date|description)[^"]*)"', html_)))[:25],
                                  "testo_iniziale": re.sub(r"\s+", " ", text_only)[:1200]}
        out["ats"] = sorted(set(out["ats"]) | set(detect(jp["text"], jp["url"])))
    return out


def xml_info(text):
    """Se la risposta e' XML: tag piu' frequenti, inizio e primo record con i testi lunghi accorciati."""
    head = text.lstrip()[:200]
    if not head.startswith("<"):
        return None
    tags = {}
    for t in re.findall(r"<([A-Za-z][\w:.-]*)[ />]", text):
        tags[t] = tags.get(t, 0) + 1
    first_tag = "Job" if "Job" in tags else (max(tags, key=tags.get) if tags else "")
    rec = re.search(r"<%s[ >].*?</%s>" % (re.escape(first_tag), re.escape(first_tag)), text, re.S) if first_tag else None
    rec_txt = re.sub(r"<Job-Description>.*?</Job-Description>", "<Job-Description>...</Job-Description>", rec.group(0), flags=re.S) if rec else ""
    rec_txt = re.sub(r"(<!\[CDATA\[.{0,120}).*?(\]\]>)", r"\1...\2", rec_txt, flags=re.S)
    return {"inizio": head, "tag": {k: v for k, v in tags.items() if k[0].isupper() or k.startswith("filter")}, "primo_record": rec_txt[:2500]}


UA_BROWSER = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0.0.0 Safari/537.36")


def wd_facets(spec):
    """spec = 'wdfacets:host/tenant/sito': ricerca Workday vuota e elenco dei filtri (facets) con i valori del paese."""
    host, tenant, site = spec.split(":", 1)[1].split("/")
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    body = json.dumps({"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": "analytics"}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "Accept": "application/json",
                                                         "User-Agent": UA_BROWSER})
    try:
        data = json.loads(urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace"))
    except Exception as exc:
        return {"url": url, "errore": str(exc)}
    out = {}
    for f in data.get("facets") or []:
        for v in f.get("values") or []:
            if v.get("facetParameter") == "locationCountry":
                out["locationCountry"] = [(x.get("descriptor"), x.get("id")) for x in v.get("values") or []]
    return {"url": url, "totale": data.get("total"), "paesi": out}


def json_shape(obj, depth=0):
    """Struttura di un JSON: chiavi e un esempio breve per ogni valore; per le liste solo il primo elemento."""
    if depth > 4:
        return "..."
    if isinstance(obj, dict):
        return {k: json_shape(v, depth + 1) for k, v in list(obj.items())[:40]}
    if isinstance(obj, list):
        return [f"{len(obj)} elementi"] + ([json_shape(obj[0], depth + 1)] if obj else [])
    if isinstance(obj, str):
        return obj[:70]
    return obj


def api_call(spec):
    """'postjson:URL|CORPO' oppure 'json:URL': mostra la struttura della risposta JSON."""
    kind, rest = spec.split(":", 1)
    body = None
    if kind == "postjson":
        rest, raw = rest.split("|", 1)
        body = raw.encode()
    headers = {"User-Agent": UA_BROWSER, "Accept": "application/json, text/plain, */*"}
    if body:
        headers["Content-Type"] = "application/json"
    if "recruitmentplatform.com/fo/rest" in rest:   # Lumesse TalentLink: utente ospite pubblico del front-end (Bulgari)
        headers.update({"username": "PCAFK026203F3VBQB798N7V11:guest:FO", "password": "guest", "lumesse-language": "EN",
                        "Origin": "https://bulgari.recruitmentplatform.com", "Referer": "https://bulgari.recruitmentplatform.com/"})
    opener = urllib.request.urlopen
    if "taleo.net" in rest and body:  # Taleo vuole i cookie di sessione (pagina di ricerca) e le intestazioni da browser
        import http.cookiejar
        base = rest.split("/careersection/")[0]
        sec = re.search(r"section=([\w-]+)", rest)
        cj = http.cookiejar.CookieJar()
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
        csrf = ""
        try:
            pg = op.open(urllib.request.Request(f"{base}/careersection/{sec.group(1) if sec else '2'}/jobsearch.ftl?lang=en", headers={"User-Agent": UA_BROWSER}), timeout=30).read(400000).decode("utf-8", "replace")
            mm = re.search(r'name="csrftoken"\s+value="([^"]+)"|id="csrftoken"[^>]*value="([^"]+)"', pg)
            csrf = (mm.group(1) or mm.group(2)) if mm else ""
        except Exception:
            pass
        if csrf:
            headers["csrftoken"] = csrf
        headers.update({"tz": "GMT+01:00", "tzname": "Europe/Berlin", "X-Requested-With": "XMLHttpRequest", "Accept-Language": "en-US,en;q=0.9",
                        "Referer": f"{base}/careersection/{sec.group(1) if sec else '2'}/jobsearch.ftl?lang=en"})
        opener = op.open
        rest = rest.replace("&section=" + (sec.group(1) if sec else ""), "")
    try:
        resp = opener(urllib.request.Request(rest, data=body, headers=headers), timeout=30)
        txt = resp.read(3_000_000).decode("utf-8", "replace")
        try:
            return {"status": resp.status, "byte": len(txt), "forma": json_shape(json.loads(txt))}
        except ValueError:
            return {"status": resp.status, "byte": len(txt), "non_json": re.sub(r"\s+", " ", txt)[:600]}
    except urllib.error.HTTPError as exc:
        return {"errore": f"HTTP {exc.code}", "corpo": exc.read(600).decode("utf-8", "replace")}
    except Exception as exc:
        return {"errore": str(exc)}


def dump(url):
    if url.startswith(("json:", "postjson:")):
        return {"url": url, "status": 0, "finale": "", "errore": None, "tipo": "json", "byte": 0, "titolo": "",
                "link_annunci": [], "script": [], "indizi_api": [], "testo": json.dumps(api_call(url), ensure_ascii=False)[:9000],
                "contesto_solr": [], "paginazione": [], "xml": None, "cercato": [], "campi_json": []}
    if url.startswith("rawfind:"):
        u, kw = url[len("rawfind:"):].split("|", 1)
        txt = fetch(u, accept="text/html,*/*")["text"]
        i = txt.find(kw)
        snip = txt[max(0, i - 400):i + 2400] if i >= 0 else "(parola non trovata)"
        return {"url": url, "status": 0, "finale": "", "errore": None, "tipo": "raw", "byte": len(txt), "titolo": "",
                "link_annunci": [], "script": [], "indizi_api": [], "testo": snip,
                "contesto_solr": [], "paginazione": [], "xml": None, "cercato": [], "campi_json": []}
    if url.startswith("wdfacets:"):
        return {"url": url, "status": 0, "finale": "", "errore": None, "tipo": "json", "byte": 0, "titolo": "",
                "link_annunci": [], "script": [], "indizi_api": [], "testo": json.dumps(wd_facets(url), ensure_ascii=False)[:6000],
                "contesto_solr": [], "paginazione": [], "xml": None, "cercato": [], "campi_json": []}
    """Mostra com'e' fatta una pagina: titolo, collegamenti ad annunci, script e possibili indirizzi di API."""
    r = fetch(url, accept="text/html,application/json,*/*")
    text = r["text"]
    plain = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S | re.I)))
    hints = sorted(set(re.findall(r"""["'](/?[\w\-./]*(?:api|graphql|search|jobs?|vacanc|position)[\w\-./?=&%]*)["']""", text)))
    return {"url": url, "status": r["status"], "finale": r["url"], "errore": r.get("error"), "tipo": r.get("ctype"),
            "byte": len(text), "titolo": (re.search(r"<title>(.*?)</title>", text, re.S) or [None, ""])[1].strip()[:200],
            "link_annunci": sorted(set(re.findall(r'href="([^"]*(?:/job/|JobDetail|/jobs?/|requisition)[^"]*)"', text)))[:12],
            "script": sorted(set(re.findall(r'<script[^>]+src="([^"]+)"', text)))[:15],
            "indizi_api": hints[:30], "testo": plain[:1500],
            "contesto_solr": [re.sub(r"\s+", " ", x)[:500] for x in re.findall(r".{0,200}(?:solr|apiUrl|endpoint|baseUrl|ajaxurl).{0,300}", text, re.I | re.S)][:8],
            "paginazione": sorted(set(re.findall(r'href="([^"]*[?&]page=\d+[^"]*)"', text)))[:6],
            "xml": xml_info(text),
            "cercato": [re.sub(r"\s+", " ", x)[:500] for x in re.findall(r".{0,200}(?:ompensation|alary|retribuz|EUR ?\d).{0,300}", text, re.S)][:6],
            "refnum": sorted(set(re.findall(r'"refNum"\s*:\s*"([^"]+)"', text)))[:5],
            "campi_json": sorted(set(re.findall(r'"(\w*[Ff]ield\w*|\w*[Cc]ompensation\w*)"\s*:', text)))[:20]}


def main():
    dumps = [u.strip() for u in re.split(r"[;\n]+", os.environ.get("DUMP_URLS", "")) if u.strip()]
    if dumps:
        print("=== DUMP ===")
        for u in dumps:
            if u.startswith(("wdfacets:", "json:", "postjson:", "rawfind:")):
                time.sleep(2)
            d = dump(u)
            print(f"[dump] {u}: status={d['status']} byte={d['byte']} link_annunci={len(d['link_annunci'])} errore={d['errore']}")
            print(json.dumps(d, ensure_ascii=False, indent=1))
        if not os.environ.get("ONLY"):
            return
    sites = {k: list(v) for k, v in SITES.items()}
    only = [x.strip() for x in os.environ.get("ONLY", "").split(",") if x.strip()]
    if only:
        sites = {k: v for k, v in sites.items() if k in only}
    for item in re.split(r"[;\n]+", os.environ.get("EXTRA_URLS", "")):
        if "=" in item:
            name, url = item.split("=", 1)
            sites.setdefault(name.strip(), []).insert(0, url.strip())
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        def safe_probe(kv):
            try:
                return probe_site(*kv)
            except Exception as exc:  # un sito con risposta anomala non deve fermare gli altri
                return {"azienda": kv[0], "origine": "", "ats": [], "errore": f"{type(exc).__name__}: {exc}"}
        results = list(pool.map(safe_probe, sites.items()))
    print("=== RIEPILOGO ===")
    for r in results:
        sm, jp = r.get("sitemap") or {}, (r.get("pagina_annuncio") or {}).get("jobposting")
        print(f"[probe] {r['azienda']}: origine={r['origine']} ats={r['ats'] or '?'} sitemap={r.get('sitemap_usata')} robots={r.get('robots_sitemap')} "
              f"sitemap_annunci={sm.get('url_annunci')} jobposting={'si' if jp else 'no'}")
    print("=== DETTAGLIO ===")
    print(json.dumps(results, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
