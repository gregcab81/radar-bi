#!/usr/bin/env python3
"""
Per ogni azienda in aziende_target.csv prova gli endpoint pubblici degli ATS
con alcuni slug derivati dal nome. Scrive ats_probe_results.csv con i match.
Solo libreria standard. Uso: python probe_ats.py [--limit N]
Un match NON e' una conferma: controlla azienda e titoli (colonna sample).
"""
import concurrent.futures, csv, json, re, sys, unicodedata, urllib.request, urllib.error

def slugs(name):
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\(.*?\)", " ", n)          # via le parentesi
    n = n.replace("&", " and ")
    base = re.sub(r"[^a-z0-9 ]", " ", n).split()
    drop = {"italia", "italy", "group", "spa", "srl", "gruppo", "holding"}
    core = [w for w in base if w not in drop] or base
    out = {"".join(core), "-".join(core), "".join(base), "-".join(base), core[0]}
    return [s for s in out if len(s) > 2]

PROBES = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{s}/jobs",
                   lambda d: (len(d.get("jobs", [])), [j["title"] for j in d.get("jobs", [])[:2]])),
    "lever": ("https://api.lever.co/v0/postings/{s}?mode=json",
              lambda d: (len(d), [j["text"] for j in d[:2]])),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{s}",
              lambda d: (len(d.get("jobs", [])), [j["title"] for j in d.get("jobs", [])[:2]])),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{s}/postings?limit=5",
                        lambda d: (d.get("totalFound", 0), [j["name"] for j in d.get("content", [])[:2]])),
    "workable": ("https://apply.workable.com/api/v1/widget/accounts/{s}",
                 lambda d: (len(d.get("jobs", [])), [j["title"] for j in d.get("jobs", [])[:2]])),
}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "radar-bi-probe/1.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.load(r)

def probe(row):
    found = []
    for s in slugs(row["azienda"]):
        for ats, (tpl, parse) in PROBES.items():
            try:
                n, sample = parse(get(tpl.format(s=s)))
            except Exception:
                continue
            if n:
                found.append((ats, s, n, " | ".join(sample)))
    return row["azienda"], found

def main():
    rows = list(csv.DictReader(open("aziende_target.csv", encoding="utf-8-sig"), delimiter=";"))
    rows = [r for r in rows if not r["ats"]]
    if "--limit" in sys.argv:
        rows = rows[:int(sys.argv[sys.argv.index("--limit") + 1])]
    with open("ats_probe_results.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["azienda", "ats", "slug", "n_annunci", "sample"])
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
            for name, found in ex.map(probe, rows):
                for x in found:
                    w.writerow([name, *x])
                print(f"{name}: {len(found)} match", flush=True)

if __name__ == "__main__":
    main()
