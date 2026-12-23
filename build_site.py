#!/usr/bin/env python3
"""
Raccoglie annunci Business Intelligence full remote da feed ATS pubblici
(Greenhouse, Lever, Ashby) di grandi aziende e genera un sito statico in docs/.

Solo libreria standard: nessuna dipendenza da installare.
Uso:  python build_site.py
"""
import datetime
import email.utils
import concurrent.futures
import html
import http.client
import json
import os
import pathlib
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
OUT_DIR = ROOT / "docs"
OUT_HTML = OUT_DIR / "index.html"
SEEN_FILE = OUT_DIR / "seen.json"
CACHE_FILE = OUT_DIR / "pbi_cache.json"
VERDICTS_FILE = OUT_DIR / "verdetti.json"   # giudizio di idoneita' (solo etichetta + categoria), scritto dalla sessione pianificata, non dal run
TEXTS_FILE = OUT_DIR / "jobs_text.json"   # testo degli annunci (pubblico come gli annunci): serve a valutare l'idoneita' in modo automatico
REPORT_FILE = OUT_DIR / "ultimo_run.json"
ERRORS = {}          # azienda -> messaggio di errore del feed
DETAIL_ERRORS = []   # errori nella lettura del corpo degli annunci
WARNINGS = []        # avvisi non bloccanti (es. troppi annunci da aprire)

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
    {"name": "LEGO", "domain": "lego.com", "country": "DK", "ats": "workday", "token": "lego",
     "host": "lego.wd103.myworkdayjobs.com", "site": "LEGO_External", "remote_required": False,
     "queries": ("business intelligence", "power bi")},
    {"name": "Mondelez", "domain": "mondelezinternational.com", "country": "IT", "ats": "workday", "token": "mdlz",
     "host": "wd3.myworkdaysite.com", "site": "External",
     "job_base": "https://wd3.myworkdaysite.com/recruiting/mdlz/External", "remote_required": False},
    {"name": "Mars", "domain": "mars.com", "country": "IT", "ats": "workday", "token": "mars",
     "host": "mars.wd3.myworkdayjobs.com", "site": "External", "remote_required": False,
     "queries": ("business intelligence", "power bi")},
    # Siti con sitemap di annunci (JSON-LD o pagina) e SuccessFactors con sitemap
    {"name": "Unilever", "domain": "unilever.com", "country": "GB", "ats": "sitemap_jobs", "token": "careers.unilever.com",
     "sitemap": "https://careers.unilever.com/sitemap.xml", "job_re": r"/en/job/[^/]+/(?P<title>[^/]+)/\d+/(?P<id>\d+)$", "remote_required": False},
    {"name": "Sanofi", "domain": "sanofi.com", "country": "FR", "ats": "sitemap_jobs", "token": "jobs.sanofi.com",
     "sitemap": "https://jobs.sanofi.com/sitemap.xml", "job_re": r"/en/job/[^/]+/(?P<title>[^/]+)/\d+/(?P<id>\d+)$", "remote_required": False},
    {"name": "Baxter", "domain": "baxter.com", "country": "US", "ats": "sitemap_jobs", "token": "jobs.baxter.com",
     "sitemap": "https://jobs.baxter.com/sitemap.xml", "job_re": r"/en/job/[^/]+/(?P<title>[^/]+)/\d+/(?P<id>\d+)$", "remote_required": False},
    {"name": "Abbott", "domain": "abbott.com", "country": "US", "ats": "sitemap_jobs", "token": "www.jobs.abbott",
     "sitemap": "https://www.jobs.abbott/sitemap.xml", "job_re": r"/job/(?P<id>\d+)/(?P<title>[^/?#]+)$", "max_sitemaps": 12, "remote_required": False},
    {"name": "Leroy Merlin", "domain": "leroymerlin.it", "country": "IT", "ats": "sitemap_jobs", "token": "lavoro.leroymerlin.it",
     "sitemap": "https://lavoro.leroymerlin.it/sitemap.xml", "job_re": r"/jobs/(?P<id>\d+)-(?P<title>[^/?#]+)$", "remote_required": False},
    {"name": "Lactalis Italia", "domain": "lactalis.it", "country": "IT", "ats": "altamira", "token": "jobs.lactalisvaloreitalia.it", "remote_required": False},
     {"name": "Zegna Group", "domain": "zegnagroup.com", "country": "IT", "ats": "sitemap_jobs", "token": "careers.zegnagroup.com",
     "sitemap": "https://careers.zegnagroup.com/sitemap.xml", "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Mediaset (MFE)", "domain": "mediaset.it", "country": "IT", "ats": "sitemap_jobs", "token": "lavoraconnoi.mediaset.it",
     "sitemap": "https://lavoraconnoi.mediaset.it/sitemap.xml", "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Siemens", "domain": "siemens.com", "country": "DE", "ats": "avature", "token": "jobs.siemens.com", "av_path": "/en_US/externaljobs",
     "av_offset": "folderOffset", "av_page": 6, "av_loc_text": True, "remote_required": False},
    {"name": "Coca-Cola HBC", "domain": "coca-colahellenic.com", "country": "CH", "ats": "avature", "token": "cchbc.avature.net", "av_path": "/en_US/careers",
     "av_offset": "jobOffset", "av_page": 50, "remote_required": False},
    {"name": "Chiesi", "domain": "chiesi.com", "country": "IT", "ats": "successfactors", "token": "careers.chiesi.com", "remote_required": False},
    {"name": "MediaWorld", "domain": "mediaworld.it", "country": "IT", "ats": "successfactors", "token": "careers.mediamarktsaturn.com", "url_contains": "/MediaWorld/", "max_pages": 120, "remote_required": False},
    # Oracle Recruiting Cloud, Eightfold e Phenom (API pubbliche dei siti carriere)
    {"name": "ABB", "domain": "abb.com", "country": "CH", "ats": "phenom", "token": "careers.abb", "refnum": "ABB1GLOBAL", "remote_required": False},
    {"name": "Legrand", "domain": "legrand.com", "country": "FR", "ats": "oracle", "token": "iadugs.fa.ocs.oraclecloud.com", "site": "CX_1001", "remote_required": False},
    {"name": "Zalando", "domain": "zalando.com", "country": "DE", "ats": "sitemap_jobs", "token": "jobs.zalando.com",
     "sitemap": "https://jobs.zalando.com/sitemap.xml", "job_re": r"/en/jobs/(?P<id>\d+)-(?P<title>[^/?#]+)$", "remote_required": False},
    {"name": "Amazon", "domain": "amazon.jobs", "country": "US", "ats": "amazon", "token": "amazon.jobs", "remote_required": False},
    {"name": "Mapei", "domain": "mapei.com", "country": "IT", "ats": "oracle", "token": "fa-elhu-saasfaprod1.fa.ocs.oraclecloud.com", "site": "CX", "remote_required": False},
        {"name": "A2A", "domain": "a2a.eu", "country": "IT", "ats": "a2a_hr", "token": "www.gruppoa2a.it", "a2a_bus": ["300000002559852", "300000002560084", "300000002559796"], "remote_required": False},
    {"name": "Mondadori", "domain": "mondadori.it", "country": "IT", "ats": "oracle", "token": "eizj.fa.em2.oraclecloud.com", "site": "CX", "remote_required": False},
    {"name": "Nexi", "domain": "nexi.it", "country": "IT", "ats": "oracle", "token": "fa-ewwx-saasfaprod1.fa.ocs.oraclecloud.com", "site": "CX_1", "remote_required": False},
    {"name": "Dell Technologies", "domain": "dell.com", "country": "US", "ats": "oracle", "token": "enterpriseplatform.dell.com", "site": "careers", "remote_required": False},
    {"name": "Hera", "domain": "gruppohera.it", "country": "IT", "ats": "oracle", "token": "hdbj.fa.em2.oraclecloud.com", "site": "CX_1", "remote_required": False},
    {"name": "AstraZeneca", "domain": "astrazeneca.com", "country": "GB", "ats": "eightfold", "token": "astrazeneca.eightfold.ai", "ef_domain": "astrazeneca.com", "remote_required": False},
    {"name": "Vodafone", "domain": "vodafone.com", "country": "GB", "ats": "eightfold", "token": "jobs.vodafone.com", "ef_domain": "vodafone.com", "remote_required": False},
    {"name": "Kering", "domain": "kering.com", "country": "FR", "ats": "eightfold", "token": "careers.kering.com", "ef_domain": "kering.com", "remote_required": False},
    {"name": "Whirlpool", "domain": "whirlpool.com", "country": "US", "ats": "eightfold", "token": "jobs.whirlpool.com", "ef_domain": "whirlpool.com", "remote_required": False},
    {"name": "Microsoft", "domain": "microsoft.com", "country": "US", "ats": "eightfold", "token": "apply.careers.microsoft.com", "ef_domain": "microsoft.com", "pause": 2.5, "remote_required": False},
    {"name": "Estée Lauder", "domain": "elcompanies.com", "country": "US", "ats": "eightfold", "token": "careers.elcompanies.com", "ef_domain": "elcompanies.com", "remote_required": False},
    {"name": "Roche", "domain": "roche.com", "country": "CH", "ats": "phenom", "token": "careers.roche.com", "refnum": "ROCHGLOBAL", "remote_required": False},
    {"name": "Cisco", "domain": "cisco.com", "country": "US", "ats": "phenom", "token": "careers.cisco.com", "refnum": "CISCISGLOBAL", "remote_required": False},
    {"name": "GE HealthCare", "domain": "gehealthcare.com", "country": "US", "ats": "phenom", "token": "careers.gehealthcare.com", "refnum": "GEVGHLGLOBAL", "remote_required": False},
    # Elenco del 10/12 (Excel): Workday, SmartRecruiters e SuccessFactors classico (feed XML)
    {"name": "Candy Hoover (Haier Europe)", "domain": "haier.com", "country": "IT", "ats": "workday", "token": "haier", "host": "haier.wd3.myworkdayjobs.com", "site": "HaierEurope_Professional_Careers", "remote_required": False},
    {"name": "Philips", "domain": "philips.com", "country": "NL", "ats": "workday", "token": "philips", "host": "philips.wd3.myworkdayjobs.com", "site": "jobs-and-careers", "remote_required": False},
    {"name": "Novartis", "domain": "novartis.com", "country": "CH", "ats": "workday", "token": "novartis", "host": "novartis.wd3.myworkdayjobs.com", "site": "Novartis_Careers", "remote_required": False},
    {"name": "Sandoz", "domain": "sandoz.com", "country": "CH", "ats": "workday", "token": "sandoz", "host": "sandoz.wd103.myworkdayjobs.com", "site": "Sandoz_Careers", "remote_required": False},
    {"name": "Pfizer", "domain": "pfizer.com", "country": "US", "ats": "workday", "token": "pfizer", "host": "pfizer.wd1.myworkdayjobs.com", "site": "PfizerCareers", "remote_required": False},
    {"name": "Bayer", "domain": "bayer.com", "country": "DE", "ats": "workday", "token": "bayer", "host": "bayer.wd103.myworkdayjobs.com", "site": "Bayer_External_Career_Site", "remote_required": False},
    {"name": "Bracco", "domain": "bracco.com", "country": "IT", "ats": "workday", "token": "bracco", "host": "bracco.wd103.myworkdayjobs.com", "site": "BraccoCareers", "remote_required": False},
    {"name": "Takeda", "domain": "takeda.com", "country": "JP", "ats": "workday", "token": "takeda", "host": "takeda.wd502.myworkdayjobs.com", "site": "External", "remote_required": False},
    {"name": "Johnson & Johnson", "domain": "jnj.com", "country": "US", "ats": "workday", "token": "jj", "host": "jj.wd5.myworkdayjobs.com", "site": "JJ", "remote_required": False},
    {"name": "Fastweb + Vodafone", "domain": "fastweb.it", "country": "IT", "ats": "workday", "token": "swisscom", "host": "swisscom.wd103.myworkdayjobs.com", "site": "FWVFJOBExternal", "remote_required": False},
    {"name": "Iliad", "domain": "iliad.it", "country": "IT", "ats": "workday", "token": "iliad", "host": "iliad.wd3.myworkdayjobs.com", "site": "Iliad", "remote_required": False},
    {"name": "Sky", "domain": "sky.it", "country": "IT", "ats": "workday", "token": "sky", "host": "sky.wd3.myworkdayjobs.com", "site": "sky_careers", "remote_required": False},
    {"name": "Salesforce", "domain": "salesforce.com", "country": "US", "ats": "workday", "token": "salesforce", "host": "salesforce.wd12.myworkdayjobs.com", "site": "External_Career_Site", "remote_required": False},
    {"name": "HP", "domain": "hp.com", "country": "US", "ats": "workday", "token": "hp", "host": "hp.wd5.myworkdayjobs.com", "site": "ExternalCareerSite", "remote_required": False},
    {"name": "Becton Dickinson", "domain": "bd.com", "country": "US", "ats": "workday", "token": "bdx", "host": "bdx.wd1.myworkdayjobs.com", "site": "EXTERNAL_CAREER_SITE_FRANCE",
     "sites": ["EXTERNAL_CAREER_SITE_" + c for c in ("FRANCE", "ITALY", "GERMANY", "SPAIN", "UK", "NETHERLANDS", "POLAND", "EUROPE", "BELGIUM", "SWITZERLAND", "IRELAND", "SWEDEN", "AUSTRIA", "PORTUGAL", "DENMARK", "CZECH")] + ["EXTERNAL_CAREER_SITE"],
     "queries": ("business intelligence", "power bi", "analytics"), "remote_required": False},
    {"name": "Medtronic", "domain": "medtronic.com", "country": "US", "ats": "workday", "token": "medtronic", "host": "medtronic.wd1.myworkdayjobs.com", "site": "MedtronicCareers", "remote_required": False},
    {"name": "Alcon", "domain": "alcon.com", "country": "CH", "ats": "workday", "token": "alcon", "host": "alcon.wd5.myworkdayjobs.com", "site": "careers_alcon", "remote_required": False},
    {"name": "Menarini", "domain": "menarini.com", "country": "IT", "ats": "workday", "token": "menarini", "host": "menarini.wd103.myworkdayjobs.com", "site": "Menarini_Global_Careers", "remote_required": False},
    {"name": "MSD", "domain": "msd.com", "country": "US", "ats": "workday", "token": "msd", "host": "msd.wd5.myworkdayjobs.com", "site": "SearchJobs", "remote_required": False},
    {"name": "Gilead", "domain": "gilead.com", "country": "US", "ats": "workday", "token": "gilead", "host": "gilead.wd1.myworkdayjobs.com", "site": "gileadcareers", "remote_required": False},
    {"name": "Richemont", "domain": "richemont.com", "country": "CH", "ats": "workday", "token": "richemont", "host": "richemont.wd3.myworkdayjobs.com", "site": "richemont", "remote_required": False},
    {"name": "Swarovski", "domain": "swarovski.com", "country": "AT", "ats": "workday", "token": "swarovski", "host": "swarovski.wd3.myworkdayjobs.com", "site": "swarovski", "remote_required": False},
    {"name": "Snam", "domain": "snam.it", "country": "IT", "ats": "workday", "token": "snam", "host": "wd103.myworkdaysite.com", "site": "Carriere", "job_base": "https://wd103.myworkdaysite.com/recruiting/snam/Carriere", "remote_required": False},
    {"name": "IKEA (Inter IKEA Group)", "domain": "ikea.com", "country": "SE", "ats": "smartrecruiters", "token": "InterIKEAGroup", "remote_required": False},
    {"name": "SAP Italia", "domain": "sap.com", "country": "DE", "ats": "smartrecruiters", "token": "SAPITBusinessSysteme", "remote_required": False},
    {"name": "Angelini Pharma", "domain": "angelinipharma.com", "country": "IT", "ats": "smartrecruiters", "token": "AngeliniPharmaSpa", "remote_required": False},
    {"name": "BASF", "domain": "basf.com", "country": "DE", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "C0000159936P", "remote_required": False},
    {"name": "Italgas", "domain": "italgas.it", "country": "IT", "ats": "successfactors", "token": "carriere.italgas.it", "remote_required": False},
    {"name": "Boehringer Ingelheim", "domain": "boehringer-ingelheim.com", "country": "DE", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "BoehringerPRD", "remote_required": False},
    {"name": "Recordati", "domain": "recordati.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "recordatii", "remote_required": False},
    {"name": "Zambon", "domain": "zambon.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "zambonspa", "remote_required": False},
    {"name": "Humanitas", "domain": "humanitas.it", "country": "IT", "ats": "successfactors", "token": "jobs.humanitas.it", "remote_required": False},
    {"name": "Esselunga", "domain": "esselunga.it", "country": "IT", "ats": "successfactors", "token": "esselungajob.it", "remote_required": False},
    {"name": "Dentsply Sirona", "domain": "dentsplysirona.com", "country": "US", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "DENTSPLY", "remote_required": False},
    {"name": "Alfasigma", "domain": "alfasigma.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "alfasigmas", "remote_required": False},
    {"name": "Novo Nordisk", "domain": "novonordisk.com", "country": "DK", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "novonordisk", "remote_required": False},
    {"name": "Webuild", "domain": "webuildgroup.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "saliniimprP", "remote_required": False},
    {"name": "Mundys", "domain": "mundys.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "atlantiasp", "remote_required": False},
    {"name": "Tenova (Techint)", "domain": "tenova.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "Techint", "remote_required": False},
    {"name": "Marelli", "domain": "marelli.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "Marelli", "remote_required": False},
    # Workday (tenant, host e sito dall'indirizzo di un annuncio); 4 ricerche per run, una azienda alla volta
    {"name": "Kimberly-Clark", "domain": "kimberly-clark.com", "country": "IT", "ats": "workday", "token": "kimberlyclark",
     "host": "kimberlyclark.wd1.myworkdayjobs.com", "site": "GLOBAL", "remote_required": False},
    {"name": "Haleon", "domain": "haleon.com", "country": "IT", "ats": "workday", "token": "gsknch",
     "host": "gsknch.wd3.myworkdayjobs.com", "site": "GSKCareers", "remote_required": False},
    {"name": "Yoox Net-a-Porter", "domain": "luxexperience.com", "country": "IT", "ats": "workday", "token": "luxexperience",
     "host": "luxexperience.wd103.myworkdayjobs.com", "site": "LuxExperience_Careers", "remote_required": False},
    {"name": "Leonardo", "domain": "leonardo.com", "country": "IT", "ats": "workday", "token": "leonardocompany",
     "host": "leonardocompany.wd3.myworkdayjobs.com", "site": "LeonardoCareerSite", "remote_required": False},
    {"name": "Thales", "domain": "thalesgroup.com", "country": "FR", "ats": "workday", "token": "thales",
     "host": "thales.wd3.myworkdayjobs.com", "site": "Careers", "remote_required": False},
    {"name": "Prysmian", "domain": "prysmian.com", "country": "IT", "ats": "workday", "token": "prysmiangroup",
     "host": "prysmiangroup.wd3.myworkdayjobs.com", "site": "Careers", "remote_required": False},
    {"name": "Bosch", "domain": "bosch.com", "country": "DE", "ats": "smartrecruiters", "token": "BoschGroup", "remote_required": False},
    {"name": "AbbVie", "domain": "abbvie.com", "country": "IT", "ats": "smartrecruiters", "token": "abbvie", "remote_required": False},
    {"name": "Kiabi", "domain": "kiabi.com", "country": "FR", "ats": "smartrecruiters", "token": "kiabi", "remote_required": False},
    {"name": "Accor", "domain": "accor.com", "country": "FR", "ats": "smartrecruiters", "token": "accor", "remote_required": False},
    {"name": "Scalapay", "domain": "scalapay.com", "country": "IT", "ats": "greenhouse", "token": "scalapaysrl", "remote_required": False},
    {"name": "Deliveroo", "domain": "deliveroo.com", "country": "UK", "ats": "greenhouse", "token": "deliveroo", "remote_required": False},
    {"name": "Satispay", "domain": "satispay.com", "country": "IT", "ats": "ashby", "token": "satispay", "remote_required": False},
    {"name": "Qonto", "domain": "qonto.com", "country": "FR", "ats": "ashby", "token": "qonto", "remote_required": False},
    {"name": "Docebo", "domain": "docebo.com", "country": "IT", "ats": "ashby", "token": "docebo", "remote_required": False},
    {"name": "Alpinestars", "domain": "alpinestars.com", "country": "IT", "ats": "lever", "token": "alpinestars", "remote_required": False},
    # --- Solo link di ricerca (nessun feed pubblico semplice) ---
    {"name": "Campari", "domain": "camparigroup.com", "country": "IT", "ats": "successfactors",
     "token": "careers.camparigroup.com", "remote_required": False},   # sitemap + pagine annuncio
    {"name": "Heineken", "domain": "theheinekencompany.com", "country": "NL", "ats": "listing",
     "token": "careers.theheinekencompany.com", "remote_required": False,
     "listing_query": "page=0%2C0%2C{n}"},   # il pager di Drupal ha tre posizioni: la terza e' l'elenco annunci   # elenco HTML paginato, paese nell'indirizzo
    {"name": "Carlsberg", "domain": "carlsberggroup.com", "country": "DK", "ats": "successfactors",
     "token": "careers.carlsberg.com", "remote_required": False},   # sitemap + pagine annuncio
    {"name": "Nestlé", "domain": "nestle.com", "country": "CH", "ats": "successfactors",
     "token": "jobdetails.nestle.com", "remote_required": False, "max_pages": 150},   # sitemap da ~2000 annunci
    # SuccessFactors classico: feed XML completo (token = host, sf_company = codice azienda)
    {"name": "Pirelli", "domain": "pirelli.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "Pirelli", "remote_required": False},
    {"name": "Beiersdorf", "domain": "beiersdorf.com", "country": "DE", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "beiersdorfP", "remote_required": False},
    {"name": "Prada Group (con Versace)", "domain": "pradagroup.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "pradaspaP2", "remote_required": False},
    {"name": "Coty", "domain": "coty.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "Coty", "remote_required": False},
    {"name": "Dolce & Gabbana", "domain": "dolcegabbana.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "dolcegabba", "remote_required": False},
    {"name": "OTB (Diesel)", "domain": "otb.net", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "otbspa", "remote_required": False},
    {"name": "Valentino", "domain": "valentino.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "valentinos", "remote_required": False},
    {"name": "BMW", "domain": "bmwgroup.com", "country": "DE", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "bmwag", "remote_required": False},
    {"name": "Intercos", "domain": "intercos.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "intercosspP2", "remote_required": False},
    {"name": "Tod's Group", "domain": "todsgroup.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "todsspa", "remote_required": False},
    {"name": "Volvo Car", "domain": "volvocars.com", "country": "SE", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "volvoinfor", "remote_required": False},
    {"name": "Barilla", "domain": "barillagroup.com", "country": "IT", "ats": "successfactors",
     "token": "jobs.barillagroup.com", "remote_required": False},   # sitemap da ~55 annunci
    {"name": "Peroni (Asahi)", "domain": "birraperoni.it", "country": "IT", "ats": "successfactors",
     "token": "careersasahiinternational.jobs.hr.cloud.sap",
     "remote_required": False},   # tutto il gruppo Asahi International (Birra Peroni e altri marchi)
    {"name": "Danone", "domain": "danone.com", "country": "FR", "ats": "aemcf", "token": "careers.danone.com", "cf_path": "/content/corp/global/career-rebrand/global/en/jobs.cfsearch.json/_jcr_content/root/container/cfsearch", "remote_required": False},
    {"name": "Kraft Heinz", "domain": "kraftheinzcompany.com", "country": "US", "ats": "eightfold", "token": "jobs.kraftheinz.com", "ef_domain": "kraftheinz.com", "remote_required": False},
    {"name": "Ferrero", "domain": "ferrero.com", "country": "IT", "ats": "ferrero", "token": "www.ferrerocareers.com", "remote_required": False},
    {"name": "Giorgio Armani", "domain": "armani.com", "country": "IT", "ats": "careerpuck", "token": "armani-corporate", "remote_required": False},
    {"name": "STMicroelectronics", "domain": "st.com", "country": "CH", "ats": "eightfold", "token": "stmicroelectronics.eightfold.ai", "ef_domain": "stmicroelectronics.com", "remote_required": False},
    {"name": "Micron", "domain": "micron.com", "country": "US", "ats": "eightfold", "token": "careers.micron.com", "ef_domain": "micron.com", "remote_required": False},
    {"name": "Lexroom", "domain": "lexroom.ai", "country": "IT", "ats": "ashby", "token": "lexroom", "remote_required": False},
    {"name": "Teva Italia", "domain": "teva.it", "country": "IL", "ats": "eightfold", "token": "www.careers.teva", "ef_domain": "tevapharm.com", "ef_api": "apply", "remote_required": False},
    {"name": "Enel (uffici Milano)", "domain": "enel.com", "country": "IT", "ats": "avature", "token": "jobs.enel.com", "av_path": "/it_IT/careers", "av_list": "JobOpenings", "max_pages": 60, "av_offset": "jobOffset", "av_page": 12, "remote_required": False},
    {"name": "Decathlon Italia", "domain": "decathlon.it", "country": "IT", "ats": "sitemap_jobs", "token": "lavoraconnoi.decathlon-careers.it", "sitemap": "https://lavoraconnoi.decathlon-careers.it/sitemap.xml", "job_re": r"/it/annonce/(?P<id>\d+)-(?P<title>[^/]+)$", "remote_required": False},
    {"name": "SEA Aeroporti di Milano", "domain": "seamilano.eu", "country": "IT", "ats": "sitemap_jobs", "token": "app.ncoreplat.com", "sitemap": "https://app.ncoreplat.com/sitemap.xml", "job_re": r"/jobposition/(?P<id>\d+)/(?P<title>[^/]+)/sea-milan-airports$", "remote_required": False},
    {"name": "Saipem", "domain": "saipem.com", "country": "IT", "ats": "sitemap_jobs", "token": "app.ncoreplat.com", "sitemap": "https://app.ncoreplat.com/sitemap.xml", "job_re": r"/jobposition/(?P<id>\d+)/(?P<title>[^/]+)/saipem[^/]*$", "remote_required": False},
    {"name": "Gruppo San Donato", "domain": "grupposandonato.it", "country": "IT", "ats": "sitemap_jobs", "token": "app.ncoreplat.com", "sitemap": "https://app.ncoreplat.com/sitemap.xml", "job_re": r"/jobposition/(?P<id>\d+)/(?P<title>[^/]+)/gsd[^/]*$", "remote_required": False},
    {"name": "ENAV", "domain": "enav.it", "country": "IT", "ats": "sitemap_jobs", "token": "enav.intervieweb.it", "sitemap": "", "index_html": ["https://enav.intervieweb.it/it/career"], "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)/it/$", "remote_required": False},
    {"name": "Fileni", "domain": "fileni.it", "country": "IT", "ats": "sitemap_jobs", "token": "zinrec.intervieweb.it", "sitemap": "", "index_html": ["https://zinrec.intervieweb.it/fileni/it/career"], "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)/it/$", "remote_required": False},
    {"name": "Bauli", "domain": "bauli.it", "country": "IT", "ats": "sitemap_jobs", "token": "inrecruiting.intervieweb.it", "sitemap": "", "index_html": ["https://www.bauligroup.com/job-opportunities"], "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)/it/$", "remote_required": False},
    {"name": "Aviapartner Italia", "domain": "aviapartner.aero", "country": "BE", "ats": "recruitee", "token": "jobs.aviapartner.aero", "remote_required": False},
    {"name": "Beretta Holding", "domain": "berettaholding.com", "country": "IT", "ats": "adp", "token": "workforcenow.adp.com", "adp_cid": "b657ab8e-abed-48cd-a667-fb76db90b5b6", "adp_ccid": "708147819_3012", "remote_required": False},
    {"name": "Mercedes-Benz Italia", "domain": "mercedes-benz.it", "country": "DE", "ats": "taleo", "token": "tas-daimler.taleo.net", "section": "ex", "portal": "101430233", "loc_from_detail": True, "remote_required": False},
    {"name": "Reckitt Italia", "domain": "reckitt.com", "country": "IT", "ats": "successfactors", "token": "careers.reckitt.com", "remote_required": False},
    {"name": "Alstom Italia", "domain": "alstom.com", "country": "IT", "ats": "sf_rss", "token": "jobsearch.alstom.com", "sf_limit": 25_000_000, "sf_timeout": 90, "remote_required": False},
    {"name": "ATM Milano", "domain": "atm.it", "country": "IT", "ats": "successfactors", "token": "carriere.atm.it", "remote_required": False},
    {"name": "EssilorLuxottica Italia", "domain": "essilorluxottica.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "LUXGRP", "sf_limit": 40_000_000, "sf_timeout": 120, "remote_required": False},
    {"name": "Henkel Italia", "country": "IT", "ats": "cornerstone", "token": "henkel.csod.com", "remote_required": False},
    {"name": "Moncler", "domain": "monclergroup.com", "country": "IT", "ats": "jibe", "token": "jobs.monclergroup.com", "remote_required": False},
    {"name": "Safilo", "domain": "safilogroup.com", "country": "IT", "ats": "safilo", "token": "www.safilogroup.com", "remote_required": False},
    {"name": "Stellantis (uffici Milano)", "domain": "stellantis.com", "country": "IT", "ats": "mcloud", "token": "careers.stellantis.com", "mc_company": "companies/16115603-6c1b-4c45-b544-238a4e6c51b3", "remote_required": False},
    {"name": "Saint-Gobain Italia", "country": "IT", "ats": "altro", "token": None},
    {"name": "Eni", "domain": "eni.com", "country": "IT", "ats": "oracle", "token": "fa-evkm-saasfaprod1.fa.ocs.oraclecloud.com", "site": "CX_1004", "remote_required": False},
    {"name": "MSC", "domain": "msc.com", "country": "CH", "ats": "cornerstone", "token": "msc.csod.com", "cs_site": 4, "remote_required": False},
    {"name": "Edison", "country": "IT", "ats": "joinus", "token": "edison.join-us.it", "jus_api": "https://edison-erec-apiservice.hcms.it/api/cur/erecruiting/caricagrigliapubblicazioni", "jus_key": "54494d506f7274616c45787452656372", "remote_required": False},
    {"name": "WindTre", "country": "IT", "ats": "joinus", "token": "windtregroup.join-us.it", "jus_api": "https://w3timeline-erec-apiservice.prod.hcms.it/api/cur/erecruiting/caricagrigliapubblicazioni", "jus_key": "54494d506f7274616c45787452656372", "remote_required": False},
    {"name": "Carrefour Italia", "domain": "carrefour.it", "country": "IT", "ats": "talentry", "token": "carrefour-italia.talentry.com", "ty_tenant": 1709, "ty_site": "https://lavoraconnoi.carrefour.it/offertedilavoro", "remote_required": False},
    {"name": "Google Italia", "country": "IT", "ats": "altro", "token": None},
    {"name": "Oracle Italia", "domain": "oracle.com", "country": "US", "ats": "oracle", "token": "eeho.fa.us2.oraclecloud.com", "site": "CX_45001", "remote_required": False},
    {"name": "Fresenius Kabi Italia", "country": "IT", "ats": "kundenheimat", "token": "careers.fresenius.com", "kh_api": "https://fse-int-api.kundenheimat.de", "remote_required": False},
    {"name": "Lilly Italia", "domain": "lilly.com", "country": "US", "ats": "phenom", "token": "careers.lilly.com", "refnum": "LILLUS", "ph_path": "us/en", "ph_lang": "en_us", "remote_required": False},
    {"name": "Gruppo CAP", "country": "IT", "ats": "altro", "token": None},
    {"name": "Fiamm Energy", "country": "IT", "ats": "altro", "token": None},
    {"name": "LVMH Italia", "country": "IT", "ats": "lvmh", "token": "www.lvmh.com", "remote_required": False},
    {"name": "Coesia", "domain": "coesia.com", "country": "IT", "ats": "lumesse", "token": "emea3.recruitmentplatform.com", "lm_origin": "https://www.coesia.com", "lm_api": "https://emea3.recruitmentplatform.com", "lm_user": "Q4GFK026203F3VBQB7VV4F6SL:guest:FO", "lm_link": "https://www.coesia.com/modules/custom/coesia_talentlink/vendor/fo/details.html?jobId={id}&jobTitle={title}", "remote_required": False},
    {"name": "Bulgari (uffici Milano)", "domain": "bulgari.com", "country": "IT", "ats": "lumesse", "token": "bulgari.recruitmentplatform.com", "lm_api": "https://emea3.recruitmentplatform.com", "lm_user": "PCAFK026203F3VBQB798N7V11:guest:FO", "remote_required": False},
    {"name": "Star (Gruppo Agrolimen)", "domain": "thegbfoodseurope.com", "country": "IT", "ats": "gbfoods", "token": "www.thegbfoodseurope.com", "card_url": "https://www.thegbfoodseurope.com/it/career/", "remote_required": False},
    {"name": "Amer Sports Italia", "domain": "amersports.com", "country": "IT", "ats": "talentadore", "token": "amersports.careers.talentadore.com", "ta_id": "mwRcjSn", "remote_required": False},
    {"name": "Golden Goose", "domain": "goldengoose.com", "country": "IT", "ats": "oracle", "token": "iaagmj.fa.ocs.oraclecloud.com", "site": "CX_1", "remote_required": False},
    {"name": "Mandarin Oriental Milano", "country": "IT", "ats": "clinch", "token": "careers.mandarinoriental.com", "ts_params": "block_uid=ccad05094d5ed93412227001bdbd9cd4&block_index=0&page_row_uid=2dac75080d433ed10f13864992a47079&page_row_index=1&page_version_uid=77943a944e6eba8b4888c252680ba2a6", "remote_required": False},
    {"name": "Belmond Italia", "country": "IT", "ats": "jobs_json", "token": "careers.belmond.com", "json_url": "https://storage.googleapis.com/bapi-prd-careers-public/data/jobs.json", "remote_required": False},
    {"name": "Starhotels", "country": "IT", "ats": "altro", "token": None},
    {"name": "Neos", "domain": "neosair.com", "country": "IT", "ats": "sitemap_jobs", "token": "neosair.intervieweb.it", "sitemap": "", "index_html": ["https://neosair.intervieweb.it/neosair/it/career"], "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)/(?:it|en)/$", "remote_required": False},
    {"name": "Lufthansa Group Italia", "domain": "lufthansagroup.com", "country": "DE", "ats": "lufthansa", "token": "apply.lufthansagroup.careers", "remote_required": False},
    {"name": "Emirates Italia", "domain": "emiratesgroupcareers.com", "country": "AE", "ats": "emirates", "token": "www.emiratesgroupcareers.com", "no_geo_filter": True, "remote_required": False},
    {"name": "Swissport Italia", "domain": "swissport.com", "country": "IT", "ats": "jibe", "token": "careers.swissport.com", "remote_required": False},
    {"name": "DAZN Italia", "domain": "dazn.com", "country": "UK", "ats": "pinpoint", "token": "careers.dazn.com", "remote_required": False},
    {"name": "Sapio Group", "country": "IT", "ats": "arca24", "token": "careers.grupposapio.it", "remote_required": False},
    {"name": "Bending Spoons", "domain": "bendingspoons.com", "country": "IT", "ats": "bendingspoons", "token": "jobs.bendingspoons.com", "remote_required": False},
    {"name": "Casavo", "country": "IT", "ats": "altro", "token": None},
    {"name": "Immobiliare.it", "country": "IT", "ats": "altro", "token": None},
    {"name": "Schneider Electric Italia", "domain": "se.com", "country": "FR", "ats": "jibe", "token": "careers.se.com", "remote_required": False},
    {"name": "Siad", "domain": "thesiadgroup.com", "country": "IT", "ats": "siad", "token": "careers.thesiadgroup.com", "remote_required": False},
    {"name": "Amadori", "country": "IT", "ats": "arca24", "token": "selezione.amadori.it", "remote_required": False},
    {"name": "Dainese", "domain": "dainese.com", "country": "IT", "ats": "cardlist", "token": "www.dainese.com", "card_url": "https://www.dainese.com/ch/it/careers/", "remote_required": False},
    {"name": "BasicNet (Kappa)", "domain": "basicnet.com", "country": "IT", "ats": "strapi_basic", "token": "careers.basic.net", "sb_api": "https://hr-recruitment-strapi.azurewebsites.net", "remote_required": False},
    {"name": "Bluserena Hotels & Resorts", "country": "IT", "ats": "zoho", "token": "bluserena.zohorecruit.eu", "remote_required": False},
    {"name": "Open Fiber", "country": "IT", "ats": "altro", "token": None},
    {"name": "jethr", "country": "IT", "ats": "sitemap_jobs", "token": "www.jethr.com", "sitemap": "", "index_html": ["https://www.jethr.com/join"], "job_re": r"/join/(?P<title>(?P<id>[^/?#]+))$", "remote_required": False},
    {"name": "accuracy", "country": "IT", "ats": "bcdirect", "token": "app-accuracy.bc.direct", "bc_api": "api-accuracy.bc.direct", "bc_firm": "5ee62d016b800f0fc8e70d1c", "remote_required": False},
    {"name": "caffeina", "country": "IT", "ats": "sitemap_jobs", "token": "caffeina.com", "sitemap": "", "index_html": ["https://caffeina.com/jobs"], "job_re": r"/jobs/(?P<title>(?P<id>[^/?#]+))$", "remote_required": False},
    {"name": "Vinted", "domain": "vinted.com", "country": "LT", "ats": "gh_careers", "token": "careers.vinted.com", "remote_required": False},
    {"name": "Air France-KLM Italia", "domain": "airfrance.com", "country": "FR", "ats": "talentsoft_rss", "token": "recrutement.airfrance.com", "remote_required": False},
    {"name": "Autogrill / Avolta", "country": "IT", "ats": "altro", "token": None},
    {"name": "Lindt & Sprüngli", "domain": "lindt.it", "country": "CH", "ats": "workday", "token": "lindtspruengli", "host": "lindtspruengli.wd103.myworkdayjobs.com", "site": "LindtSpruengliGroupCareers", "remote_required": False},
    {"name": "Nike", "domain": "nike.com", "country": "US", "ats": "workday", "token": "nike", "host": "nike.wd1.myworkdayjobs.com", "site": "nke", "remote_required": False},
    {"name": "Puma", "domain": "puma.com", "country": "DE", "ats": "workday", "token": "puma", "host": "puma.wd502.myworkdayjobs.com", "site": "Jobs_at_Puma", "remote_required": False},
    {"name": "Columbia Sportswear", "domain": "columbia.com", "country": "US", "ats": "workday", "token": "columbiasportswearcompany", "host": "columbiasportswearcompany.wd5.myworkdayjobs.com", "site": "CSC_Careers", "remote_required": False},
    {"name": "Club Med", "domain": "clubmed.it", "country": "FR", "ats": "sitemap_jobs", "token": "www.clubmedjobs.com", "sitemap": "", "index_html": ["https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=business+intelligence&orgIds=2619&p=1", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=business+intelligence&orgIds=2619&p=2", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=data&orgIds=2619&p=1", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=data&orgIds=2619&p=2", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=data&orgIds=2619&p=3", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=data&orgIds=2619&p=4", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=analytics&orgIds=2619&p=1", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=reporting&orgIds=2619&p=1", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=reporting&orgIds=2619&p=2", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=reporting&orgIds=2619&p=3", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=reporting&orgIds=2619&p=4", "https://www.clubmedjobs.com/en/search-jobs?campaign=Office&k=reporting&orgIds=2619&p=5"], "job_re": r"/en/job/(?P<city>[^/]+)/(?P<title>[^/]+)/2748/(?P<id>\d+)$", "remote_required": False},
    {"name": "Dow", "domain": "dow.com", "country": "US", "ats": "workday", "token": "dow", "host": "dow.wd1.myworkdayjobs.com", "site": "ExternalCareers", "remote_required": False},
    {"name": "Biogen", "domain": "biogen.com", "country": "US", "ats": "workday", "token": "biibhr", "host": "biibhr.wd3.myworkdayjobs.com", "site": "external", "remote_required": False},
    {"name": "Viatris", "domain": "viatris.com", "country": "US", "ats": "workday", "token": "viatris", "host": "viatris.wd5.myworkdayjobs.com", "site": "External", "remote_required": False},
    {"name": "Visa", "domain": "visa.it", "country": "US", "ats": "workday", "token": "visa", "host": "visa.wd5.myworkdayjobs.com", "site": "Visa", "remote_required": False},
    {"name": "Davines Group", "domain": "davines.com", "country": "IT", "ats": "workday", "token": "davinesgroup", "host": "davinesgroup.wd103.myworkdayjobs.com", "site": "Davines_Group_Careers", "remote_required": False},
    {"name": "Bonduelle", "domain": "bonduelle.it", "country": "FR", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "bonduelleP", "remote_required": False},
    {"name": "Lavazza", "domain": "lavazza.it", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "C0001098597P", "remote_required": False},
    {"name": "Amcor", "domain": "amcor.com", "country": "CH", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "Amcor", "remote_required": False},
    {"name": "Mondi", "domain": "mondigroup.com", "country": "AT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "mondiag", "remote_required": False},
    {"name": "Adidas", "domain": "adidas.it", "country": "DE", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "AdidasP", "sf_limit": 30_000_000, "remote_required": False},
    {"name": "Asics", "domain": "asics.com", "country": "JP", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "S003910448P", "remote_required": False},
    {"name": "NH Hotel Group", "domain": "nh-hotels.it", "country": "ES", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "2732424P", "remote_required": False},
    {"name": "Wizz Air", "domain": "wizzair.com", "country": "HU", "ats": "successfactors", "token": "careers.wizzair.com", "remote_required": False},
    {"name": "Tenaris", "domain": "tenaris.com", "country": "LU", "ats": "sfxml", "token": "career4.successfactors.com", "sf_company": "Tenaris", "remote_required": False},
    {"name": "Gewiss", "domain": "gewiss.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "gewissspa", "remote_required": False},
    {"name": "Radici Group", "domain": "radicigroup.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "radicipart", "remote_required": False},
    {"name": "Camozzi Group", "domain": "camozzigroup.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "camozziind", "remote_required": False},
    {"name": "Tetra Pak", "domain": "tetrapak.com", "country": "SE", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "abtetrap01", "remote_required": False},
    {"name": "IMA Group", "domain": "ima.it", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "imaspa", "remote_required": False},
    {"name": "Technogym", "domain": "technogym.com", "country": "IT", "ats": "sfxml", "token": "career5.successfactors.eu", "sf_company": "technogymsP", "remote_required": False},
    {"name": "Oberalp Group", "domain": "oberalp.com", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "oberalpspa", "remote_required": False},
    {"name": "ITA Airways", "domain": "ita-airways.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "italiatras", "remote_required": False},
    {"name": "Hilton", "domain": "hilton.com", "country": "US", "ats": "oracle", "token": "efet.fa.us2.oraclecloud.com", "site": "CX_1009", "remote_required": False},
    {"name": "Marriott", "domain": "marriott.com", "country": "US", "ats": "oracle", "token": "ejwl.fa.us2.oraclecloud.com", "site": "MI_CS_1", "remote_required": False},
    {"name": "IHG", "domain": "ihg.com", "country": "UK", "ats": "oracle", "token": "fa-evax-saasfaprod1.fa.ocs.oraclecloud.com", "site": "CX_1001", "remote_required": False},
    {"name": "SEW-Eurodrive", "domain": "sew-eurodrive.it", "country": "DE", "ats": "oracle", "token": "fa-erav-saasfaprod1.fa.ocs.oraclecloud.com", "site": "SEW-jobs-and-career", "remote_required": False},
    {"name": "Brembo", "domain": "brembo.com", "country": "IT", "ats": "oracle", "token": "fa-eonj-saasfaprod1.fa.ocs.oraclecloud.com", "site": "CX_1001", "remote_required": False},
    {"name": "illycaffè", "domain": "illy.com", "country": "IT", "ats": "oracle", "token": "hdbs.fa.em2.oraclecloud.com", "site": "CX_1001", "remote_required": False},
    {"name": "Cargolux", "domain": "cargolux.com", "country": "LU", "ats": "oracle", "token": "cargolux-iajigs.fa.ocs.oraclecloud.com", "site": "CargoluxGroundStaff", "remote_required": False},
    {"name": "Etihad", "domain": "etihad.com", "country": "AE", "ats": "smartrecruiters", "token": "EtihadAirways5", "no_geo_filter": True, "remote_required": False},
    {"name": "Glovo (Delivery Hero)", "domain": "glovoapp.com", "country": "ES", "ats": "smartrecruiters", "token": "DeliveryHero", "remote_required": False},
    {"name": "Ryanair", "domain": "ryanair.com", "country": "IE", "ats": "smartrecruiters", "token": "RyanairGroupHoldings", "remote_required": False},
    {"name": "Serenis", "domain": "serenis.it", "country": "IT", "ats": "ashby", "token": "serenis", "remote_required": False},
    {"name": "Octopus Energy", "domain": "octopus.energy", "country": "UK", "ats": "lever", "token": "octoenergy", "remote_required": False},
    {"name": "Four Seasons", "domain": "fourseasons.com", "country": "CA", "ats": "phenom", "token": "careers.fourseasons.com", "refnum": "FSHFSHUS", "ph_path": "us/en", "ph_lang": "en_us", "remote_required": False},
    {"name": "Verisure", "domain": "verisure.it", "country": "SE", "ats": "phenom", "token": "careers.verisure.com", "refnum": "VERIGLOBAL", "ph_path": "it/it", "ph_lang": "it_it", "remote_required": False},
    {"name": "Hilti", "domain": "hilti.it", "country": "LI", "ats": "avature", "token": "hilticareers.avature.net", "av_path": "/en_US/careersmarketplace", "av_offset": "jobOffset", "av_page": 50, "remote_required": False},
    {"name": "Zignago Vetro", "domain": "zignagovetro.com", "country": "IT", "ats": "sitemap_jobs", "token": "zignagoholding.altamiraweb.com", "sitemap": "https://zignagoholding.altamiraweb.com/sitemap.xml", "job_re": r"/(?:jobs|annunci-lavoro)/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Gruppo Veronesi (AIA)", "domain": "veronesi.it", "country": "IT", "ats": "sitemap_jobs", "token": "lavoraconnoi.veronesi.it", "sitemap": "https://lavoraconnoi.veronesi.it/sitemap.xml", "job_re": r"/(?:jobs|annunci-lavoro)/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Gruppo SAVE", "domain": "grupposave.com", "country": "IT", "ats": "sitemap_jobs", "token": "careers.grupposave.com", "sitemap": "", "index_html": ["https://careers.grupposave.com/"], "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Mutti", "domain": "mutti.it", "country": "IT", "ats": "sitemap_jobs", "token": "mutti.altamiraweb.com", "sitemap": "https://mutti.altamiraweb.com/sitemap.xml", "job_re": r"/(?:jobs|annunci-lavoro)/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Giovanni Rana", "domain": "giovannirana.it", "country": "IT", "ats": "sitemap_jobs", "token": "pastificioranaspa.altamiraweb.com", "sitemap": "https://pastificioranaspa.altamiraweb.com/sitemap.xml", "job_re": r"/(?:jobs|annunci-lavoro)/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Lenovo", "domain": "lenovo.com", "country": "CN", "ats": "avature", "token": "jobs.lenovo.com", "av_path": "/en_US/careers", "av_offset": "jobOffset", "av_page": 50, "remote_required": False},
    {"name": "Granarolo", "domain": "granarolo.it", "country": "IT", "ats": "sfxml", "token": "career2.successfactors.eu", "sf_company": "granarolos", "remote_required": False},
    {"name": "Esprinet", "domain": "esprinet.com", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "esprinetsp", "remote_required": False},
    {"name": "Autostrade per l'Italia", "domain": "autostrade.it", "country": "IT", "ats": "sfxml", "token": "career55.sapsf.eu", "sf_company": "autostrade", "remote_required": False},
    {"name": "Rocco Forte Hotels", "domain": "roccofortehotels.com", "country": "IT", "ats": "teamtailor", "token": "roccofortehotelsitaly.teamtailor.com", "remote_required": False},
    {"name": "Volotea", "domain": "volotea.com", "country": "IT", "ats": "teamtailor", "token": "volotea.teamtailor.com", "remote_required": False},
    {"name": "Idealista", "domain": "idealista.it", "country": "IT", "ats": "teamtailor", "token": "careers.idealista.com", "remote_required": False},
    {"name": "Cortilia", "domain": "cortilia.it", "country": "IT", "ats": "teamtailor", "token": "jobs.cortilia.it", "remote_required": False},
    {"name": "Il Santagostino", "domain": "santagostino.it", "country": "IT", "ats": "teamtailor", "token": "carriere.santagostino.it", "remote_required": False},
    {"name": "up2you", "domain": "up2you.it", "country": "IT", "ats": "teamtailor", "token": "careers.u2y.io", "remote_required": False},
    {"name": "Unobravo", "domain": "unobravo.com", "country": "IT", "ats": "teamtailor", "token": "unobravo.teamtailor.com", "remote_required": False},
    {"name": "Fyul", "domain": "fyul.com", "country": "IT", "ats": "teamtailor", "token": "careers.fyul.com", "remote_required": False},
    {"name": "Tecnica Group", "domain": "tecnicagroup.com", "country": "IT", "ats": "teamtailor", "token": "tecnicagroup.teamtailor.com", "remote_required": False},
    {"name": "Juventus FC", "domain": "juventus.com", "country": "IT", "ats": "teamtailor", "token": "careers.juventus.com", "remote_required": False},
    {"name": "easyJet", "domain": "easyjet.com", "country": "UK", "ats": "taleo", "token": "easyjet.taleo.net", "section": "2", "portal": "101430233", "loc_col": 2, "remote_required": False},
    {"name": "Qatar Airways", "domain": "qatarairways.com", "country": "QA", "ats": "avature", "token": "careers.qatarairways.com", "av_path": "/global", "av_offset": "folderOffset", "av_page": 6, "av_loc_text": True, "no_geo_filter": True, "remote_required": False},
    {"name": "Disney", "domain": "disney.com", "country": "US", "ats": "phenom", "token": "join.disneycareers.com", "refnum": "TWNTWDUS", "remote_required": False},
    {"name": "Netflix", "domain": "netflix.com", "country": "US", "ats": "eightfold", "token": "explore.jobs.netflix.net", "ef_domain": "netflix.com", "ef_api": "apply", "remote_required": False},
    {"name": "SAME Deutz-Fahr", "domain": "sdfgroup.com", "country": "IT", "ats": "workable", "token": "sdfgroup", "remote_required": False},
    {"name": "Trenord", "domain": "trenord.it", "country": "IT", "ats": "sitemap_jobs", "token": "trenord.altamiraweb.com", "sitemap": "https://trenord.altamiraweb.com/sitemap.xml", "job_re": r"/(?:jobs|Annunci)/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
    {"name": "Cremonini / Inalca", "domain": "cremonini.it", "country": "IT", "ats": "sitemap_jobs", "token": "careerstaffservicesrlgruppocremonini.sites.altamiraweb.com", "sitemap": "https://careerstaffservicesrlgruppocremonini.sites.altamiraweb.com/sitemap.xml", "job_re": r"/jobs/(?P<title>.+)-(?P<id>\d+)\.htm$", "remote_required": False},
]

# Titoli BI / analytics / data / insights (solo titolo annuncio).
TITLE_RE = re.compile(
    r"(business intelligence|\bBI\b(?!-)|power ?bi|analytics|insights|"
    r"data (engineer|analyst|architect|platform|governance|product)"
    r"|reporting|head of data|data & ai|data and ai)",
    re.IGNORECASE,
)
# Esclude consulenza, stage, freelance.
EXCLUDE_RE = re.compile(
    r"(consult|consulenza|advisory|freelance|contractor|interns?\b|stages?\b|tirocin|stagist[ai]|working student|werkstudent"
    r"|junior|\bjr\b|entry.level|graduate|trainee|apprentice|stagista|internship|stagiaire|praktikum|praktikant"
    r"|fixed[\s-]?term|\bftc\b|tempo determinato|contratto a termine|\bcdd\b|befristet|maternity (?:cover|leave)|\bmat(?:ernity)? cover\b|\btemporary\b|\btemp\b)",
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
    ("IT", r"\b(?:italy|italia|parma|foggia|cremona|ascoli|melfi|milan|milano|roma\b|rome\b|torino|turin|bologna|assago|rozzano|bergamo|varese|monza|brescia|verona|padova|napoli|firenze)"),
    ("CH", r"switzerland|svizzera|schweiz|suisse|zurich|zürich|lugano|vevey|geneva|ginevra|basel"),
    ("DK", r"denmark|danmark|billund|copenhagen|k.benhavn|aarhus"),
    ("DE", r"germany|deutschland|cologne|k.ln|berlin|munich|m.nchen|hamburg|frankfurt"),
    ("FR", r"france|paris|lyon|marseille"),
    ("ES", r"spain|espa.a|madrid|barcelona"),
    ("NL", r"netherlands|nederland|amsterdam|rotterdam"),
    ("BE", r"belgium|belgi|brussels"),
    ("AT", r"austria|vienna|wien"),
    ("PL", r"poland|polska|warsaw|krak"),
    ("PT", r"portugal|lisbon|porto\b"),
    ("IE", r"ireland|dublin"),
    ("UK", r"united kingdom|\buk\b|england|london|manchester"),
    ("SE", r"sweden|sverige|stockholm"),
    ("NO", r"norway|norge|oslo"),
    ("FI", r"finland|helsinki"),
    ("GR", r"greece|athens"),
    ("CZ", r"czech|prague|praha"),
    ("HU", r"hungary|budapest"),
    ("RO", r"romania|bucharest"),
    ("LU", r"luxembourg"),
    ("US", r"united states|\busa\b|\bu\.s\.|america"),
    # fuori Europa: servono per riconoscerli ed escluderli
    ("CN", r"china|chinese mainland|shanghai|beijing"),
    ("PH", r"philippines|manila"),
    ("IN", r"india\b|bangalore|bengaluru|mumbai|hyderabad"),
    ("JP", r"japan|tokyo"),
    ("SG", r"singapore"),
    ("AU", r"australia|sydney|melbourne"),
    ("CA", r"canada|toronto|vancouver|ontario|quebec|alberta|british columbia|calgary"),
    ("BR", r"brazil|brasil|s.o paulo"),
    ("MX", r"mexico|m.xico"),
    ("AE", r"dubai|emirates"),
    ("HR", r"croatia|hrvatska|zagreb"), ("RS", r"serbia|srbija|belgrade"), ("SK", r"slovakia|slovensko|bratislava"),
    ("SI", r"slovenia|slovenija|ljubljana"), ("BG", r"bulgaria|sofia"), ("LT", r"lithuania|vilnius"),
    ("LV", r"latvia|\briga\b"), ("EE", r"estonia|tallinn"), ("MT", r"\bmalta\b"), ("CY", r"cyprus"),
    ("IS", r"iceland"), ("AL", r"albania"), ("BA", r"bosnia"), ("ME", r"montenegro"), ("MK", r"macedonia"),
    ("MD", r"moldova"), ("UA", r"ukraine|kyiv|kiev|lviv"),
    ("ZA", r"south africa"), ("NG", r"nigeria"), ("EG", r"egypt"), ("GH", r"ghana"), ("ET", r"ethiopia"),
    ("RW", r"rwanda"), ("CD", r"congo"), ("MZ", r"mozambique"), ("KE", r"kenya"), ("TZ", r"tanzania"),
    ("UG", r"uganda"), ("MA", r"morocco"), ("DZ", r"algeria"), ("TN", r"tunisia"), ("BI", r"burundi"),
    ("JM", r"jamaica"), ("PA", r"panama"), ("HT", r"haiti"), ("DO", r"dominican"), ("CU", r"\bcuba\b"),
    ("PY", r"paraguay"), ("CO", r"colombia|bogot[aá]"), ("AR", r"argentina"), ("CL", r"\bchile\b"), ("PE", r"\bperu\b"),
    ("VN", r"vietnam|viet nam"), ("KH", r"cambodia"), ("MY", r"malaysia"), ("ID", r"indonesia"),
    ("TH", r"thailand"), ("KR", r"korea"), ("NZ", r"new zealand"), ("LK", r"sri lanka"), ("TR", r"turkey|t.rkiye"),
    ("RU", r"russia"), ("KZ", r"kazakhstan"),
    ("MC", r"\bmonaco\b"), ("HK", r"hong kong"), ("TW", r"taiwan|taipei"), ("UY", r"uruguay"), ("PK", r"pakistan"), ("BD", r"bangladesh"),
    ("SA", r"saudi"), ("QA", r"\bqatar\b"), ("IL", r"israel"), ("KW", r"kuwait"), ("OM", r"\boman\b"), ("BH", r"bahrain"),
    ("JO", r"jordan"), ("LB", r"lebanon"), ("EC", r"ecuador"), ("BO", r"bolivia"), ("VE", r"venezuela"), ("CR", r"costa rica"),
    ("GT", r"guatemala"), ("HN", r"honduras"), ("SV", r"el salvador"), ("PR", r"puerto rico"), ("NP", r"nepal"), ("UZ", r"uzbekistan"),
    ("BY", r"belarus"), ("AZ", r"azerbaijan"), ("AM", r"armenia"), ("MM", r"myanmar"), ("LA", r"\blaos\b"), ("IQ", r"\biraq\b"),
]

# Paesi europei: si tengono gli annunci con almeno una sede qui, o con paese non riconosciuto.
EUROPE = {"AL", "AD", "AT", "BA", "BE", "BG", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR",
          "HU", "IE", "IS", "IT", "LI", "LT", "LU", "LV", "MC", "MD", "ME", "MK", "MT", "NL", "NO", "PL", "PT",
          "RO", "RS", "SE", "SI", "SK", "SM", "UA", "UK"}
# Codici ISO a due lettere accettati quando la localita' finisce con ", XX" (SmartRecruiters).
ISO_COUNTRIES = EUROPE | set(
    "AE AF AG AI AM AO AR AS AU AW AZ BB BD BF BH BI BJ BM BN BO BR BS BT BW BY BZ CA CD CF CG CI CK CL CM CN CO CR CU "
    "CV DJ DM DO DZ EC EG ER ET FJ GA GB GD GE GH GM GN GQ GT GU GW GY HK HN HT ID IL IN IQ IR JM JO JP KE KG KH KR KW "
    "KZ LA LB LK LR LS LY MA MG ML MM MN MO MR MU MV MW MX MY MZ NA NE NG NI NP NZ OM PA PE PG PH PK PR PS PY QA RU RW "
    "SA SC SD SG SL SN SO SR SV SY TH TJ TM TN TR TT TW TZ UG US UY UZ VE VN ZA ZM ZW".split())


IT_COUNTRY = {"UK": "Regno Unito", "DE": "Germania", "FR": "Francia", "IT": "Italia", "ES": "Spagna", "PT": "Portogallo", "NL": "Paesi Bassi",
              "BE": "Belgio", "AT": "Austria", "CH": "Svizzera", "PL": "Polonia", "CZ": "Repubblica Ceca", "HU": "Ungheria", "RO": "Romania",
              "SE": "Svezia", "NO": "Norvegia", "DK": "Danimarca", "FI": "Finlandia", "IE": "Irlanda", "GR": "Grecia", "TR": "Turchia",
              "US": "Stati Uniti", "CA": "Canada", "MX": "Messico", "BR": "Brasile", "AR": "Argentina", "CN": "Cina", "JP": "Giappone",
              "KR": "Corea del Sud", "IN": "India", "MY": "Malesia", "SG": "Singapore", "TH": "Thailandia", "AU": "Australia", "ZA": "Sudafrica",
              "EG": "Egitto", "AE": "Emirati Arabi Uniti", "SA": "Arabia Saudita", "RU": "Russia", "UA": "Ucraina"}


# Codici ISO a tre lettere come prefisso della sede ("COL - Cundinamarca - Bogota", MSD): -> codice a due lettere del sito
ISO3 = dict(zip("COL ARG CHL PER MEX BRA USA CAN CHN JPN KOR IND AUS MYS THA SGP PHL IDN VNM TWN HKG ZAF EGY ISR ARE SAU TUR RUS ITA FRA DEU ESP GBR NLD BEL CHE AUT POL CZE HUN ROU IRL PRT SWE NOR DNK FIN GRC SVK SVN HRV BGR LTU LVA EST UKR SRB LUX NZL ECU URY CRI PAN DOM GTM".split(),
                "CO AR CL PE MX BR US CA CN JP KR IN AU MY TH SG PH ID VN TW HK ZA EG IL AE SA TR RU IT FR DE ES UK NL BE CH AT PL CZ HU RO IE PT SE NO DK FI GR SK SI HR BG LT LV EE UA RS LU NZ EC UY CR PA DO GT".split()))


def guess_country(location, fallback="", iso=False):
    """Paese dalla localita'. iso=True: accetta anche il codice a due lettere finale (", US", ", GB")."""
    if re.search(r"\b(?:prague|praha)\b", location or "", re.IGNORECASE):   # sedi di Praga con codice paese errato (es. "Prague, GB")
        return "CZ"
    if iso and ";" in (location or ""):   # piu' sedi nella stessa stringa ("Basel, CH; Stamford, US"): vale una sede europea, se c'e'
        codes = [c for c in (guess_country(p, iso=True) for p in location.split(";")) if c]
        return next((c for c in codes if c in EUROPE), codes[-1] if codes else fallback)
    if iso:
        bare = (location or "").strip().upper()
        if re.fullmatch(r"[A-Z]{2}", bare) and bare in ISO_COUNTRIES:   # sede che e' solo il codice paese (es. "SG")
            return "UK" if bare == "GB" else bare
        for code in reversed(re.findall(r",\s*([A-Za-z]{2})\s*(?=,|;|$)", location or "")):
            code = code.upper()
            if code in ISO_COUNTRIES:
                return "UK" if code == "GB" else code
    m3 = re.match(r"\s*([A-Z]{3})\s+-\s", location or "")
    if m3 and m3.group(1) in ISO3:
        return ISO3[m3.group(1)]
    for code, pat in COUNTRY_HINTS:
        if re.search(pat, location or "", re.IGNORECASE):
            return code
    for code, name in IT_COUNTRY.items():   # nomi italiani dei paesi (es. "Milton Keynes, Regno Unito")
        if re.search(rf"\b{re.escape(name)}\b", location or "", re.IGNORECASE):
            return code
    return fallback


LEVEL_RULES = [
    ("Head", re.compile(r"\bhead\b|vice president|\bvp\b|chief|\bcdo\b|\bcio\b", re.IGNORECASE)),
    ("Director", re.compile(r"director|direttore", re.IGNORECASE)),
    ("Lead", re.compile(r"\blead\b|\bleader\b|principal|\bstaff\b|responsabile", re.IGNORECASE)),
    ("Manager", re.compile(r"manager", re.IGNORECASE)),
    ("Senior", re.compile(r"senior|\bsr\b", re.IGNORECASE)),
]


def guess_level(title):
    """Livello dal titolo, nell'ordine Head > Director > Lead > Manager > Senior. Vuoto se non indicato."""
    for label, pat in LEVEL_RULES:
        if pat.search(title or ""):
            return label
    return ""


_CODES = "EUROS?|EUR|GBP|USD|CHF|PLN|zł|zl|CZK|HUF|RON|SEK|NOK|DKK|BGN|INR|AUD|CAD|JPY|CNY|BRL|MXN|ZAR|SGD"
_CUR = rf"(?:€|£|(?<![A-Za-z])(?:CA|US|AU|SG|NZ)\$|\$|(?<![A-Za-z])(?:{_CODES})(?![A-Za-z]))"
_SEP = "[.,'\u2019\u02bc`\u202f\u00a0 ]"   # separatori delle migliaia: . , ' ’ spazio (anche non separabile)
_NUM = rf"\d{{1,3}}(?:{_SEP}\d{{3}})+(?:[.,]\d{{1,2}}(?!\d))?|\d{{1,3}}(?:\.\d)?\s?[kK]\b|\d{{5,6}}(?:[.,]\d{{1,2}}(?!\d))?"
RANGE_RE = re.compile(
    rf"({_CUR})?\s*({_NUM}|\d{{1,3}}(?=\s*(?:{_CUR})?\s*[-–—]\s*(?:{_CUR})?\s*\d{{1,3}}(?:\.\d)?\s?[kK]\b))\s*({_CUR})?(?:\s*[-–—]\s*|\s+(?:to|and|a|e|et|à|und|bis|y)\s+)({_CUR})?\s*({_NUM})\s*({_CUR})?",
    re.IGNORECASE)
SALARY_WORD_RE = re.compile(r"(RAL|salary|salario|stipendio|retribuzione|compensation|pay range|gross annual|salaire|r[ée]mun[ée]ration|gehalt|verg[üu]tung)", re.IGNORECASE)
SINGLE_RAL_RE = re.compile(rf"\bRAL\b\D{{0,20}}({_CUR})?\s*({_NUM})", re.IGNORECASE)
# importo unico dichiarato come "Indicative Starting Salary: 55.000€", "Minimum Gross Annual Salary: € 60.000", "Minimum annual salary: €36.000,00"
SINGLE_SAL_RE = re.compile(
    rf"\b(?:salary|salaire|compensation|retribuzione|stipendio|compenso|RAL|pay)\b[^\d€£$]{{0,90}}?({_CUR})?\s*({_NUM})\s*({_CUR})?",
    re.IGNORECASE)
CUR_SYMBOL = {"EUR": "€", "GBP": "£", "USD": "$", "CHF": "CHF "}


def _amount(token):
    t = token.strip().lower()
    if t.endswith("k"):
        return round(float(t[:-1].strip()) * 1000)
    t = re.sub(r"[.,]\d{1,2}$", "", t)  # decimali (es. "31.053,60")
    return int(re.sub(_SEP, "", t))


def _cur_symbol(code):
    code = (code or "€").upper()
    code = {"EURO": "EUR", "EUROS": "EUR", "CA$": "CAD", "US$": "USD", "AU$": "AUD", "SG$": "SGD", "NZ$": "NZD", "ZŁ": "PLN", "ZL": "PLN"}.get(code, code)
    return CUR_SYMBOL.get(code, code)


MONTHLY_RE = re.compile(r"per month|monthly|/\s?month|a month|al mese|mensil|miesi[ęe]cz|pro monat|monatlich|par mois|mensuel|per maand|/\s?mo\b", re.IGNORECASE)


def extract_ral(text):
    """Cerca nel testo un intervallo di retribuzione annua (es. '€40-50k') solo se c'e' una valuta o la parola RAL/salary.
    Restituisce '' se non trova nulla di plausibile: in molti annunci italiani la RAL non c'e'."""
    for m in RANGE_RE.finditer(text or ""):
        cur = m.group(1) or m.group(3) or m.group(4) or m.group(6)
        near = SALARY_WORD_RE.search((text or "")[max(0, m.start() - 60):m.start()])
        if not cur and not near:
            continue
        try:
            lo, hi = _amount(m.group(2)), _amount(m.group(5))
        except ValueError:
            continue
        if lo < 1000 <= hi and re.search(r"[kK]\s*$", m.group(5)):
            lo *= 1000      # "9-22k": la k vale anche per il primo numero
        around = (text or "")[max(0, m.start() - 60):m.end() + 60]
        monthly = bool(MONTHLY_RE.search(around))  # importi mensili: si segnano con "/m" e si portano ad anno nella conversione
        if not monthly and _cur_symbol(cur) == "PLN" and 1000 <= lo and hi <= 60000:
            monthly = True      # in Polonia "9-22k zl gross" e' al mese (annuo sarebbe sopra 60k)
        if (1000 if monthly else 15000) <= lo <= hi <= 600000 and hi <= lo * 3:
            sym = _cur_symbol(cur)
            if monthly:   # importi mensili: un decimale (2,1-2,7k), altrimenti x12 dopo l'arrotondamento sbaglia di migliaia
                f1 = lambda v: re.sub(r"\.0$", "", f"{v / 1000:.1f}")
                return f"{sym}{f1(lo)}–{f1(hi)}k/m"
            return f"{sym}{round(lo / 1000)}–{round(hi / 1000)}k"
    for m in SINGLE_SAL_RE.finditer(text or ""):
        cur = m.group(1) or m.group(3)
        if not cur:
            continue
        try:
            v = _amount(m.group(2))
        except ValueError:
            continue
        if 15000 <= v <= 600000 and not MONTHLY_RE.search((text or "")[m.start():m.end() + 40]):
            return f"{_cur_symbol(cur)}{round(v / 1000)}k"
        if 1000 <= v <= 20000 and MONTHLY_RE.search((text or "")[m.end():m.end() + 25]):   # "Starting salary from: 3 800 EUR brutto / Month" (Dell Slovacchia)
            return f"{_cur_symbol(cur)}{re.sub(r'[.]0$', '', f'{v / 1000:.1f}')}k/m"
    m = SINGLE_RAL_RE.search(text or "")
    if m:
        try:
            v = _amount(m.group(2))
        except ValueError:
            return ""
        if 15000 <= v <= 600000:
            sym = _cur_symbol(m.group(1))
            return f"{sym}{round(v / 1000)}k"
    return ""


RAL_GREEN_K = 75   # sopra: verde
RAL_RED_K = 60     # sotto: rosso; in mezzo: giallo (valore centrale dell'intervallo, in migliaia, senza convertire la valuta)


FX_RATES = {}   # unita' di valuta per 1 EUR (tassi di riferimento BCE del giorno), riempito in main()
FX_DATE = ""


def load_fx():
    """Tassi di cambio BCE del giorno (eurofxref-daily.xml). Se non raggiungibili, nessuna conversione e un avviso."""
    global FX_DATE
    try:
        xml = get_text("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", ua="bi-job-board/1.0", limit=200_000)
        FX_RATES.update({c: float(r) for c, r in re.findall(r"currency=['\"]([A-Z]{3})['\"]\s+rate=['\"]([\d.]+)['\"]", xml)})
        m = re.search(r"time=['\"](\d{4}-\d{2}-\d{2})['\"]", xml)
        FX_DATE = m.group(1) if m else ""
    except Exception as exc:
        WARNINGS.append(f"Cambi BCE non disponibili ({exc}): RAL in valuta estera non convertite")


_SYMBOL_CODE = {"£": "GBP", "$": "USD", "CHF ": "CHF"}


def ral_to_eur(ral):
    """Converte una RAL come 'PLN19–35k' o 'PLN2–3k/m' in euro annui con il cambio del giorno.
    Restituisce (testo, nota). Gli importi in euro restano com'erano; senza tasso la RAL resta in valuta originale."""
    m = re.match(r"^(\D*?)(\d+(?:\.\d)?)(?:–(\d+(?:\.\d)?))?k(/m)?$", ral or "")
    if not m:
        return ral, ""
    sym, lo, hi, monthly = m.group(1), float(m.group(2)), m.group(3), bool(m.group(4))
    code = _SYMBOL_CODE.get(sym) or sym.strip().upper()
    if code in ("€", "EUR", "") and not monthly:
        return ral, ""
    rate = 1.0 if code in ("€", "EUR", "") else FX_RATES.get(code)
    if not rate:
        return ral, ""
    lo_e, hi_e = lo / rate, (float(hi) if hi else lo) / rate
    note_mult = ""
    # importo mensile (dichiarato, o implicito: in euro sarebbe troppo basso per essere annuo)
    if monthly or hi_e < 15:
        lo_e, hi_e, note_mult = lo_e * 12, hi_e * 12, " al mese x 12"
    rng = f"{round(lo_e)}–{round(hi_e)}k" if hi else f"{round(lo_e)}k"
    orig = f"{lo:g}–{float(hi):g}k" if hi else f"{lo:g}k"
    note = f"{orig} {code}{note_mult} = circa €{rng} annui"
    if code not in ("€", "EUR", ""):
        note += f" (cambio BCE del {FX_DATE})" if FX_DATE else " (cambio BCE)"
    return f"€{rng}", note


def ral_color(ral):
    nums = [int(x) for x in re.findall(r"\d+", ral or "")]
    if not nums:
        return ""
    mid = sum(nums) / len(nums)
    return "green" if mid > RAL_GREEN_K else ("red" if mid < RAL_RED_K else "yellow")


def parse_mode(value):
    """Normalizza il campo 'workplace' di un ATS in Remote / Hybrid / Onsite (None se non dice nulla)."""
    v = (value or "").lower()
    if "hybrid" in v or "flex" in v:
        return "Hybrid"
    if "remote" in v:
        return "Remote"
    if re.search(r"on.?site|office|in.?person", v):
        return "Onsite"
    return None


REMOTE_FULL_RE = re.compile(r"(?:fully|100%|full)[\s\-]*remote|remote[\s\-]*first|completamente da remoto|"
                            r"full smart.?working|work from anywhere", re.IGNORECASE)
HYBRID_RE = re.compile(r"hybrid|ibrid", re.IGNORECASE)
ONSITE_RE = re.compile(r"on.?site (?:role|position|job|work|basis)|work(?:ing)? on.?site|fully on.?site|100% on.?site|"
                       r"office.based|in presenza|presenza in sede|lavoro in sede", re.IGNORECASE)
_DAYS = r"(\d)\s*(?:days?|giorni|gg)(?:\s*(?:per|a|alla|/)\s*(?:week|settimana))?\s*(?:of\s+|di\s+)?"
DAYS_REMOTE_RE = re.compile(_DAYS + r"(?:remote|from home|smart.?working|work(?:ing)? from home|wfh|da remoto)", re.IGNORECASE)
DAYS_REMOTE_SHORT_RE = re.compile(r"(\d)\s+(?:da remoto|in remoto|in smart.?working)", re.IGNORECASE)
DAYS_OFFICE_RE = re.compile(_DAYS + r"(?:in the office|in office|in sede|in ufficio|on.?site|presso)", re.IGNORECASE)


def work_mode_from_text(text):
    """Dal testo: (modalita', giorni da remoto, giorni ricavati?). Se sono indicati solo i giorni in ufficio,
    i giorni da remoto sono 5 meno quelli (settimana di 5 giorni): in quel caso il terzo valore e' True."""
    text = text or ""
    m = DAYS_REMOTE_RE.search(text) or DAYS_REMOTE_SHORT_RE.search(text)
    if m and 1 <= int(m.group(1)) <= 4:
        return "Hybrid", int(m.group(1)), False
    m = DAYS_OFFICE_RE.search(text)
    if m and 1 <= int(m.group(1)) <= 4:
        return "Hybrid", 5 - int(m.group(1)), True
    if REMOTE_FULL_RE.search(text):
        return "Remote", None, False
    if HYBRID_RE.search(text):
        return "Hybrid", None, False
    if ONSITE_RE.search(text):
        return "Onsite", None, False
    return None, None, False


def decide_mode(job, body):
    """Priorita': campo dell'ATS > campo del dettaglio > localita' 'remote' > testo. Restituisce (modalita', giorni, ricavati, fonte)."""
    t_mode, days, derived = work_mode_from_text(body)
    mode, src = job.get("mode_raw"), "ATS"
    if not mode:
        mode, src = job.get("detail_mode"), "ATS"
    if not mode and job.get("remote"):
        mode, src = "Remote", "località"
    if not mode and t_mode:
        mode, src = t_mode, "testo"
    if not mode:
        return None, None, False, ""
    if mode != "Hybrid":
        days, derived = None, False
    return mode, days, derived, src


def strip_html(s):
    s = html.unescape(s or "")
    s = re.sub(r"data:[\w/+.\-]+;base64,[A-Za-z0-9+/=]+", " ", s)   # immagini incorporate (Siemens): riempivano il testo e nascondevano la sede
    s = re.sub(r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>", " ", s, flags=re.S | re.I)  # il codice delle pagine non e' testo dell'annuncio
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


RETRY_STATUS = (429, 503)   # rate limit / servizio momentaneamente non disponibile
MAX_ATTEMPTS = 5            # tentativi totali per richiesta
BACKOFF_SECONDS = 10        # attesa iniziale; raddoppia a ogni tentativo (10, 20, 40, 80s)
WORKDAY_MAX_OFFSET = 100   # al massimo 100 risultati per ricerca (i titoli BI sono in cima per rilevanza)
WORKDAY_DETAIL_PAUSE = 1.2  # pausa tra due dettagli Workday (si leggono uno alla volta)
WORKDAY_PARALLEL = 2        # siti Workday scaricati insieme
WORKDAY_RETRY_WAIT = 180    # pausa prima del secondo passaggio sulle aziende in 429 (secondi)
WORKDAY_RETRY_GAP = 20      # pausa tra due aziende nel secondo passaggio
WORKDAY_RETRY_BUDGET = 30 * 60  # tempo massimo del secondo passaggio (secondi)
WORKDAY_RETRY_MAX_BAD = 4   # ci si ferma dopo tanti fallimenti di fila nel secondo passaggio
WORKDAY_PAUSE = 1.5         # pausa tra due pagine Workday consecutive


def open_with_retry(req, attempts=None, timeout=25):
    """Apre la richiesta con retry su 429/503: rispetta Retry-After, altrimenti backoff esponenziale."""
    delay = BACKOFF_SECONDS
    attempts = attempts or MAX_ATTEMPTS
    for attempt in range(1, attempts + 1):
        try:
            try:
                return urllib.request.urlopen(req, timeout=timeout)
            except urllib.error.URLError as exc:
                import tlsfix
                if not tlsfix.is_chain_error(exc):
                    raise
                return tlsfix.urlopen_fixed(req)   # catena incompleta: intermedio da AIA, verifica sempre attiva
        except (TimeoutError, socket.timeout) as exc:
            if attempt >= min(attempts, 3):
                raise
            print(f"[retry] {req.full_url}: timeout, nuovo tentativo ({attempt})", file=sys.stderr)
            time.sleep(5)
        except urllib.error.HTTPError as exc:
            if exc.code not in RETRY_STATUS or attempt == attempts:
                raise
            wait = delay
            retry_after = exc.headers.get("Retry-After") if exc.headers else None
            if retry_after and retry_after.isdigit():
                wait = max(wait, int(retry_after))
            print(f"[retry] {req.full_url}: HTTP {exc.code}, nuovo tentativo tra {wait}s "
                  f"({attempt}/{attempts - 1})", file=sys.stderr)
            time.sleep(wait)
            delay *= 2


# Workday respinge con 429 lo User-Agent da script: per le sue richieste si usa uno da browser.
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0.0.0 Safari/537.36")


def get_json(url, ua="bi-job-board/1.0", attempts=None):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with open_with_retry(req, attempts) as resp:
        return json.load(resp)


def get_json_h(url, headers, attempts=None):
    """GET JSON con intestazioni proprie (la stessa richiesta che fa la pagina pubblica)."""
    req = urllib.request.Request(url, headers=headers)
    with open_with_retry(req, attempts) as resp:
        return json.load(resp)


def get_text(url, ua=None, limit=1_500_000, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": ua or BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"})
    with open_with_retry(req, timeout=timeout) as resp:
        try:
            data = resp.read(limit)
        except http.client.IncompleteRead as exc:   # risposta troncata dal server: si usa la parte arrivata (di solito basta)
            data = exc.partial
        return data.decode("utf-8", errors="replace")


SF_JOB_RE = re.compile(r"/job/([^/?#]+)/(\d+)/?(?:[?#]|$)")
SF_PAGE_PAUSE = 0.3
SF_MAX_PAGES = 80


def _meta(html_text, name):
    m = re.search(r'<meta[^>]+(?:property|name)="%s"[^>]*content="([^"]*)"' % re.escape(name), html_text, re.I)
    return html.unescape(m.group(1)).strip() if m else ""


def _itemprop(html_text, name):
    for tag in re.findall(r'<[^>]*itemprop="%s"[^>]*>' % re.escape(name), html_text, re.I):
        m = re.search(r'content="([^"]*)"', tag)
        if m and m.group(1).strip():
            return html.unescape(m.group(1)).strip()
    return ""


def parse_sf_page(html_text):
    """Pagina annuncio SuccessFactors (Career Site Builder): titolo, localita', data, testo."""
    title = _meta(html_text, "og:title")
    if not title:
        m = re.search(r"<title>(.*?)</title>", html_text, re.S)
        title = re.sub(r"\s*Job Details\s*\|.*$", "", html.unescape(m.group(1)).strip()) if m else ""
    day = ""
    raw_date = _itemprop(html_text, "datePosted")
    try:
        day = datetime.datetime.strptime(raw_date, "%a %b %d %H:%M:%S UTC %Y").date().isoformat()
    except ValueError:
        day = raw_date[:10] if re.match(r"\d{4}-\d{2}-\d{2}", raw_date) else ""
    i = html_text.find('class="jobdescription"')
    body = strip_html(html_text[i:i + 20000]) if i >= 0 else ""
    location = _itemprop(html_text, "streetAddress")
    if not location:
        parts = [_itemprop(html_text, k) for k in ("addressLocality", "addressCountry")]
        location = ", ".join(x for x in parts if x)
    if not location:
        m = re.search(r'class="[^"]*jobGeoLocation[^"]*"[^>]*>\s*([^<]{2,120})<', html_text)
        location = html.unescape(m.group(1)).strip() if m else ""
    return {"title": title, "location": location, "date": day, "text": body}


def fetch_successfactors(company):
    """Sitemap con tutti gli annunci; si aprono solo le pagine il cui titolo (nell'indirizzo) passa il filtro BI."""
    base = f"https://{company['token']}"
    urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", get_text(base + "/sitemap.xml", limit=company.get("sf_limit", 1_500_000), timeout=company.get("sf_timeout", 25)))
    if urls and all(u.endswith(".xml") or "sitemap" in u for u in urls[:5]):      # indice di sitemap
        children, urls = urls[:5], []
        for ch in children:
            urls += re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", get_text(ch))
    prefixes = {}
    for u in urls:
        seg = urllib.parse.urlsplit(u).path.strip("/").split("/")[0]
        key = seg if seg != "job" else "(radice)"
        prefixes[key] = prefixes.get(key, 0) + 1
    print(f"[sf] {company['name']}: {len(urls)} indirizzi in sitemap, per prefisso: {prefixes}", file=sys.stderr)
    if company.get("url_contains"):
        urls = [u for u in urls if company["url_contains"] in u]
        print(f"[sf] {company['name']}: {len(urls)} indirizzi con '{company['url_contains']}'", file=sys.stderr)
    jobs = []
    for raw_url in urls:
        m = SF_JOB_RE.search(raw_url)
        if m:
            slug = html.unescape(urllib.parse.unquote(m.group(1))).replace("-", " ")
            jobs.append((html.unescape(raw_url), slug, m.group(2),
                         bool(TITLE_RE.search(slug)) and not EXCLUDE_RE.search(slug)))
    limit = company.get("max_pages", SF_MAX_PAGES)
    candidates = sum(1 for j in jobs if j[3])
    if candidates > limit:
        WARNINGS.append(f"{company['name']}: aperte solo {limit} pagine su {candidates} candidate")
    out, opened, no_loc_logged = [], 0, 0
    for url, slug, job_id, passes in jobs:
        job = {"title": slug, "location": "", "date": "", "text": ""}
        if passes and opened < limit:
            opened += 1
            try:
                page = get_text(url)
                job.update({k: v for k, v in parse_sf_page(page).items() if v})
                if not job["location"] and no_loc_logged < 3:
                    no_loc_logged += 1
                    hints = re.findall(r'(?:itemprop="(?:streetAddress|addressLocality|addressCountry|addressRegion)"[^>]*>'
                                       r'|class="[^"]*(?:jobGeoLocation|job-location|jobLocation)[^"]*"[^>]*>[^<]{0,80})', page)[:6]
                    print(f"[sf-loc] {company['name']} {slug}: sede vuota; indizi: {hints}", file=sys.stderr)
            except Exception as exc:
                print(f"[detail] {company['name']} {slug}: {exc}", file=sys.stderr)
                DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            time.sleep(SF_PAGE_PAUSE)
        out.append(norm(company, job["title"], job["location"], url, job["date"],
                        REMOTE_RE.search(job["location"]), req_id=job_id, text=job["text"], ats_id=job_id))
    return out


LISTING_JOB_RE = re.compile(r'href="(/job/([^"/?#]+)/([^"/?#]+)/([^"/?#]+))"')
LISTING_MAX_PAGES = 200


def fetch_listing(company):
    """Elenco annunci in HTML con paginazione ?page=N; il paese e' nell'indirizzo (/job/<marchio>/<paese>/<titolo>).
    Si aprono solo gli annunci il cui titolo (nell'indirizzo) passa il filtro BI."""
    base = f"https://{company['token']}"
    path = company.get("listing_path", "/job-listing")
    found, seen_urls = [], set()
    for n in range(company.get("listing_pages", LISTING_MAX_PAGES)):
        page = get_text(f"{base}{path}?" + company.get("listing_query", "page={n}").format(n=n))
        new = []
        for m in LISTING_JOB_RE.findall(page):
            if m[0] not in seen_urls:        # lo stesso annuncio compare piu' volte nella stessa pagina
                seen_urls.add(m[0])
                new.append(m)
        if not new:
            break
        found.extend(new)
        time.sleep(SF_PAGE_PAUSE)
    else:
        WARNINGS.append(f"{company['name']}: elenco letto solo fino a {n + 1} pagine (tetto)")
    print(f"[listing] {company['name']}: {len(found)} annunci in elenco", file=sys.stderr)
    out, opened = [], 0
    limit = company.get("max_pages", SF_MAX_PAGES)
    for rel, brand, country, slug in found:
        title = html.unescape(urllib.parse.unquote(slug)).replace("-", " ")
        location = html.unescape(urllib.parse.unquote(country)).replace("-", " ").title()
        text, date = "", ""
        if TITLE_RE.search(title) and not EXCLUDE_RE.search(title) and opened < limit:
            opened += 1
            try:
                page = get_text(base + rel)
                m = re.search(r"<title>(.*?)</title>", page, re.S)
                if m and m.group(1).strip():
                    title = html.unescape(m.group(1)).strip()
                i = page.lower().find("<h1")
                text = strip_html(page[i:i + 25000]) if i >= 0 else ""
            except Exception as exc:
                print(f"[detail] {company['name']} {title}: {exc}", file=sys.stderr)
                DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            time.sleep(SF_PAGE_PAUSE)
        out.append(norm(company, title, location, base + rel, date, REMOTE_RE.search(location),
                        req_id=f"{brand}/{country}/{slug}", text=text, ats_id=slug))
    return out


def norm(company, title, location, url, updated, remote, req_id=None, text="", detail_url=None, ats_id=None,
         mode=None):
    return {
        "company": company["name"],
        "domain": company.get("domain", ""),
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
        "mode_raw": mode,          # Remote / Hybrid / Onsite se l'ATS lo dice in un campo
        "ats": company["ats"],
    }


def fetch_sf_xml(company):
    """SuccessFactors classico (RCM): feed XML con tutti gli annunci e il testo, `career?company=X&career_ns=job_listing_summary&resultType=XML`.
    token = host (es. career5.successfactors.eu), `sf_company` = codice azienda. Il feed da' titolo, ReqId, testo e filtri
    (Country, Function, ...) ma non data ne' indirizzo dell'annuncio: l'indirizzo si costruisce dal ReqId."""
    host, code = company["token"], company["sf_company"]
    raw = get_text(f"https://{host}/career?company={urllib.parse.quote(code)}&career_ns=job_listing_summary&resultType=XML",
                   ua=BROWSER_UA, limit=company.get("sf_limit", 8_000_000), timeout=company.get("sf_timeout", 25))
    if len(raw) >= company.get("sf_limit", 8_000_000) - 100_000:
        WARNINGS.append(f"{company['name']}: feed XML troncato al limite di lettura (annunci in coda non letti)")

    def val(block, tag):
        m = re.search(r"<%s>(.*?)</%s>" % (tag, tag), block, re.S)
        if not m:
            return ""
        v = re.sub(r"^\s*<!\[CDATA\[(.*?)\]\]>\s*$", r"\1", m.group(1), flags=re.S)
        return v.strip()

    out = []
    # lettura con espressioni regolari: il feed puo' contenere caratteri non validi per un parser XML
    for m in re.finditer(r"<Job>(.*?)</Job>", raw, re.S):
        block = m.group(1)
        title = html.unescape(val(block, "JobTitle")).strip()
        req = val(block, "ReqId")
        if not title or not req:
            continue
        # sede: campi "filterN" o "mfieldN" con etichetta di citta' o paese (es. "Country / Location", "Job Location(s)-City"),
        # piu' l'eventuale elemento <Location>; citta' prima del paese
        cities, countries = [], []
        for lab, v in re.findall(r"<(?:m?field|filter)\d+>\s*<label>(.*?)</label>\s*<value>(.*?)</value>", block, re.S):
            lab = html.unescape(lab).strip().lower()
            v = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", v)).strip()
            if not v:
                continue
            if re.search(r"\bcity\b|citt|stadt|ville|ciudad|\bsede\b|\bplace\b", lab):
                cities.append(v)
            elif re.search(r"country|region|location|paese|\bland\b|pays|pa[ií]s", lab):
                countries.append(v)
        plain_loc = html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", val(block, "Location"))).strip()
        loc = list(dict.fromkeys(cities + countries + ([plain_loc] if plain_loc else [])))
        url = f"https://{host}/career?career_ns=job_listing&company={urllib.parse.quote(code)}&career_job_req_id={req}"
        out.append(norm(company, title, ", ".join(loc), url, "", False, req_id=req,
                        text=strip_html(val(block, "Job-Description"))))
    if not out:
        WARNINGS.append(f"{company['name']}: il feed XML non contiene annunci")
    return out


QUERIES = ("business intelligence", "power bi", "analytics", "insights")
MAX_RESULTS = 100  # per ricerca: i titoli BI sono in cima per rilevanza


def _iso_date_ts(ts):
    try:
        return datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError):
        return ""


def fetch_oracle(company):
    """Oracle Recruiting Cloud: API REST pubblica `hcmRestApi/.../recruitingCEJobRequisitions`.
    token = host, `site` = codice sito (es. CX_1). Il dettaglio (testo) si legge a parte."""
    host, site = company["token"], company["site"]
    out, seen_ids = [], set()
    for query in company.get("queries", QUERIES):
        offset = 0
        while offset < MAX_RESULTS:
            url = (f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true"
                   f"&expand=requisitionList.secondaryLocations&finder=findReqs%3BsiteNumber={site},limit=25,offset={offset},"
                   f"keyword=%22{urllib.parse.quote(query)}%22,sortBy=POSTING_DATES_DESC")
            data = get_json(url, ua=BROWSER_UA)
            time.sleep(0.5)
            item = (data.get("items") or [{}])[0]
            reqs = item.get("requisitionList") or []
            for r in reqs:
                rid = str(r.get("Id") or "")
                if not rid or rid in seen_ids:
                    continue
                seen_ids.add(rid)
                loc = r.get("PrimaryLocation") or ""
                cc = r.get("PrimaryLocationCountry") or ""
                if cc and not re.search(r",\s*%s\s*$" % re.escape(cc), loc):
                    loc = f"{loc}, {cc}" if loc else cc
                out.append(norm(company, r.get("Title"), loc,
                                f"https://{host}/hcmUI/CandidateExperience/en/sites/{site}/job/{rid}",
                                (r.get("PostedDate") or "")[:10], False, req_id=rid, text="",
                                detail_url=(f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails"
                                            f"?expand=all&onlyData=true&finder=ById%3BId=%22{rid}%22,siteNumber={site}"),
                                mode=parse_mode(r.get("WorkplaceType"))))
            offset += 25
            if not reqs or offset >= (item.get("TotalJobsCount") or 0):
                break
    return out


def fetch_eightfold(company):
    """Eightfold (sito carriere "PCSX"): `/api/pcsx/search`. token = host, `ef_domain` = dominio dell'azienda."""
    host, dom = company["token"], company["ef_domain"]
    out, seen_ids = [], set()
    for query in company.get("queries", QUERIES):
        start = 0
        while start < MAX_RESULTS:
            if company.get("ef_api") == "apply":   # vecchia API pubblica `apply/v2/jobs` (Teva, Netflix: la `pcsx` risponde 403)
                data = get_json(f"https://{host}/api/apply/v2/jobs?domain={urllib.parse.quote(dom)}&query={urllib.parse.quote(query)}"
                                f"&start={start}&num=10&sort_by=relevance", ua=BROWSER_UA)
                d = {"positions": data.get("positions") or [], "count": data.get("count") or 0}
            else:
                data = get_json(f"https://{host}/api/pcsx/search?domain={urllib.parse.quote(dom)}&query={urllib.parse.quote(query)}"
                                f"&location=&start={start}&sort_by=relevance", ua=BROWSER_UA)
                d = data.get("data") or {}
            time.sleep(company.get("pause", 0.5))
            positions = d.get("positions") or []
            for r in positions:
                pid = str(r.get("id") or "")
                if not pid or pid in seen_ids:
                    continue
                seen_ids.add(pid)
                locs = r.get("standardizedLocations") or r.get("locations") or []
                # piu' sedi: si preferisce quella europea (il codice paese e' l'ultimo pezzo, es. "Lisbon, Lisbon, PT")
                pick = next((x for x in locs if guess_country(x, iso=True) in EUROPE), locs[0] if locs else (r.get("location") or ""))
                apply_api = company.get("ef_api") == "apply"
                purl = r.get("positionUrl") or ("" if apply_api else "/careers/job/" + pid)
                if apply_api:
                    purl = r.get("canonical_positionUrl") or f"https://{host}/careers/job/{pid}"
                out.append(norm(company, r.get("name"), pick, purl if purl.startswith("http") else f"https://{host}{purl}",
                                _iso_date_ts(r.get("postedTs") or r.get("t_create")), False, req_id=str(r.get("displayJobId") or r.get("display_job_id") or pid),
                                detail_url=(f"https://{host}/api/apply/v2/jobs/{pid}?domain={urllib.parse.quote(dom)}" if apply_api else
                                            f"https://{host}/api/pcsx/position_details?position_id={pid}&domain={urllib.parse.quote(dom)}&hl=en"),
                                mode=parse_mode(r.get("workLocationOption"))))
            start += 10
            if not positions or start >= (d.get("count") or 0):
                break
    return out


def fetch_avature(company):
    """Portali Avature (Siemens, Coca-Cola HBC): pagina di ricerca `<host><av_path>/SearchJobs/<parola>` con elenco server-side.
    Parametri in COMPANIES: token = host, `av_path` (es. /en_US/externaljobs), `av_offset` (nome del parametro di paginazione:
    folderOffset su Siemens, jobOffset su Coca-Cola HBC), `av_page` (annunci per pagina, 6 su Siemens), `max_pages`.
    Dall'elenco si ricavano id, titolo, sede e data; la pagina di dettaglio si apre solo per i titoli BI."""
    host, base = company["token"], company.get("av_path", "/en_US/careers")
    off_param, step = company.get("av_offset", "folderOffset"), company.get("av_page", 6)
    seen, cands = set(), []
    for query in ((None,) if company.get("av_list") else company.get("queries", ("business intelligence", "power bi", "data analyst", "analytics", "reporting"))):
        for page_no in range(company.get("max_pages", 8)):
            if query is None:   # `av_list`: pagina elenco completo (es. Enel: /JobOpenings), senza ricerca per parola chiave
                url = f"https://{host}{base}/{company['av_list']}?jobRecordsPerPage={step}"
            else:
                url = f"https://{host}{base}/SearchJobs/{urllib.parse.quote(query)}?jobRecordsPerPage={step}"
            if page_no:
                url += f"&{off_param}={page_no * step}"
            page = get_text(url, ua=BROWSER_UA, limit=1_500_000)
            anchors = [m for m in re.finditer(r'<a[^>]+href="([^"]*/(?:JobDetail|ProjectDetail)/[^"?]*?(\d+))(?:\?[^"]*)?"[^>]*>(.*?)</a>', page, re.S)
                       if "twitter.com" not in m.group(1) and strip_html(m.group(3)).strip()]
            new = 0
            for i, m in enumerate(anchors):
                jid = m.group(2)
                if jid in seen:
                    continue
                seen.add(jid)
                new += 1
                title = html.unescape(strip_html(m.group(3))).strip()
                nxt = next((x for x in anchors[i + 1:] if x.group(2) != jid), None)  # salta i collegamenti doppi allo stesso annuncio
                end = nxt.start() if nxt else m.end() + 1500
                raw = page[m.end():min(end, m.end() + 6000)]
                chunk = html.unescape(strip_html(raw))
                locs = [html.unescape(strip_html(x)).strip() for x in re.findall(r'class="list-item-location\d*"[^>]*>(.*?)</span>', raw, re.S)]
                loc = " | ".join(dict.fromkeys(x for x in locs if x)) or re.split(r"\s*[\u2022\u00b7|]\s*|\s+Job ID", chunk.strip(), 1)[0].strip(" ,")
                if company.get("av_loc_text"):  # Siemens: citta', regione e paese stanno nel testo prima di "Job ID"
                    lt = re.split(r"\s*[\u2022\u00b7]\s*|\s+Job ID", chunk.strip(), 1)[0].strip(" ,")
                    if lt and len(lt) < 140:
                        loc = lt
                dm = re.search(r"Date posted:\s*(\d{1,2})-(\w{3})-(\d{4})", chunk)
                date = ""
                if dm:
                    try:
                        date = datetime.datetime.strptime(" ".join(dm.groups()), "%d %b %Y").date().isoformat()
                    except ValueError:
                        pass
                link = html.unescape(m.group(1))
                link = link if link.startswith("http") else f"https://{host}{link}"
                if TITLE_RE.search(title) and not EXCLUDE_RE.search(title):
                    cands.append((link, jid, title, loc, date))
            if new == 0 or (len(anchors) < step and not company.get("av_list")):   # av_list: la pagina puo' avere meno annunci di `step`
                break
    out = []
    for link, jid, title, loc, date in cands:
        try:
            page = get_text(link, ua=BROWSER_UA, limit=2_500_000)   # le pagine Siemens superano 1 MB: con 600 kB il testo veniva troncato
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            page = ""
        time.sleep(SF_PAGE_PAUSE)
        if page and (not loc or re.search(r"multiple|various|more locations", loc, re.I)):
            # "Multiple Locations" nell'elenco: le sedi vere stanno nella pagina di dettaglio (<ul class="list--locations">)
            lm = re.search(r'list--locations[^>]*>(.*?)</ul>', page, re.S)
            dloc = " | ".join(dict.fromkeys(html.unescape(strip_html(x)).strip() for x in re.findall(r"<li[^>]*>(.*?)</li>", lm.group(1), re.S) if strip_html(x).strip())) if lm else ""
            if dloc:
                loc = dloc
        node = _jsonld_job(page) if page else None
        text = strip_html(str((node or {}).get("description") or "")) if node else strip_html(page)
        out.append(norm(company, title, loc, link, date, False, req_id=jid, text=text))
    return out


def fetch_clinch(company):
    """Siti Clinch (Mandarin Oriental): la ricerca `https://<host>/jobs/search?block_uid=...&page=N&query=...` con intestazione
    `Accept: text/vnd.turbo-stream.html` restituisce l'elenco in HTML; gli identificativi `block_uid`, `page_row_uid`... sono quelli
    pubblici della pagina (`ts_params` in COMPANIES, senza cookie). Link `/jobs/<titolo>-<sede>`; si apre la pagina (JSON-LD) solo
    per i titoli BI."""
    host = company["token"]
    seen, cands = set(), []
    for query in company.get("queries", ("business intelligence", "power bi", "data", "analytics", "reporting")):
        for page_no in range(1, company.get("max_pages", 6) + 1):
            url = (f"https://{host}/jobs/search?{company['ts_params']}&page={page_no}&location_uids=&sort=&query="
                   + urllib.parse.quote_plus(query))
            req = urllib.request.Request(url, headers={"User-Agent": "bi-job-board/1.0", "Accept": "text/vnd.turbo-stream.html"})
            with open_with_retry(req) as resp:
                page = resp.read(3_000_000).decode("utf-8", errors="replace")
            links = [html.unescape(x) for x in dict.fromkeys(re.findall(rf'href="(https://{re.escape(host)}/jobs/[^"/?#]+)"', page))]
            new = [x for x in links if x not in seen]
            seen.update(new)
            for link in new:
                slug = link.rsplit("/", 1)[1].replace("-", " ")
                if TITLE_RE.search(slug) and not EXCLUDE_RE.search(slug):
                    cands.append(link)
            if not new:
                break
            time.sleep(0.5)
    out = []
    for link in dict.fromkeys(cands):
        try:
            page = get_text(link, ua="bi-job-board/1.0", limit=600_000)
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            continue
        time.sleep(SF_PAGE_PAUSE)
        node = _jsonld_job(page)
        title = html.unescape(strip_html(str((node or {}).get("title") or ""))) or link.rsplit("/", 1)[1].replace("-", " ")
        loc = _jsonld_place(node) if node else ""
        date = str((node or {}).get("datePosted") or "")[:10]
        text = strip_html(str((node or {}).get("description") or "")) if node else strip_html(page)
        out.append(norm(company, title, loc, link, date, False, req_id=link.rsplit("/", 1)[1], text=text))
    print(f"[clinch] {company['name']}: {len(seen)} annunci visti, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_bcdirect(company):
    """Accuracy (Best Consultant, bc.direct): API pubblica `https://<bc_api>/api/jobOffers/public/paginated/<bc_firm>?page=N&limit=50`
    (JSON: docs[] con title, htmlBody, _created, offices[{display, countryId}]). Il link dell'annuncio e' la pagina carriere con
    `/<id>` (formato confermato dall'utente il 16/12)."""
    api, firm, front = company["bc_api"], company["bc_firm"], company["token"]
    out, page_no = [], 1
    while page_no <= 20:
        data = get_json(f"https://{api}/api/jobOffers/public/paginated/{firm}?page={page_no}&limit=50", ua="bi-job-board/1.0")
        for d in data.get("docs") or []:
            title = html.unescape(str(d.get("title") or "")).strip()
            if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
                continue
            offices = d.get("offices") or []
            loc = " | ".join(dict.fromkeys(
                ", ".join(x for x in (str(o.get("display") or ""), str(o.get("countryId") or "")) if x) for o in offices if isinstance(o, dict)))
            out.append(norm(company, title, loc, f"https://{front}/recruitment/career/{firm}/{d.get('_id')}",
                            str(d.get("_created") or "")[:10], False, req_id=str(d.get("_id")), text=strip_html(str(d.get("htmlBody") or ""))))
        if not data.get("hasNextPage"):
            break
        page_no += 1
    return out


def fetch_zoho(company):
    """Zoho Recruit (Bluserena): la pagina `https://<host>/jobs/Careers` contiene l'elenco completo in JSON dentro un campo
    nascosto (`Posting_Title`, `City`, `State`, `Country`, `Date_Opened`, `Job_Description` HTML). Link: `/jobs/Careers/<id>`.
    token = host."""
    host = company["token"]
    page = get_text(f"https://{host}/jobs/Careers", ua="bi-job-board/1.0", limit=6_000_000, timeout=60)
    m = re.search(r'value="(\[\{&#34;[^"]*Posting_Title[^"]*)"', page)
    if not m:
        WARNINGS.append(f"{company['name']}: elenco JSON non trovato nella pagina Zoho Recruit")
        return []
    rows = json.loads(html.unescape(m.group(1)))
    out = []
    for d in rows:
        title = str(d.get("Posting_Title") or d.get("Job_Opening_Name") or "").strip()
        if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
            continue
        loc = ", ".join(x for x in (str(d.get("City") or ""), str(d.get("State") or ""), str(d.get("Country") or "")) if x and x != "None")
        out.append(norm(company, title, loc, f"https://{host}/jobs/Careers/{d.get('id')}", str(d.get("Date_Opened") or "")[:10], False,
                        req_id=str(d.get("id")), text=strip_html(str(d.get("Job_Description") or ""))))
    print(f"[zoho] {company['name']}: {len(rows)} annunci, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_jobs_json(company):
    """Elenco JSON pubblico di tutti gli annunci (Belmond: `storage.googleapis.com/bapi-prd-careers-public/data/jobs.json`, lista di
    {title, url, created_at, department, location{city,country,workplace_type}}). `json_url` in COMPANIES; senza testo (si usa il titolo)."""
    data = get_json(company["json_url"], ua="bi-job-board/1.0")
    rows = data if isinstance(data, list) else (data.get("jobs") or [])
    out = []
    for d in rows:
        title = str(d.get("title") or "").strip()
        if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)) or d.get("state", "published") != "published":
            continue
        lo = d.get("location") or {}
        loc = ", ".join(x for x in (str(lo.get("city") or ""), str(lo.get("country") or "")) if x)
        out.append(norm(company, title, loc, str(d.get("url") or ""), str(d.get("created_at") or "")[:10], False,
                        req_id=str(d.get("id") or d.get("shortcode") or ""), text="", mode=parse_mode(str(lo.get("workplace_type") or "").replace("_", " "))))
    print(f"[jobs-json] {company['name']}: {len(rows)} annunci, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_a2a(company):
    """A2A: l'API del sito `https://www.gruppoa2a.it/api/hr-list?bu=<id business unit>` (JSON `finalResult`: id, title, sede, societa,
    startDate, requisitionNumber, directLink verso il sito Oracle) risponde senza cookie; il sito Oracle diretto da' 403 (WAF).
    `a2a_bus` = id delle business unit note (Ambiente, Mercato, Corporate...). Senza testo: si usa il titolo."""
    out, seen = [], set()
    for bu in company["a2a_bus"]:
        data = get_json(f"https://{company['token']}/api/hr-list?bu={bu}", ua="bi-job-board/1.0")
        for d in data.get("finalResult") or []:
            title = str(d.get("title") or "").strip()
            key = (d.get("requisitionNumber"), d.get("sede"))
            if key in seen or not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
                continue
            seen.add(key)
            loc = ", ".join(x for x in (str(d.get("sede") or "").title(), "IT") if x)
            out.append(norm(company, title, loc, str(d.get("directLink") or ""), str(d.get("startDate") or "")[:10], False,
                            req_id=str(d.get("requisitionNumber") or d.get("id")), text=""))
    print(f"[a2a] {len(company['a2a_bus'])} business unit, {len(out)} annunci con titolo BI", file=sys.stderr)
    return out


def fetch_lvmh(company):
    """LVMH: POST `https://www.lvmh.com/api/search` (stile Algolia multi-query, senza cookie) con `filters: category:job` e `query`.
    Campi: name, link, maison, city, country, publicationTimestamp, profile, description, workingMode, contract.
    Si cerca per parola chiave (come gli altri connettori) con pagine da 100."""
    out, seen = [], set()
    index = company.get("lvmh_index", "PRD-en-us-timestamp-desc")
    for query in company.get("queries", ("business intelligence", "power bi", "data analyst", "analytics", "reporting")):
        for page_no in range(company.get("max_pages", 5)):
            body = json.dumps({"queries": [{"indexName": index, "params": {
                "filters": "category:job", "hitsPerPage": 100, "page": page_no, "query": query}}]}).encode()
            req = urllib.request.Request(f"https://{company['token']}/api/search", data=body,
                                         headers={"User-Agent": "bi-job-board/1.0", "Content-Type": "application/json", "Accept": "*/*"})
            with open_with_retry(req) as resp:
                res = (json.load(resp).get("results") or [{}])[0]
            for h in res.get("hits") or []:
                title = str(h.get("name") or "").strip()
                oid = str(h.get("objectID") or "")
                if oid in seen:
                    continue
                seen.add(oid)
                if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
                    continue
                loc = ", ".join(x for x in (str(h.get("city") or ""), str(h.get("country") or "")) if x and x != "None")
                ts = h.get("publicationTimestamp")
                date = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc).date().isoformat() if str(ts).isdigit() else ""
                text = strip_html(" ".join(str(h.get(k) or "") for k in ("description", "profile", "jobResponsabilities", "additionalInformation") if h.get(k) not in (None, "None")))
                out.append(norm(company, f"{title} ({h.get('maison')})" if h.get("maison") else title, loc, f"https://{company['token']}/en/join-us/our-job-offers/{oid}", date, False,
                                req_id=oid, text=text))
                out[-1]["alias"] = str(h.get("link") or "")   # vecchio indirizzo (modulo di candidatura): migra le candidature gia' registrate   # pagina di dettaglio (la `link` dell'API porta al modulo di candidatura)
            if page_no + 1 >= (res.get("nbPages") or 0):
                break
            time.sleep(0.5)
    print(f"[lvmh] {len(seen)} annunci visti, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_sf_rss(company):
    """SuccessFactors con `/sitemap.xml` che e' un feed RSS (Google Jobs) con tutti gli annunci e il testo (Alstom).
    token = host. Campi per annuncio: title, link, guid, g:location, description (HTML in CDATA). Si tengono solo i titoli BI."""
    raw = get_text(f"https://{company['token']}/sitemap.xml", ua=BROWSER_UA, limit=company.get("sf_limit", 25_000_000),
                   timeout=company.get("sf_timeout", 90))
    out = []
    items = re.findall(r"<item>(.*?)</item>", raw, re.S)
    for item in items:
        def tag(name):
            m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
            return html.unescape(re.sub(r"^<!\[CDATA\[|\]\]>$", "", m.group(1).strip())) if m else ""
        title = tag("title")
        if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
            continue
        out.append(norm(company, title, tag("g:location"), tag("link"), "", False, req_id=tag("guid"),
                        text=strip_html(tag("description"))))
    print(f"[sf-rss] {company['name']}: {len(items)} annunci nel feed, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_arca24(company):
    """Portali Arca24 (Amadori, Gruppo Sapio, ...): elenco HTML `https://<host>/jobs.php?page=N` con blocchi `singleResult`
    (titolo, "Luogo di lavoro: Italia, Regione, Citta'", data gg/mm/aaaa) e pagina `job/view-job.php?id=...`. token = host.
    Si apre la pagina solo per i titoli BI."""
    host = company["token"]
    ARCA_UA = "Python-urllib/3.12"   # il sito serve una pagina quasi vuota agli User-Agent sconosciuti (bi-job-board, radar-bi) ma non a quello standard di urllib
    seen, cands = set(), []
    for page_no in range(1, company.get("max_pages", 30) + 1):
        page = get_text(f"https://{host}/jobs.php?page={page_no}", ua=ARCA_UA, limit=2_000_000)
        blocks = page.split('class="singleResult')[1:]
        new = 0
        for blk in blocks:
            m = re.search(r'href="([^"]*view-job\.php\?id=([^"&]+)[^"]*)"[^>]*>\s*<h3[^>]*>(.*?)</h3>', blk, re.S)
            if not m or m.group(2) in seen:
                continue
            seen.add(m.group(2))
            new += 1
            title = html.unescape(strip_html(m.group(3))).strip()
            lm = re.search(r"Luogo di lavoro:(.*?)(?:Settore:|Ruolo:)", blk, re.S)
            loc = re.sub(r"\s*,\s*", ", ", html.unescape(strip_html(lm.group(1)))).strip(" -,") if lm else ""
            loc = re.sub(r"\s*-\s*[^,-]*$", "", loc).strip(" ,") if " - " in loc else loc
            dm = re.search(r"(\d{2})/(\d{2})/(\d{4})", blk)
            date = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else ""
            link = urllib.parse.urljoin(f"https://{host}/jobs.php", html.unescape(m.group(1)))
            if TITLE_RE.search(title) and not EXCLUDE_RE.search(title):
                cands.append((link, m.group(2), title, loc, date))
        if new == 0:
            break
    out = []
    for link, jid, title, loc, date in cands:
        try:
            text = strip_html(get_text(link, ua=ARCA_UA, limit=600_000))
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            text = ""
        time.sleep(SF_PAGE_PAUSE)
        out.append(norm(company, title, loc, link, date, False, req_id=jid, text=text))
    print(f"[arca24] {company['name']}: {len(seen)} annunci in elenco, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_altamira(company):
    """Portali Altamira (Lactalis Italia): elenco HTML `https://<host>/default-cards?...&PagerAnnunci=N`, schede `list_card`
    (reparto, titolo h2, sede, data gg/mm/aaaa, link `/jobs/job-details?JobID=...`). Si apre la pagina solo per i titoli BI."""
    host = company["token"]
    seen, cands = set(), []
    for page_no in range(1, company.get("max_pages", 30) + 1):
        url = f"https://{host}/default-cards" + (f"?ctl130={page_no}&StartupViewID=TableView&RunDefaultAction=true&PagerAnnunci={page_no}" if page_no > 1 else "")
        page = get_text(url, ua="bi-job-board/1.0", limit=2_000_000)
        new = 0
        for blk in page.split('class="list_card"')[1:]:
            m = re.search(r'<h2[^>]*>(.*?)</h2>.*?href="(/jobs/job-details\?JobID=(\d+))"', blk, re.S)
            if not m or m.group(3) in seen:
                continue
            seen.add(m.group(3))
            new += 1
            title = html.unescape(strip_html(m.group(1))).strip()
            lm = re.search(r'class="location"[^>]*>(.*?)</span>', blk, re.S)
            loc = html.unescape(strip_html(lm.group(1))).strip() if lm else ""
            dm = re.search(r"(\d{2})/(\d{2})/(\d{4})", blk)
            date = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else ""
            if TITLE_RE.search(title) and not EXCLUDE_RE.search(title):
                cands.append((f"https://{host}{m.group(2)}", m.group(3), title, loc, date))
        if new == 0:
            break
    out = []
    for link, jid, title, loc, date in cands:
        try:
            text = strip_html(get_text(link, ua="bi-job-board/1.0", limit=600_000))
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            text = ""
        time.sleep(SF_PAGE_PAUSE)
        out.append(norm(company, title, loc, link, date, False, req_id=jid, text=text))
    print(f"[altamira] {company['name']}: {len(seen)} annunci in elenco, {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_talentsoft_rss(company):
    """Talentsoft (Air France): feed RSS `https://<host>/handlers/offerRss.ashx?LCID=1036` (solo le ultime ~20 offerte per feed:
    limite del sito). Titolo "<rif> - <titolo>", categorie: mestiere, contratto, sede. token = host."""
    raw = get_text(f"https://{company['token']}/handlers/offerRss.ashx?LCID=1036", ua="bi-job-board/1.0", limit=3_000_000)
    out = []
    for item in re.findall(r"<item>(.*?)</item>", raw, re.S):
        def tag(name):
            m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
            return html.unescape(re.sub(r"^<!\[CDATA\[|\]\]>$", "", m.group(1).strip())) if m else ""
        title, link = re.sub(r"^\d{4}-\d+\s*-\s*", "", tag("title")), tag("link")
        cats = [html.unescape(x).strip() for x in re.findall(r"<category[^>]*>(.*?)</category>", item, re.S)]
        loc = cats[2] if len(cats) > 2 else ""
        if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
            continue
        jid = (re.search(r"idOffre=(\d+)", link) or [None, link])[1]
        try:
            text = strip_html(get_text(link, ua="bi-job-board/1.0", limit=600_000))   # lo stipendio ("Rémunération") sta solo nella pagina di dettaglio
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            text = strip_html(tag("description"))
        time.sleep(SF_PAGE_PAUSE)
        out.append(norm(company, title, loc, link, "", False, req_id=str(jid), text=text))
    print(f"[talentsoft_rss] {company['name']}: {len(out)} con titolo BI", file=sys.stderr)
    return out


def fetch_teamtailor(company):
    """Teamtailor: feed RSS `https://<host>/jobs.rss` con tutti gli annunci (titolo, testo, sede, data). token = host."""
    raw = get_text(f"https://{company['token']}/jobs.rss", ua=BROWSER_UA, limit=8_000_000)
    out = []
    for item in re.findall(r"<item>(.*?)</item>", raw, re.S):
        def tag(name):
            m = re.search(rf"<{name}[^>]*>(.*?)</{name}>", item, re.S)
            return html.unescape(re.sub(r"^<!\[CDATA\[|\]\]>$", "", m.group(1).strip())) if m else ""
        title, link, desc = tag("title"), tag("link"), tag("description")
        city = [html.unescape(x) for x in re.findall(r"<tt:city>(.*?)</tt:city>", item, re.S)]
        country = [html.unescape(x) for x in re.findall(r"<tt:country>(.*?)</tt:country>", item, re.S)]
        loc = " | ".join(dict.fromkeys(", ".join(x for x in (c, k) if x) for c, k in zip(city + [""] * (len(country) - len(city)), country + [""] * (len(city) - len(country))))) or tag("tt:name")
        date = ""
        try:
            date = email.utils.parsedate_to_datetime(tag("pubDate")).date().isoformat()
        except Exception:
            pass
        remote = tag("remoteStatus") in ("fully", "hybrid", "temporary")
        jid = (re.search(r"/jobs/(\d+)", link) or [None, None])[1]
        out.append(norm(company, title, loc, link, date, remote and tag("remoteStatus") == "fully", req_id=jid, text=strip_html(desc),
                        mode={"fully": "Remote", "hybrid": "Hybrid", "none": "Onsite"}.get(tag("remoteStatus"))))
    return out


def taleo_loc_it(raw):
    """'United Kingdom-England-Milton Keynes' -> 'Milton Keynes, Regno Unito' (Paese-Regione-Citta' -> Citta', Paese in italiano)."""
    parts = [p.strip() for p in raw.split("-") if p.strip()]
    if len(parts) < 2:
        return raw
    country, city = parts[0], parts[-1]
    code = guess_country(country)
    return f"{city}, {IT_COUNTRY.get(code, re.sub(r'\s*\(.*?\)', '', country))}"


def fetch_taleo(company):
    """Taleo (careersection): ricerca REST `/careersection/rest/jobboard/searchjobs` (POST), dettaglio `jobdetail.ftl?job=<id>`.
    Parametri: token = host, `section` (es. 2), `portal` (numero, si trova nella pagina `jobsearch.ftl`)."""
    host, section = company["token"], company.get("section", "2")
    api = f"https://{host}/careersection/rest/jobboard/searchjobs?lang=en" + (f"&portal={company['portal']}" if company.get("portal") else "")
    seen, out = set(), []
    # sessione: la pagina di ricerca imposta JSESSIONID, che Taleo pretende nella richiesta (altrimenti HTTP 400)
    cookies = ""
    try:
        sreq = urllib.request.Request(f"https://{host}/careersection/{section}/jobsearch.ftl?lang=en", headers={"User-Agent": BROWSER_UA})
        with open_with_retry(sreq) as sresp:
            cookies = "; ".join(c.split(";")[0] for c in sresp.headers.get_all("Set-Cookie") or [])
    except Exception:
        pass
    for query in company.get("queries", ("business intelligence", "power bi", "data analyst", "analytics", "reporting")):
        for page_no in range(1, 6):
            # corpo identico a quello del browser (copiato da easyJet): niente LOCATION nei campi, `searchFilterSelections` (non ...List)
            empty = lambda i: {"id": i, "selectedValues": []}
            body = json.dumps({"multilineEnabled": True, "sortingSelection": {"sortBySelectionParam": "5", "ascendingSortingOrder": "true"},
                               "fieldData": {"fields": {"KEYWORD": query, "JOB_TITLE": "", "JOB_NUMBER": ""}, "valid": True},
                               "filterSelectionParam": {"searchFilterSelections": [empty("JOB_FIELD"), empty("LOCATION"), empty("POSTING_DATE")], "activeFilterId": "LOCATION"},
                               "advancedSearchFiltersSelectionParam": {"searchFilterSelections": [empty(i) for i in (
                                   "ORGANIZATION", "LOCATION", "JOB_FIELD", "URGENT_JOB", "EMPLOYEE_STATUS", "STUDY_LEVEL", "WILL_TRAVEL", "JOB_SHIFT")]},
                               "pageNo": page_no}).encode()
            hdr = {"Content-Type": "application/json", "Accept": "application/json, text/javascript, */*; q=0.01", "User-Agent": BROWSER_UA,
                   "X-Requested-With": "XMLHttpRequest", "Origin": f"https://{host}", "Accept-Language": "en-US,en;q=0.9",
                   "Referer": f"https://{host}/careersection/{section}/jobsearch.ftl?lang=en", "tz": "GMT+01:00", "tzname": "Europe/Berlin"}
            if cookies:
                hdr["Cookie"] = cookies
            req = urllib.request.Request(api, data=body, headers=hdr)
            with open_with_retry(req) as resp:
                data = json.load(resp)
            rows = data.get("requisitionList") or []
            for r in rows:
                jid = str(r.get("contestNo") or r.get("jobId") or "")
                if not jid or jid in seen:
                    continue
                seen.add(jid)
                cols = r.get("column") or []
                lc = company.get("loc_col", 1)  # indice della colonna sede (easyJet: 2, c'e' anche il reparto)
                title = html.unescape(str(cols[0] if cols else "")).strip()
                loc = re.sub(r'^\[|\]$|"', "", str(cols[lc] if len(cols) > lc else "")).strip()
                date = ""
                for c in cols[lc + 1:]:
                    try:
                        date = datetime.datetime.strptime(str(c).strip(), company.get("date_fmt", "%b %d, %Y")).date().isoformat()
                        break
                    except ValueError:
                        continue
                if not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
                    continue
                url = f"https://{host}/careersection/{section}/jobdetail.ftl?job={jid}"
                try:
                    raw_page = get_text(url, ua=BROWSER_UA, limit=600_000)
                    text = strip_html(raw_page)
                    if company.get("loc_from_detail"):
                        # la sede sta nei dati della pagina (campi separati da "!|!", ripetuti due volte): "Paese-Regione-Citta'" (almeno 2 trattini: cosi' non prende il nome della societa')
                        lm = re.search(r"!\|!([A-Z][^!|<>\n%]{1,60}-[^!|<>\n%]{1,60}-[^!|<>\n%]{1,60}(?:-[^!|<>\n%]{1,40})?)!\|!\1!\|!", raw_page)
                        if lm:
                            loc = taleo_loc_it(html.unescape(lm.group(1)))
                except Exception as exc:
                    DETAIL_ERRORS.append(f"{company['name']}: {exc}")
                    text = ""
                time.sleep(SF_PAGE_PAUSE)
                out.append(norm(company, title, loc, url, date, False, req_id=jid, text=text))
            if len(rows) < 25 or page_no * 25 >= ((data.get("pagingData") or {}).get("totalCount") or 0):
                break
    return out


def fetch_workable(company):
    """Workable: API pubblica `apply.workable.com/api/v3/accounts/<token>/jobs` (POST, ricerca per parola) e dettaglio v2."""
    acct, out, seen = company["token"], [], set()
    for query in company.get("queries", QUERIES):
        token = None
        for _ in range(5):
            body = {"query": query, "location": [], "department": [], "worktype": [], "remote": []}
            if token:
                body["token"] = token
            req = urllib.request.Request(f"https://apply.workable.com/api/v3/accounts/{acct}/jobs", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": BROWSER_UA})
            with open_with_retry(req) as resp:
                data = json.load(resp)
            for j in data.get("results") or []:
                code = j.get("shortcode") or j.get("id")
                if not code or code in seen:
                    continue
                seen.add(code)
                loc = j.get("location") or {}
                place = ", ".join(x for x in (loc.get("city"), loc.get("region"), loc.get("country")) if x)
                wt = str(j.get("workplace") or "").lower()
                out.append(norm(company, j.get("title"), place, f"https://apply.workable.com/{acct}/j/{code}/",
                                (j.get("published") or "")[:10], bool(j.get("remote")) or wt == "remote", req_id=str(code),
                                detail_url=f"https://apply.workable.com/api/v2/accounts/{acct}/jobs/{code}",
                                mode={"remote": "Remote", "hybrid": "Hybrid", "on_site": "Onsite"}.get(wt)))
            token = data.get("nextPage")
            if not token:
                break
    return out


def fetch_phenom(company):
    """Phenom: POST `/widgets` (ddoKey refineSearch). token = host, `refnum`, `ph_path` (default global/en)."""
    host, refnum = company["token"], company["refnum"]
    path = company.get("ph_path", "global/en")
    lang = company.get("ph_lang", "en_global")
    out, seen_ids = [], set()
    for query in company.get("queries", QUERIES):
        offset = 0
        while offset < MAX_RESULTS:
            body = json.dumps({"lang": lang, "deviceType": "desktop", "country": path.split("/")[0], "pageName": "search-results",
                               "ddoKey": "refineSearch", "sortBy": "", "subsearch": "", "from": offset, "jobs": True, "counts": True,
                               "all_fields": ["category", "country", "city"], "pageType": "landingPage", "size": 20,
                               "clearAll": False, "jdsource": "facets", "isSliderEnable": False, "pageId": "page1",
                               "siteType": "external", "location": "", "keywords": query, "global": True,
                               "selected_fields": {}, "locationData": {}, "refNum": refnum}).encode()
            req = urllib.request.Request(f"https://{host}/widgets", data=body, headers={
                "Content-Type": "application/json", "Accept": "application/json", "User-Agent": BROWSER_UA})
            with open_with_retry(req) as resp:
                data = json.load(resp)
            time.sleep(0.5)
            rs = data.get("refineSearch") or {}
            jobs = (rs.get("data") or {}).get("jobs") or []
            for r in jobs:
                sid = str(r.get("jobSeqNo") or r.get("jobId") or "")
                if not sid or sid in seen_ids:
                    continue
                seen_ids.add(sid)
                url = f"https://{host}/{path}/job/{sid}"
                out.append(norm(company, r.get("title"), r.get("cityStateCountry") or r.get("location") or r.get("country") or "",
                                url, (r.get("postedDate") or "")[:10], False, req_id=str(r.get("reqId") or sid),
                                text="", detail_url=url, mode=parse_mode(r.get("RemoteType"))))
            offset += 20
            if not jobs or offset >= (rs.get("totalHits") or 0):
                break
    return out


AMAZON_EUROPE = ("ITA", "GBR", "DEU", "FRA", "ESP", "NLD", "POL", "IRL", "LUX", "AUT", "BEL", "CHE", "CZE", "DNK", "FIN",
                 "GRC", "HUN", "NOR", "PRT", "ROU", "SWE", "BGR", "SVK", "HRV")


def fetch_amazon(company):
    """amazon.jobs: ricerca JSON pubblica (`search.json`), solo paesi europei; il testo e' gia' nella risposta."""
    out, seen_ids = [], set()
    countries = "".join(f"&normalized_country_code%5B%5D={c}" for c in AMAZON_EUROPE)
    for query in company.get("queries", QUERIES):
        offset = 0
        while offset < MAX_RESULTS:
            data = get_json(f"https://www.amazon.jobs/en/search.json?base_query={urllib.parse.quote(query)}{countries}"
                            f"&result_limit=50&offset={offset}&sort=recent", ua=BROWSER_UA)
            time.sleep(0.5)
            jobs = data.get("jobs") or []
            for r in jobs:
                jid = str(r.get("id_icims") or r.get("id") or "")
                if not jid or jid in seen_ids:
                    continue
                seen_ids.add(jid)
                iso2 = (r.get("location") or "").split(",")[0].strip()
                loc = ", ".join(x for x in (r.get("city"), iso2) if x)
                try:
                    posted = datetime.datetime.strptime(re.sub(r"\s+", " ", r.get("posted_date") or ""), "%B %d, %Y").strftime("%Y-%m-%d")
                except ValueError:
                    posted = ""
                text = strip_html(" ".join(str(r.get(k) or "") for k in ("description", "basic_qualifications", "preferred_qualifications")))
                out.append(norm(company, r.get("title"), loc, "https://www.amazon.jobs" + (r.get("job_path") or f"/en/jobs/{jid}"),
                                posted, False, req_id=jid, text=text))
            offset += 50
            if not jobs or offset >= (data.get("hits") or 0):
                break
    return out


def _jsonld_job(page):
    """Primo oggetto JSON-LD di tipo JobPosting nella pagina (o None)."""
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(html.unescape(m.group(1)).strip())
        except ValueError:
            continue
        for node in (data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []):
            if isinstance(node, dict) and "JobPosting" in str(node.get("@type")):
                return node
    return None


def _jsonld_place(node):
    locs = node.get("jobLocation")
    locs = locs if isinstance(locs, list) else [locs] if locs else []
    parts = []
    for l in locs:
        a = (l or {}).get("address") or {}
        if isinstance(a, dict):
            country = a.get("addressCountry")
            country = country.get("name") if isinstance(country, dict) else country
            parts.append(", ".join(str(x) for x in (a.get("addressLocality"), a.get("addressRegion"), country) if x))
    return " | ".join(x for x in parts if x)


def fetch_sitemap_jobs(company):
    """Siti con sitemap di annunci (Zalando, Unilever, Sanofi, Baxter, Abbott, Leroy Merlin, portali `.htm`): `job_re` ha i gruppi
    con nome `id` e `title` (il titolo e' nell'indirizzo); si aprono solo le pagine con titolo BI. Dati dalla pagina:
    JSON-LD JobPosting se c'e' (titolo, sede, data, testo), altrimenti h1 e blocco "Location ... Contract"."""
    def locs(u):
        return re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", get_text(u, ua=BROWSER_UA, limit=6_000_000))
    if company.get("index_html"):   # sito senza sitemap (Gruppo SAVE): gli annunci si leggono dai link dell'elenco in HTML
        urls = []
        for ix in company["index_html"]:
            urls += [urllib.parse.urljoin(ix, html.unescape(h)) for h in re.findall(r'href="([^"#]+)"', get_text(ix, ua=BROWSER_UA, limit=3_000_000))]
    else:
        urls = locs(company["sitemap"])
    if urls and all(u.endswith(".xml") or "sitemap" in u for u in urls[:5]):      # indice di sitemap
        children, urls = urls[:company.get("max_sitemaps", 8)], []
        for ch in children:
            try:
                urls += locs(html.unescape(ch))
            except Exception as exc:
                WARNINGS.append(f"{company['name']}: sitemap {ch} non letta ({exc})")
    pat = re.compile(company["job_re"])
    cands = []
    for u in dict.fromkeys(html.unescape(x) for x in urls):
        m = pat.search(u)
        if not m:
            continue
        if "title" not in m.groupdict():     # indirizzi senza titolo (Moncler): si aprono tutte le pagine e si filtra sul titolo letto
            cands.append((u, m.group("id")))
            continue
        title = urllib.parse.unquote(m.group("title")).replace("-", " ").replace("_", " ")
        if TITLE_RE.search(title) and not EXCLUDE_RE.search(title):
            cands.append((u, m.group("id")))
    matched = sum(1 for u in set(html.unescape(x) for x in urls) if pat.search(u))
    if not cands:
        WARNINGS.append(f"{company['name']}: sitemap con {len(set(urls))} indirizzi, {matched} sono annunci, nessuno con titolo BI"
                        + (" (controlla job_re: nessun annuncio riconosciuto)" if not matched else ""))
    cap = company.get("max_pages", 80)
    if len(cands) > cap:
        WARNINGS.append(f"{company['name']}: {len(cands)} annunci candidati, letti solo {cap}")
    out = []
    for u, jid in cands[:cap]:
        try:
            page = get_text(u, ua=BROWSER_UA, limit=500_000)
        except Exception as exc:
            DETAIL_ERRORS.append(f"{company['name']}: {exc}")
            continue
        time.sleep(SF_PAGE_PAUSE)
        node = _jsonld_job(page)
        if node:
            title = html.unescape(strip_html(str(node.get("title") or "")))
            loc = _jsonld_place(node)
            date = str(node.get("datePosted") or "")[:10]
            text = strip_html(str(node.get("description") or ""))
            sal = node.get("baseSalary") or {}
            val = (sal.get("value") or {}) if isinstance(sal, dict) else {}
            if isinstance(val, dict) and val.get("minValue") and val.get("maxValue") and "YEAR" in str(val.get("unitText", "")).upper():
                cur = sal.get("currency") or "EUR"
                text += f" Compensation: {cur} {int(float(val['minValue'])):,} - {cur} {int(float(val['maxValue'])):,} yearly".replace(",", ".")
            sm = re.search(r"Salary Range\s*[\xa0 ]*([A-Z]{3}[\xa0 ]*[\d.,]+[\xa0 ]*[-\u2013][\xa0 ]*[\d.,]+)", strip_html(page))
            if sm:   # Radancy (Sanofi): lo stipendio e' nell'intestazione HTML, non nel JSON-LD
                text += " Salary Range " + sm.group(1)
        else:
            h1 = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
            tt = re.search(r"<title>(.*?)</title>", page, re.S)
            title = html.unescape(strip_html((h1 or tt).group(1))) if (h1 or tt) else ""
            plain = strip_html(page)
            lm = (re.search(r"Location\s+(.+?)\s+(?:Contract|Job Category)", plain) or re.search(r"\bSede\s+(.+?)\s+Professione", plain)  # Intervieweb: "Sede Roma, Italia Professione/ Funzione"
                  or re.search(r"\bLocation:\s*([A-Z][^:]{2,60}?)\s+(?:About|Job|Responsib|Description|Who|Our|The|What|Why)\b", plain))  # Radancy (Sanofi): "Location: Morristown, NJ About the Job"
            loc, date, text = (lm.group(1) if lm else ""), "", plain
            cm = re.search(r"LocationCountry-([A-Za-z-]{3,40})", page)   # Radancy: classe `custom_fields.LocationCountry-United-States-of-America`
            if cm:
                ctry = cm.group(1).replace("-", " ")
                loc = f"{loc}, {ctry}" if loc and ctry.lower() not in loc.lower() else (loc or ctry)
        if "title" not in pat.groupindex and not (TITLE_RE.search(title) and not EXCLUDE_RE.search(title)):
            continue
        out.append(norm(company, title, loc, u, date, False, req_id=jid, text=text))
    return out


def workday_europe_ids(data):
    """Id dei paesi europei (o non riconosciuti) nel filtro paese di una risposta Workday; [] se il sito non ha il filtro."""
    countries = []
    for f in data.get("facets") or []:
        if f.get("facetParameter") == "locationCountry":
            countries += f.get("values") or []
        for v in f.get("values") or []:
            if v.get("facetParameter") == "locationCountry":
                countries += v.get("values") or []
    ids = []
    for c in countries:
        code = guess_country(c.get("descriptor") or "")
        if c.get("id") and (not code or code in EUROPE):
            ids.append(c["id"])
    return ids if countries else []


T_START = time.time()
RUN_DEADLINE_FETCH = 140 * 60    # oltre: le aziende non ancora scaricate si saltano (restano gli annunci del run precedente)
RUN_DEADLINE_DETAIL = 170 * 60   # oltre: i dettagli non ancora letti si rimandano al run dopo
PHASES = []


def elapsed():
    return time.time() - T_START


def plog(msg):
    """Riga di log con il tempo trascorso dall'inizio del run ([t+MM:SS]); flush subito, cosi' si vede dove si ferma."""
    e = int(elapsed())
    print(f"[t+{e // 60:02d}:{e % 60:02d}] {msg}", file=sys.stderr, flush=True)


def phase(name):
    PHASES.append((name, round(elapsed())))
    plog(f"FASE {name}")


def fetch_company(company):
    """Scarica una azienda con log del tempo impiegato e tetto di durata del run."""
    if elapsed() > RUN_DEADLINE_FETCH:
        ERRORS[company["name"]] = "saltata: tempo massimo del run superato"
        plog(f"{company['name']}: saltata (tempo massimo del run)")
        return []
    t0 = time.time()
    out = _fetch_company_impl(company)
    dt = time.time() - t0
    err = ERRORS.get(company["name"])
    if dt > 60 or err:
        plog(f"{company['name']}: {len(out)} annunci in {dt:.0f}s" + (f" [errore: {err}]" if err else ""))
    return out


def _fetch_company_impl(company):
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

        if company["ats"] == "aemcf":
            # Adobe Experience Manager (Danone): ricerca `.../cfsearch?fulltext=..&resultsOffset=..` che restituisce i content fragment degli annunci
            out, seen_ids = [], set()
            api = f"https://{token}{company['cf_path']}"
            for query in company.get("queries", QUERIES):
                offset = 0
                while offset < 300:
                    data = get_json(f"{api}?fulltext={urllib.parse.quote(query)}&resultsOffset={offset}", ua=BROWSER_UA)
                    time.sleep(0.5)
                    rows = data.get("contentFragments") or []
                    for r in rows:
                        e = r.get("elements") or {}
                        jid = str(e.get("jobID") or e.get("key") or "")
                        if not jid or jid in seen_ids:
                            continue
                        seen_ids.add(jid)
                        loc = ", ".join(x for x in (e.get("city"), e.get("state"), e.get("country")) if x)
                        body = strip_html(" ".join(str(e.get(k) or "") for k in ("descriptionHeader", "description", "descriptionFooter")))
                        try:
                            if e.get("minimumSalary") and e.get("maximumSalary") and e.get("currency"):
                                body += f" Compensation: {e['currency']} {int(float(e['minimumSalary'])):,} - {e['currency']} {int(float(e['maximumSalary'])):,} yearly".replace(",", ".")
                        except ValueError:
                            pass
                        date = _iso_date_ts(int(e["posted"]) // 1000) if str(e.get("posted") or "").isdigit() else ""
                        out.append(norm(company, e.get("title"), loc, f"https://{token}{r.get('url') or ''}", date,
                                        str(e.get("workFromHome") or "").lower() == "remote", req_id=jid, text=body, ats_id=jid,
                                        mode=parse_mode(e.get("workFromHome"))))
                    offset += len(rows) or 10
                    if not rows or offset >= (data.get("total") or 0):
                        break
            return out

        if company["ats"] == "jibe":
            # Jibe (siti carriere iCIMS su dominio proprio, es. Moncler, Schneider): API pubblica `/api/jobs?keywords=..&limit=..&page=..`
            out, seen_ids = [], set()
            for query in company.get("queries", QUERIES):
                for page_no in range(1, 4):
                    data = get_json(f"https://{token}/api/jobs?keywords={urllib.parse.quote(query)}&limit=100&page={page_no}", ua=BROWSER_UA)
                    time.sleep(0.5)
                    rows = data.get("jobs") or []
                    for r in rows:
                        d = r.get("data") or {}
                        jid = str(d.get("req_id") or d.get("slug") or "")
                        if not jid or jid in seen_ids:
                            continue
                        seen_ids.add(jid)
                        loc = ", ".join(x for x in (d.get("city"), d.get("state"), d.get("country")) if x) or d.get("location_name") or ""
                        if d.get("country_code") and not guess_country(loc):
                            loc = f"{loc}, {d['country_code']}" if loc else d["country_code"]
                        body = strip_html(" ".join(str(d.get(k) or "") for k in ("description", "responsibilities", "qualifications")))
                        posted = str(d.get("posted_date") or d.get("create_date") or "")
                        date = posted[:10] if re.match(r"\d{4}-\d\d-\d\d", posted) else ""
                        if not date and posted:
                            try:
                                date = datetime.datetime.strptime(posted, "%B %d, %Y").date().isoformat()
                            except ValueError:
                                pass
                        out.append(norm(company, d.get("title"), loc, f"https://{token}/jobs/{d.get('slug') or jid}?lang=en-us", date,
                                        d.get("location_type") == "REMOTE" or bool(REMOTE_RE.search(loc)), req_id=jid, text=body, ats_id=jid))
                    if len(rows) < 100 or page_no * 100 >= (data.get("totalCount") or 0):
                        break
            return out

        if company["ats"] == "cornerstone":
            # Cornerstone OnDemand (career site pubblico `<host>/ux/ats/careersite/<id>/home?c=<corp>`): la pagina stessa fornisce
            # al visitatore anonimo un token e l'indirizzo dell'API di ricerca, che usa il sito per elencare le posizioni
            host = token
            corp = company.get("cs_corp") or host.split(".")[0]
            sid = company.get("cs_site", 1)
            page = get_text(f"https://{host}/ux/ats/careersite/{sid}/home?c={corp}")
            tk = re.search(r'"token"\s*:\s*"([^"]+)"', page)
            cl = re.search(r'"cloud"\s*:\s*"([^"]+)"', page)
            if not tk or not cl:
                raise RuntimeError("Cornerstone: token o endpoint non trovati nella pagina")
            cloud = cl.group(1).rstrip("/") + "/"
            hdr = {"Authorization": "Bearer " + tk.group(1), "Content-Type": "application/json", "Accept": "application/json",
                   "User-Agent": BROWSER_UA, "Origin": f"https://{host}", "Referer": f"https://{host}/"}
            out, seen_ids = [], set()
            for page_no in range(1, 121):
                body = json.dumps({"careerSiteId": sid, "careerSitePageId": sid, "pageNumber": page_no, "pageSize": 25, "cultureId": 1,
                                   "searchText": "", "cultureName": "en-US", "states": [], "countryCodes": [], "cities": [],
                                   "placeID": "", "radius": None, "postingsWithinDays": None, "customFieldCheckboxKeys": [],
                                   "customFieldDropdowns": [], "customFieldRadios": []}).encode()
                req = urllib.request.Request(cloud + "rec-job-search/external/jobs", data=body, headers=hdr)
                with open_with_retry(req) as resp:
                    data = json.load(resp)
                dd = data.get("data") or data
                rows = dd.get("requisitions") or []
                if not rows and page_no == 1:
                    raise RuntimeError("Cornerstone: nessuna requisition, chiavi risposta: " + ",".join(list(dd)[:8]))
                for r in rows:
                    jid = str(r.get("requisitionId") or r.get("id") or "")
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    locs = r.get("locations") or []
                    loc = "; ".join(", ".join(x for x in (l.get("city"), l.get("state"), l.get("country")) if x) for l in locs[:3]) or ""
                    posted = str(r.get("postingEffectiveDate") or r.get("postingDate") or "")[:10]
                    out.append(norm(company, r.get("displayJobTitle") or r.get("title"), loc,
                                    f"https://{host}/ux/ats/careersite/{sid}/home/requisition/{jid}?c={corp}",
                                    posted if re.match(r"\d{4}-\d\d-\d\d", posted) else "", bool(REMOTE_RE.search(loc)), req_id=jid, ats_id=jid,
                                    detail_url=f"https://{host}/ux/ats/careersite/{sid}/home/requisition/{jid}?c={corp}"))
                if len(rows) < 25 or page_no * 25 >= (dd.get("totalCount") or 10**9):
                    break
            return out

        if company["ats"] == "joinus":
            # join-us.it (HCMS): l'app web chiama un'API JSON con chiave pubblica nell'intestazione (`x-api-key`, la stessa del sito)
            host = token
            hdr = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": BROWSER_UA,
                   "Origin": f"https://{host}", "Referer": f"https://{host}/", "x-api-key": company["jus_key"], "x-api-lang": "IT"}
            out, seen_ids = [], set()

            def pick(d, names):
                low = {k.lower(): v for k, v in d.items()}
                for n in names:
                    v = low.get(n.lower())
                    if v not in (None, "", []):
                        return v
                return ""

            for page_no in range(1, 61):
                body = json.dumps({"PageNumber": page_no, "RecordsPerPage": 50, "CategoriaID": None, "GiorniPubblicazione": None, "Keyword": None,
                                   "SedeID": None, "SocietaID": None, "ModalitaLavoro": None, "PersonasProfile": None,
                                   "EsperienzaRichiesta": [], "TitoloDiStudioID": None}).encode()
                req = urllib.request.Request(company["jus_api"], data=body, headers=hdr)
                with open_with_retry(req) as resp:
                    data = json.load(resp)
                rows = None
                if isinstance(data, list):
                    rows = data
                else:
                    stack = [data]
                    while stack and rows is None:
                        cur = stack.pop(0)
                        for k, v in (cur.items() if isinstance(cur, dict) else []):
                            if isinstance(v, list) and v and isinstance(v[0], dict):
                                rows = v
                                break
                            if isinstance(v, dict):
                                stack.append(v)
                if not rows:
                    if page_no == 1:
                        raise RuntimeError("join-us: nessun elenco nella risposta, chiavi: " + ",".join(list(data)[:10] if isinstance(data, dict) else []))
                    break
                if page_no == 1:
                    WARNINGS.append(f"join-us {company['name']}: campi del primo annuncio: " + ",".join(list(rows[0])[:30]))
                for r in rows:
                    jid = str(pick(r, ["PubblicazioneID", "AnnuncioID", "ID", "Id", "IDPubblicazione"]))
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    title = pick(r, ["Titolo", "TitoloPubblicazione", "TitoloAnnuncio", "Descrizione", "Posizione", "Title"])
                    loc = pick(r, ["Sedi", "Sede", "SedeDescrizione", "Localita", "Luogo", "DescrizioneSede", "Citta"])
                    if isinstance(loc, list):
                        loc = "; ".join(", ".join(str(v) for v in x.values() if isinstance(v, str) and v)[:80] if isinstance(x, dict) else str(x) for x in loc[:4])
                    date = str(pick(r, ["DataPubblicazione", "DataInizioPubblicazione", "Data"]))[:10]
                    mode = parse_mode(str(pick(r, ["ModalitaLavoro", "ModalitaLavoroDescrizione"])))
                    out.append(norm(company, str(title), str(loc), f"https://{host}/advert/{jid}",
                                    date if re.match(r"\d{4}-\d\d-\d\d", date) else "", bool(REMOTE_RE.search(str(loc))),
                                    req_id=jid, ats_id=jid, mode=mode, text=strip_html(str(pick(r, ["Descrizione"])))))
                if len(rows) < 50:
                    break
            return out

        if company["ats"] == "lufthansa":
            # Lufthansa Group: API di ricerca `api-apply.lufthansagroup.careers/search/?data=<json>` (pubblica, a pagine di 100)
            out, first = [], 1
            for _ in range(15):
                crit = {"SearchParameters": {"FirstItem": first, "CountItem": 100},
                        "SearchCriteria": [{"CriterionName": "PublicationChannel.Code", "CriterionValue": ["12"]},
                                           {"CriterionName": "TargetGroup.Code", "CriterionValue": ["4"]}], "LanguageCode": "EN"}
                data = get_json_h("https://api-apply.lufthansagroup.careers/search/?data=" + urllib.parse.quote(json.dumps(crit, separators=(",", ":"))),
                                  {"Accept": "application/json", "User-Agent": BROWSER_UA, "Origin": "https://apply.lufthansagroup.careers",
                                   "Referer": "https://apply.lufthansagroup.careers/"})
                res = data.get("SearchResult") or {}
                items = res.get("SearchResultItems") or []

                def strs(x, depth=0):
                    if isinstance(x, str):
                        return [x]
                    if isinstance(x, dict) and depth < 3:
                        return [t for k, v in x.items() if re.search(r"city|country|name|region", k, re.I) for t in strs(v, depth + 1)]
                    if isinstance(x, list) and depth < 3:
                        return [t for v in x for t in strs(v, depth + 1)]
                    return []
                for it in items:
                    d = it.get("MatchedObjectDescriptor") or {}
                    jid, title = str(it.get("MatchedObjectId") or d.get("ID") or ""), (d.get("PositionTitle") or "").strip()
                    if not jid or not title:
                        continue
                    loc = "; ".join(dict.fromkeys(strs(d.get("PositionLocation"))))[:200]
                    uri = d.get("PositionURI") or d.get("ApplyURI")
                    if isinstance(uri, list):
                        uri = uri[0] if uri else ""
                    extra = " ".join(" ".join(strs(d.get(k))) for k in ("JobCategory", "CareerLevel", "PositionOfferingType", "PositionSchedule"))
                    out.append(norm(company, title, loc, uri or f"https://apply.lufthansagroup.careers/#/{jid}", str(d.get("PublicationStartDate") or "")[:10],
                                    bool(REMOTE_RE.search(loc)), req_id=jid, ats_id=jid, text=extra))
                first += len(items)
                if len(items) < 100 or first > int(res.get("SearchResultCountAll") or 0):
                    break
            if not out:
                raise RuntimeError("lufthansa: nessun annuncio")
            return out

        if company["ats"] == "strapi_basic":
            # BasicNet (Kappa, Sebago...): API Strapi pubblica `<api>/api/front-end/job-posts`
            out, page_n = [], 1
            while page_n <= 20:
                data = get_json_h(f"{company['sb_api']}/api/front-end/job-posts?sort[0]=createdAt%3Adesc&pageSize=100&page={page_n}",
                                  {"Accept": "application/json", "User-Agent": BROWSER_UA, "Origin": f"https://{token}", "Referer": f"https://{token}/"})
                rows = data.get("results") or []
                for r in rows:
                    jid, title = str(r.get("id") or ""), (r.get("title") or "").strip()
                    if not jid or not title or r.get("archived"):
                        continue
                    body = " ".join(strip_html(str(r.get(k) or "")) for k in ("description", "responsabilities", "benefits", "payDetails"))
                    out.append(norm(company, title, str(r.get("location") or ""), f"https://{token}/jobs/{r.get('slug') or jid}",
                                    str(r.get("publishedAt") or r.get("createdAt") or "")[:10], r.get("contractMode") == "remote", req_id=jid, ats_id=jid,
                                    text=body + " " + str(r.get("contractType") or "") + " " + str(r.get("contractTime") or ""),
                                    mode=parse_mode(r.get("contractMode"))))
                pg = data.get("pagination") or {}
                if not rows or page_n >= int(pg.get("pageCount") or 1):
                    break
                page_n += 1
            if not out:
                raise RuntimeError("strapi_basic: nessun annuncio")
            return out

        if company["ats"] == "gh_careers":
            # Sito carriere Next.js su Greenhouse (es. Vinted): `/_next/data/<buildId>/en/jobs.json` contiene `jobs.dataMap` con tutte le bacheche
            page = get_text(f"https://{token}/jobs", limit=8_000_000)    # il buildId sta in fondo a una pagina da oltre 1 MB
            m = re.search(r'"buildId":"([^"]+)"', page) or re.search(r"/_next/static/([\w-]{8,})/_buildManifest", page)
            if not m:
                raise RuntimeError("gh_careers: buildId non trovato")
            data = get_json_h(f"https://{token}/_next/data/{m.group(1)}/en/jobs.json",
                              {"Accept": "*/*", "User-Agent": BROWSER_UA, "x-nextjs-data": "1", "Referer": f"https://{token}/jobs"})
            stack, dmap = [data], None
            while stack and dmap is None:
                cur = stack.pop(0)
                if isinstance(cur, dict):
                    if isinstance(cur.get("dataMap"), dict):
                        dmap = cur["dataMap"]
                        break
                    stack.extend(v for v in cur.values() if isinstance(v, (dict, list)))
                elif isinstance(cur, list):
                    stack.extend(v for v in cur if isinstance(v, (dict, list)))
            if dmap is None:
                raise RuntimeError("gh_careers: dataMap non trovato")
            out, seen_ids = [], set()
            for board in dmap.values():
                for r in (board.get("jobs") if isinstance(board, dict) else None) or []:
                    jid, title = str(r.get("id") or ""), (r.get("title") or "").strip()
                    if not jid or not title or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    lc = r.get("location")
                    loc = (lc.get("name") if isinstance(lc, dict) else lc) or ""
                    if not loc:
                        loc = r.get("company_name") or ""
                    out.append(norm(company, title, str(loc), r.get("absolute_url") or f"https://{token}/jobs/{jid}",
                                    str(r.get("first_published") or r.get("updated_at") or "")[:10], bool(REMOTE_RE.search(str(loc))),
                                    req_id=str(r.get("requisition_id") or jid), ats_id=jid, text=strip_html(str(r.get("content") or ""))))
            if not out:
                raise RuntimeError("gh_careers: nessun annuncio")
            return out

        if company["ats"] == "pinpoint":
            # Pinpoint (es. DAZN): elenco JSON pubblico `<sito>/postings.json`, con descrizione, compenso e tipo di sede
            data = get_json_h(f"https://{token}/postings.json", {"Accept": "application/json", "User-Agent": BROWSER_UA, "X-Requested-With": "XMLHttpRequest",
                                                                  "Referer": f"https://{token}/"})
            out = []
            for r in data.get("data") or []:
                jid, title = str(r.get("id") or ""), (r.get("title") or "").strip()
                if not jid or not title:
                    continue
                lc = r.get("location") or {}
                loc = ", ".join(x for x in (lc.get("city"), lc.get("province"), lc.get("name")) if x)
                url = r.get("url") or (f"https://{token}{r['path']}" if r.get("path") else f"https://{token}/#{jid}")
                body = " ".join(strip_html(str(r.get(k) or "")) for k in ("description", "key_responsibilities", "skills_knowledge_expertise", "benefits"))
                if r.get("compensation_minimum") or r.get("compensation_maximum"):
                    body += f" Salary {r.get('compensation_currency') or ''} {r.get('compensation_minimum') or ''} - {r.get('compensation_maximum') or ''} {r.get('compensation_frequency') or ''}"
                out.append(norm(company, title, loc, url, "", bool(REMOTE_RE.search(loc)) or r.get("workplace_type") == "remote", req_id=jid, ats_id=jid,
                                text=body, mode=parse_mode(r.get("workplace_type_text") or r.get("workplace_type"))))
            if not out:
                raise RuntimeError("pinpoint: nessun annuncio")
            return out

        if company["ats"] == "bendingspoons":
            # Bending Spoons (Next.js): l'elenco completo e' nel `__NEXT_DATA__` della home (props.pageProps.list)
            page = get_text(f"https://{token}/")
            m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S)
            if not m:
                raise RuntimeError("bendingspoons: __NEXT_DATA__ non trovato")
            rows = (((json.loads(m.group(1)).get("props") or {}).get("pageProps") or {}).get("list")) or []

            def flat(x):
                if isinstance(x, str):
                    return strip_html(x)
                if isinstance(x, dict):
                    return " ".join(flat(v) for v in x.values() if isinstance(v, (str, dict, list)))
                if isinstance(x, list):
                    return " ".join(flat(v) for v in x)
                return ""
            out = []
            for r in rows:
                jid, title = str(r.get("id") or ""), (r.get("jobTitle") or "").strip()
                if not jid or not title or r.get("status") not in (None, "active"):
                    continue
                locs = r.get("officeLocations") or []
                loc = "; ".join(dict.fromkeys(
                    (x if isinstance(x, str) else str(x.get("title") or ((x.get("country") or {}).get("name") if isinstance(x.get("country"), dict) else "") or "")) for x in locs
                    if isinstance(x, (str, dict))))
                body = " ".join(flat(r.get(k)) for k in ("highLevelDescription", "responsibilities", "requirements", "typesOfContract", "typesOfWork"))
                out.append(norm(company, title, loc, f"https://{token}/positions/{jid}", "", bool(REMOTE_RE.search(loc)), req_id=jid, ats_id=jid, text=body))
            if not out:
                raise RuntimeError("bendingspoons: nessun annuncio")
            return out

        if company["ats"] == "siad":
            # SIAD (portale Liferay "lavoraconnoi"): elenco completo con macroAreaId=-1, una riga per annuncio
            inst = "it_sorintlab_liferay_lavoraconnoi_web_portlet_LavoraConNoiPortlet_INSTANCE_0KBFGBOnsvlG"
            url = (f"https://{token}/home?p_p_id={inst}&p_p_lifecycle=0&p_p_state=normal&p_p_mode=view&_{inst}_macroAreaId=-1"
                   f"&_{inst}_mvcPath=%2Flavoraconnoi%2Flavoraconnoi.jsp&_{inst}_viewLavoraConNoi=true")
            page = get_text(url)
            out = []
            for blk in page.split('class="lavoraconnoi-row"')[1:]:
                m = re.search(r'lavoraconnoi-titolo"><a href="([^"]+)"[^>]*>(.*?)</a>', blk, re.S)
                if not m:
                    continue
                href, title = html.unescape(m.group(1)), strip_html(m.group(2))
                loc = (re.search(r'lavoraconnoi-luogo">(.*?)</div>', blk, re.S) or [None, ""])[1]
                soc = (re.search(r'lavoraconnoi-societa">(.*?)</div>', blk, re.S) or [None, ""])[1]
                area = " ".join(strip_html(a) for a in re.findall(r'lavoraconnoi-area">(.*?)</div>', blk, re.S))
                dm = re.search(r'lavoraconnoi-data">([A-Za-z]{3} \d{1,2}, \d{4})<', blk)
                try:
                    date = time.strftime("%Y-%m-%d", time.strptime(dm.group(1), "%b %d, %Y")) if dm else ""
                except ValueError:
                    date = ""
                pid = re.search(r"profiloId=(\d+)", href)
                out.append(norm(company, title, strip_html(loc), href, date, bool(REMOTE_RE.search(loc)),
                                req_id=pid.group(1) if pid else None, ats_id=pid.group(1) if pid else None, text=f"{strip_html(soc)} {area}"))
            if not out:
                raise RuntimeError("siad: nessun annuncio nella pagina")
            return out

        if company["ats"] == "ferrero":
            # Ferrero Careers (Drupal): elenco paginato `/<paese>/<lingua>/jobs?page=N`, una scheda `views-row` per annuncio (tutti i paesi)
            base = f"https://{token}{company.get('fr_path', '/it/it/jobs')}"
            out, seen_ids = [], set()
            for n in range(60):
                page = get_text(f"{base}?page={n}")
                new_n = 0
                for blk in page.split('class="views-row"')[1:]:
                    m = re.search(r'<a href="(/[^"]+/jobs/[^"?#]+)"[^>]*rel="bookmark"', blk)
                    t = re.search(r'field--name-title[^>]*>(.*?)</span>', blk, re.S)
                    if not m or not t or m.group(1) in seen_ids:
                        continue
                    seen_ids.add(m.group(1))
                    new_n += 1
                    loc_raw = strip_html((re.search(r'class="location">(.*?)</div>', blk, re.S) or [None, ""])[1])
                    pm = re.search(r"\(([^)]*)\)\s*$", loc_raw)
                    loc = re.sub(r"\s*\([^)]*\)\s*$", "", loc_raw)
                    wm = (pm.group(1) if pm else "").lower()
                    mode = "Hybrid" if "ibrid" in wm or "hybrid" in wm else ("Remote" if "remot" in wm else None)
                    func = strip_html((re.search(r'field--name-field-job-function[^>]*>(.*?)</div>', blk, re.S) or [None, ""])[1])
                    ctr = strip_html((re.search(r'field--name-field-type-of-contract[^>]*>(.*?)</div>', blk, re.S) or [None, ""])[1])
                    jid = strip_html((re.search(r'field--name-field-id[^>]*>(.*?)</div>', blk, re.S) or [None, ""])[1])
                    out.append(norm(company, strip_html(t.group(1)), loc, f"https://{token}{m.group(1)}", "", mode == "Remote",
                                    req_id=jid or None, ats_id=jid or None, mode=mode, text=f"{func} {ctr} {pm.group(1) if pm else ''}"))
                if not new_n:
                    break
                time.sleep(0.4)
            if not out:
                raise RuntimeError("ferrero: nessun annuncio nella pagina")
            return out

        if company["ats"] == "gbfoods":
            # GBfoods (Star): la pagina carriere del sito elenca tutti gli annunci (schede `career-card-style`, link a talentclue)
            page = get_text(company["card_url"])
            en = {"Belgio": "Belgium", "Francia": "France", "Germania": "Germany", "Italia": "Italy", "Olanda": "Netherlands", "Spagna": "Spain"}
            out, seen_ids = [], set()
            for blk in page.split('career-card-style')[1:]:
                m = re.search(r'href="(https://[^"]+talentclue[^"]+)"', blk)
                t = re.search(r'<h3[^>]*title="([^"]+)"', blk)
                if not m or not t or m.group(1) in seen_ids:
                    continue
                seen_ids.add(m.group(1))
                loc = strip_html((re.search(r'<p class="body_3[^>]*>(.*?)</p>', blk, re.S) or [None, ""])[1])
                for it, e in en.items():
                    loc = loc.replace(it, e)
                dm = re.search(r"(\d{2})/(\d{2})/(\d{4})", blk)
                date = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}" if dm else ""
                wm = re.search(r"\b(Ibrida|Sul posto|Remoto)\b", strip_html(blk))
                mode = {"Ibrida": "Hybrid", "Sul posto": "Onsite", "Remoto": "Remote"}.get(wm.group(1)) if wm else None
                jid = m.group(1).rstrip("/").rsplit("/", 2)
                out.append(norm(company, html.unescape(t.group(1)).strip(), loc, m.group(1), date, mode == "Remote",
                                req_id="-".join(jid[-2:]), mode=mode))
            if not out:
                raise RuntimeError("gbfoods: nessun annuncio nella pagina")
            return out

        if company["ats"] == "cardlist":
            # Pagina carriere in HTML con un blocco per annuncio (`job-single-position-container`, es. Dainese): titolo, sede, area
            page = get_text(company["card_url"])
            out, seen_ids = [], set()
            for blk in page.split("job-single-position-container")[1:]:
                m = re.search(r'<a[^>]+href="([^"]+)"[^>]*title="([^"]+)"', blk)
                if not m or m.group(1) in seen_ids:
                    continue
                seen_ids.add(m.group(1))
                lm = re.search(r'location_on[^>]*></span>\s*([^<]+)<', blk)
                area = re.search(r'data-functional-area="([^"]*)"', blk)
                loc = html.unescape(lm.group(1)).strip() if lm else ""
                out.append(norm(company, html.unescape(m.group(2)).strip(), loc, html.unescape(m.group(1)), "", bool(REMOTE_RE.search(loc)),
                                req_id=m.group(1).rsplit("-", 1)[-1].replace(".html", ""), text=html.unescape(area.group(1)) if area else ""))
            if not out:
                raise RuntimeError("cardlist: nessun annuncio nella pagina")
            return out

        if company["ats"] == "talentadore":
            # Talentadore (es. Amer Sports): elenco JSON pubblico `ats.talentadore.com/positions/<id>/json`, con la descrizione
            data = get_json_h(f"https://ats.talentadore.com/positions/{company['ta_id']}/json?v=2&language=&display_description=job_description&categories=tags_and_extras",
                              {"Accept": "application/json", "User-Agent": BROWSER_UA, "Origin": f"https://{token}", "Referer": f"https://{token}/"})
            out = []
            for r in data.get("jobs") or []:
                jid, title = str(r.get("id") or ""), (r.get("name") or "").strip()
                if not jid or not title:
                    continue
                loc = ", ".join(x for x in (r.get("city"), r.get("country")) if x)
                out.append(norm(company, title, loc, r.get("link") or f"https://{token}/#{jid}", str(r.get("start_date") or r.get("updated") or "")[:10],
                                bool(REMOTE_RE.search(loc)), req_id=jid, ats_id=jid, text=str(r.get("description_text") or "")))
            if not out:
                raise RuntimeError("talentadore: nessun annuncio nella risposta")
            return out

        if company["ats"] == "lumesse":
            # Lumesse TalentLink (es. Bulgari): REST `<api>/fo/rest/jobs` con l'utente ospite pubblico del front-end (`lm_user`)
            hdr = {"Accept": "application/json", "Content-Type": "application/json", "User-Agent": BROWSER_UA, "username": company["lm_user"],
                   "password": "guest", "lumesse-language": "EN", "Origin": company.get("lm_origin", f"https://{token}"), "Referer": company.get("lm_origin", f"https://{token}") + "/"}
            out, seen_ids, first = [], set(), 0
            for _ in range(20):
                req = urllib.request.Request(f"{company['lm_api']}/fo/rest/jobs?firstResult={first}&maxResults=100&sortBy=DPOSTINGSTART&sortOrder=desc",
                                             data=b'{"searchCriteria":{}}', headers=hdr)
                with open_with_retry(req) as resp:
                    data = json.load(resp)
                rows = data.get("jobs") or []
                for r in rows:
                    f = r.get("jobFields") or {}
                    jid = str(r.get("id") or f.get("id") or "")
                    title = (f.get("jobTitle") or f.get("sJobTitle") or "").strip()
                    if not jid or not title or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    loc = str(f.get("FFIELD005_001") or "")
                    ms = f.get("DPOSTINGSTART")
                    date = time.strftime("%Y-%m-%d", time.gmtime(ms / 1000)) if isinstance(ms, (int, float)) else ""
                    body = " ".join(strip_html(str(c.get("content") or "")) for c in (r.get("customFields") or []) if isinstance(c, dict))
                    wm = f.get("WorkMode")
                    out.append(norm(company, title, loc, (company["lm_link"].format(id=jid, title=urllib.parse.quote(title)) if company.get("lm_link") else f"https://{token}/FO/{company['lm_user'].split(':')[0]}/details.html?jobId={jid}"), date, bool(REMOTE_RE.search(loc)), req_id=jid, ats_id=jid,
                                    text=body, mode=parse_mode(wm[0] if isinstance(wm, list) and wm else None)))
                    if company.get("lm_link"):   # vecchio indirizzo (404): migra le candidature gia' registrate
                        out[-1]["alias"] = f"https://{token}/FO/{company['lm_user'].split(':')[0]}/details.html?jobId={jid}"
                first += len(rows)
                if len(rows) < 100:
                    break
            return out

        if company["ats"] == "safilo":
            # Safilo (Lumesse TalentLink dietro un'API propria del sito): elenco pubblico `/api/job-offers`
            data = get_json_h("https://www.safilogroup.com/api/job-offers",
                              {"Accept": "application/json", "Accept-Language": "en-US", "User-Agent": BROWSER_UA,
                               "Referer": "https://www.safilogroup.com/en/people/work"})
            rows = data if isinstance(data, list) else []
            out = []
            for r in rows:
                jid = str(r.get("id") or "")
                title = (r.get("jobAdTitle") or "").strip()
                if not jid or not title:
                    continue
                dl = ((r.get("opening") or {}).get("defaultJobLocation") or {})
                loc = ", ".join(x for x in (dl.get("city"), dl.get("country")) if x)
                lov = " ".join(str(x.get("value") or "") for x in (r.get("lovs") or []) if isinstance(x, dict))
                out.append(norm(company, title, loc, f"https://www.safilogroup.com/apply.html?jobId={jid}", "", bool(REMOTE_RE.search(loc)),
                                req_id=jid, ats_id=jid, text=f"{r.get('areaFunzionale') or ''} {lov}".strip()))
            if not out:
                raise RuntimeError("safilo: nessun annuncio nella risposta")
            return out

        if company["ats"] == "kundenheimat":
            # Kundenheimat (career site Next.js, es. Fresenius): API pubblica `<api>/job-search`, la stessa che usa la pagina
            hdr = {"Accept": "application/json", "Accept-Language": "en-US", "User-Agent": BROWSER_UA,
                   "Origin": f"https://{token}", "Referer": f"https://{token}/"}
            out, seen_ids, offset = [], set(), 0
            for _ in range(60):
                data = get_json_h(f"{company['kh_api']}/job-search?termIds=%7E%28%7E%29&limit=100&offset={offset}&includeTermCounts=false", hdr)
                rows, stack = None, [data]
                if isinstance(data, list):
                    rows = data
                while stack and rows is None:
                    cur = stack.pop(0)
                    for k, v in (cur.items() if isinstance(cur, dict) else []):
                        if isinstance(v, list) and v and isinstance(v[0], dict):
                            rows = v
                            break
                        if isinstance(v, dict):
                            stack.append(v)
                if not rows:
                    if offset == 0:
                        raise RuntimeError("kundenheimat: nessun elenco, chiavi: " + ",".join(list(data)[:10] if isinstance(data, dict) else []))
                    break
                if offset == 0:
                    WARNINGS.append(f"kundenheimat {company['name']}: campi del primo annuncio: " + ",".join(list(rows[0])[:30]) + " | " + json.dumps(rows[0], ensure_ascii=False)[:600])
                new = 0
                for r in rows:
                    low = {k.lower(): v for k, v in r.items()}
                    jid = str(low.get("id") or low.get("jobadid") or low.get("slug") or "")
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    new += 1
                    title = low.get("title") or low.get("jobtitle") or low.get("name") or ""
                    locv = low.get("locations") or low.get("location") or low.get("city") or ""
                    if isinstance(locv, list):
                        locv = "; ".join(", ".join(str(v) for v in x.values() if isinstance(v, str) and v)[:80] if isinstance(x, dict) else str(x) for x in locv[:4])
                    elif isinstance(locv, dict):
                        locv = ", ".join(str(v) for v in locv.values() if isinstance(v, str) and v)
                    date = str(low.get("publishdate") or low.get("publishedat") or low.get("createdat") or low.get("date") or "")[:10]
                    url = low.get("url") or low.get("link") or f"https://{token}/job-search/{jid}"
                    out.append(norm(company, str(title), str(locv), url if str(url).startswith("http") else f"https://{token}{url}",
                                    date if re.match(r"\d{4}-\d\d-\d\d", date) else "", bool(REMOTE_RE.search(str(locv))), req_id=jid, ats_id=jid))
                if not new or len(rows) < 100:
                    break
                offset += 100
            return out

        if company["ats"] == "talentry":
            # Talentry (es. Carrefour Italia): API pubblica `<host>/api/v1/tenants/<id>/jobs/list`, la stessa del sito carriere
            host, tid = token, company["ty_tenant"]
            out, seen_ids, offset = [], set(), 0
            for _ in range(60):
                data = get_json(f"https://{host}/api/v1/tenants/{tid}/jobs/list?sort=lastChangeDate&desc=1&pageSize=100&offset={offset}")
                rows = data.get("list") or []
                for r in rows:
                    jid = str(r.get("id") or "")
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    tr = r.get("translations") or {}
                    title = ((tr.get("it") or tr.get("en") or next(iter(tr.values()), {})) or {}).get("name") or ""
                    places = []
                    for l in (r.get("locations") or [])[:4]:
                        ltr = l.get("translations") or {}
                        nm = ((ltr.get("it") or ltr.get("en") or next(iter(ltr.values()), {})) or {}).get("name") or ""
                        places.append(f"{nm}, {l.get('country')}" if l.get("country") else nm)
                    out.append(norm(company, title, "; ".join(x for x in places if x),
                                    f"{company['ty_site']}?id={jid}", str(r.get("creationDate") or "")[:10], False, req_id=jid, ats_id=jid))
                if len(rows) < 100:
                    break
                offset += 100
            return out

        if company["ats"] == "mcloud":
            # Google Cloud Talent / m-cloud (es. Stellantis): `jobsapi-google.m-cloud.io/api/job/search`, la stessa API del sito carriere
            out, seen_ids, offset = [], set(), 0
            for _ in range(40):
                data = get_json(f"https://jobsapi-google.m-cloud.io/api/job/search?pageSize=50&offset={offset}"
                                f"&companyName={urllib.parse.quote(company['mc_company'], safe='')}&orderBy=posting_publish_time%20desc"
                                f"&queryLanguageCode=en-US&disableSpellCheck=true&enableBroadening=true")
                rows = data.get("searchResults") or []
                if not rows and offset == 0:
                    raise RuntimeError("m-cloud: nessun risultato, chiavi: " + ",".join(list(data)[:8]))
                if offset == 0:
                    WARNINGS.append(f"m-cloud {company['name']}: campi del primo annuncio: " + json.dumps(rows[0].get("job"), ensure_ascii=False)[:700])
                for r in rows:
                    j = r.get("job") or {}
                    jid = str(j.get("ref") or j.get("requisition_id") or j.get("name") or "")
                    if not jid or jid in seen_ids:
                        continue
                    seen_ids.add(jid)
                    locs = j.get("google_locations") or []
                    loc = "; ".join(str(l.get("address") or ", ".join(x for x in (l.get("city"), l.get("country")) if x)) for l in locs[:4])
                    url = j.get("url") or j.get("apply_url") or ""
                    if not url:
                        for u in (j.get("application_info") or {}).get("uris") or []:
                            url = u
                            break
                    url = url or f"https://careers.stellantis.com/job/?ref={jid}"
                    date = str(j.get("posting_publish_time") or j.get("create_date") or "")[:10]
                    out.append(norm(company, j.get("title") or j.get("job_title") or "", loc, url,
                                    date if re.match(r"\d{4}-\d\d-\d\d", date) else "", False, req_id=jid, ats_id=jid,
                                    text=strip_html(str(j.get("description") or ""))))
                if len(rows) < 1 or offset + len(rows) >= (data.get("totalHits") or 0):
                    break
                offset += len(rows)
            return out

        if company["ats"] == "emirates":
            # Emirates Group Careers: API pubblica `/api/v1/jobs` (elenco completo con descrizione); stessa chiamata della pagina "Search and apply"
            data = get_json(f"https://{token}/api/v1/jobs?title=&brand=&category=&location=&jobcategory=&showAll=false", ua=BROWSER_UA)
            out, seen_ids = [], set()
            for r in data.get("data") or []:
                jid = str(r.get("reqid") or r.get("reqno") or "")
                if not jid or jid in seen_ids:
                    continue
                seen_ids.add(jid)
                loc = ", ".join(x for x in (r.get("city"), r.get("country")) if x) or r.get("location") or ""
                ts = r.get("postingdate")
                date = _iso_date_ts(int(ts) // 1000) if isinstance(ts, (int, float)) else ""
                out.append(norm(company, r.get("title"), loc, f"https://{token}/search-and-apply/{jid}", date, False,
                                req_id=jid, ats_id=jid, text=strip_html(str(r.get("jobdescription") or ""))))
            return out

        if company["ats"] == "recruitee":
            # Recruitee: API pubblica `https://<host>/api/offers/` (testo gia' nel feed)
            data = get_json(f"https://{token}/api/offers/")
            out = []
            for o in data.get("offers", []):
                locs = o.get("locations") or []
                loc = ", ".join(x for x in (o.get("city"), (locs[0].get("country") if locs else "")) if x) or o.get("location") or ""
                url = o.get("careers_url") or f"https://{token}/o/{o.get('slug')}"
                body = strip_html(html.unescape((o.get("description") or "") + " " + (o.get("requirements") or "")))
                out.append(norm(company, o.get("title"), loc, url, str(o.get("created_at") or o.get("updated_at") or "")[:10],
                                bool(o.get("remote")) or bool(REMOTE_RE.search(loc)), text=body, ats_id=o.get("id") or o.get("slug")))
            return out

        if company["ats"] == "adp":
            # ADP Workforce Now (career center): elenco pubblico delle requisition; `adp_cid` e `adp_ccid` dall'indirizzo della pagina
            data = get_json("https://workforcenow.adp.com/mascsr/default/careercenter/public/events/staffing/v1/job-requisitions"
                            f"?cid={company['adp_cid']}&ccId={company['adp_ccid']}&lang=en_US&$top=200")
            out = []
            for r in data.get("jobRequisitions", []):
                locs = r.get("requisitionLocations") or []
                addr = (locs[0].get("address") or {}) if locs else {}
                loc = ", ".join(x for x in (addr.get("cityName"), (addr.get("countryCode") or {}).get("shortName") if isinstance(addr.get("countryCode"), dict) else addr.get("countryCode")) if x)
                date = ""
                for f in (r.get("customFieldGroup") or {}).get("dateFields", []):
                    if (f.get("nameCode") or {}).get("codeValue") == "PostingDate":
                        date = str(f.get("dateValue") or "")[:10]
                out.append(norm(company, r.get("requisitionTitle"), loc,
                                f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={company['adp_cid']}&ccId={company['adp_ccid']}&lang=en_US&selectedMenuKey=CurrentOpenings&jobId={r.get('clientRequisitionID') or ''}",
                                date, bool(REMOTE_RE.search(loc)), req_id=str(r.get("clientRequisitionID") or r.get("itemID") or ""), ats_id=r.get("itemID")))
            return out

        if company["ats"] == "careerpuck":
            # CareerPuck (bacheca che aggrega ATS, es. Armani via PCRecruiter): API pubblica, testo gia' nel feed (HTML escapato)
            data = get_json(f"https://api.careerpuck.com/v1/public/job-boards/{token}")
            out = []
            for j in data.get("jobs", []):
                loc = j.get("location") or ""
                url = j.get("publicUrl") or f"https://app.careerpuck.com/job-board/{token}/job/{j.get('atsSourceId') or j.get('permalink')}"
                body = strip_html(html.unescape(html.unescape(j.get("content") or "")))
                out.append(norm(company, j.get("title"), loc, url, str(j.get("postedAt") or "")[:10],
                                REMOTE_RE.search(loc) or j.get("workplaceType") == "remote",
                                text=body + " " + (j.get("salaryDescription") or ""), ats_id=j.get("permalink"),
                                mode=parse_mode(j.get("workplaceType"))))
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
                                text=body, ats_id=j.get("id"), mode=parse_mode(j.get("workplaceType"))))
            return out

        if company["ats"] == "ashby":
            data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}")
            out = []
            for j in data.get("jobs", []):
                loc = j.get("location") or ""
                remote = j.get("isRemote") or REMOTE_RE.search(loc)
                body = j.get("descriptionPlain") or strip_html(j.get("descriptionHtml"))
                out.append(norm(company, j.get("title"), loc, j.get("jobUrl"),
                                (j.get("publishedAt") or "")[:10], remote, text=body, ats_id=j.get("id"),
                                mode=parse_mode(j.get("workplaceType")) or ("Remote" if j.get("isRemote") else None)))
            return out

        if company["ats"] == "workday":
            # Endpoint CXS dei siti Workday: ricerca per parola chiave, paginazione a 20.
            # "sites": alcune aziende (es. Becton Dickinson) hanno un sito Workday per paese: si cicla su tutti
            host = company["host"]
            out = []
            for site in company.get("sites") or [company["site"]]:
                n_before = len(out)
                try:
                    api = f"https://{host}/wday/cxs/{token}/{site}"
                    applied = None  # filtro paese: si ricava dai filtri (facets) della prima risposta, se il sito ne ha
                    # LEGO e Mars: solo 2 ricerche ("queries" in COMPANIES), per restare sotto il limite di richieste di Workday
                    for query in company.get("queries", ("business intelligence", "power bi", "analytics", "insights")):
                        offset = 0
                        total = None  # Workday riporta "total" solo nella prima pagina: lo si ricorda
                        while offset < WORKDAY_MAX_OFFSET:
                            def post(facets):
                                payload = json.dumps({"appliedFacets": facets, "limit": 20,
                                                      "offset": offset, "searchText": query}).encode()
                                req = urllib.request.Request(api + "/jobs", data=payload, headers={
                                    "Content-Type": "application/json", "Accept": "application/json",
                                    "User-Agent": BROWSER_UA, "Accept-Language": "en-US,en;q=0.9"})
                                with open_with_retry(req) as resp:
                                    return json.load(resp)
                            data = post(applied or {})
                            time.sleep(WORKDAY_PAUSE)  # pausa tra le pagine, per non farsi limitare da Workday
                            if applied is None:
                                ids = workday_europe_ids(data)
                                applied = {"locationCountry": ids} if ids else {}
                                if applied:  # si rifa' la prima richiesta gia' filtrata per paese
                                    data = post(applied)
                                    time.sleep(WORKDAY_PAUSE)
                            postings = data.get("jobPostings", [])
                            if total is None or data.get("total"):
                                total = data.get("total") or total or 0
                            for j in postings:
                                loc = j.get("locationsText") or ""
                                path = j.get("externalPath", "")
                                url = (company.get("job_base") or f"https://{host}/{site}") + path
                                # l'ultimo pezzo del percorso dopo "_" e' l'id della requisition (uguale tra sedi)
                                req_id = path.rsplit("_", 1)[-1] if "_" in path else None
                                out.append(norm(company, j.get("title"), loc, url, "", REMOTE_RE.search(loc),
                                                req_id=req_id, detail_url=api + path))
                                out[-1]["geo_eu"] = bool(applied)  # gia' filtrato per paese europeo dal sito
                            offset += 20
                            if not postings or offset >= (total or 0):
                                break

                except urllib.error.HTTPError as exc:
                    if len(company.get("sites") or []) < 2:
                        raise
                    if exc.code != 404:  # 404 = sito per quel paese inesistente: si salta in silenzio
                        WARNINGS.append(f"{company['name']}: sito {site} non letto (HTTP {exc.code})")
                    continue
                if len(company.get("sites") or []) > 1 and len(out) > n_before:
                    WARNINGS.append(f"{company['name']}: sito {site}: {len(out) - n_before} annunci")
            return out

        if company["ats"] == "successfactors":
            return fetch_successfactors(company)

        if company["ats"] == "listing":
            return fetch_listing(company)

        if company["ats"] == "sfxml":
            return fetch_sf_xml(company)

        if company["ats"] == "oracle":
            return fetch_oracle(company)

        if company["ats"] == "amazon":
            return fetch_amazon(company)

        if company["ats"] == "sitemap_jobs":
            return fetch_sitemap_jobs(company)

        if company["ats"] == "eightfold":
            return fetch_eightfold(company)

        if company["ats"] == "phenom":
            return fetch_phenom(company)

        if company["ats"] == "avature":
            return fetch_avature(company)

        if company["ats"] == "lvmh":
            return fetch_lvmh(company)

        if company["ats"] == "a2a_hr":
            return fetch_a2a(company)

        if company["ats"] == "jobs_json":
            return fetch_jobs_json(company)

        if company["ats"] == "zoho":
            return fetch_zoho(company)

        if company["ats"] == "bcdirect":
            return fetch_bcdirect(company)

        if company["ats"] == "clinch":
            return fetch_clinch(company)

        if company["ats"] == "arca24":
            return fetch_arca24(company)

        if company["ats"] == "altamira":
            return fetch_altamira(company)

        if company["ats"] == "talentsoft_rss":
            return fetch_talentsoft_rss(company)

        if company["ats"] == "sf_rss":
            return fetch_sf_rss(company)

        if company["ats"] == "teamtailor":
            return fetch_teamtailor(company)

        if company["ats"] == "taleo":
            return fetch_taleo(company)

        if company["ats"] == "workable":
            return fetch_workable(company)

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
                                        detail_url=f"https://api.smartrecruiters.com/v1/companies/{token}/postings/{j.get('id')}",
                                        mode="Hybrid" if loc.get("hybrid") else ("Remote" if loc.get("remote") else None)))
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


_WD_LOCKS = {}
_WD_LOCKS_GUARD = threading.Lock()
_WD_FAILS = {}
WORKDAY_MAX_FAILS = 3  # dopo tanti 429 di fila sullo stesso sito si saltano i dettagli restanti


def fetch_text(job):
    """Legge il corpo dell'annuncio quando il feed non lo include (Workday, SmartRecruiters)."""
    if job["text"] or not job["detail_url"]:
        return job["text"]
    try:
        if job["ats"] == "workday":
            host = urllib.parse.urlparse(job["detail_url"]).netloc
            with _WD_LOCKS_GUARD:
                lock = _WD_LOCKS.setdefault(host, threading.Lock())
            with lock:  # un dettaglio alla volta per sito, con pausa: evita i 429
                if _WD_FAILS.get(host, 0) >= WORKDAY_MAX_FAILS:
                    # il sito sta limitando le richieste: si rinuncia ai dettagli restanti (non in cache, ripresi al prossimo run)
                    DETAIL_ERRORS.append(f"{job['company']}: dettaglio saltato (troppi 429 consecutivi)")
                    return ""
                time.sleep(WORKDAY_DETAIL_PAUSE)
                try:
                    data = get_json(job["detail_url"], ua=BROWSER_UA, attempts=2)  # un solo nuovo tentativo, dopo 10 s
                    _WD_FAILS[host] = 0
                except urllib.error.HTTPError as exc:
                    if exc.code == 429:
                        _WD_FAILS[host] = _WD_FAILS.get(host, 0) + 1
                    raise
        elif job["ats"] == "cornerstone":
            # la pagina dell'annuncio contiene la descrizione completa nei dati iniziali, con i caratteri speciali scritti come \uXXXX
            raw = get_text(job["detail_url"], ua="bi-job-board/1.0", limit=600_000)
            parts = []
            for m in re.finditer(r'"((?:[^"\\]|\\.){200,}?)"', raw):   # stringhe JSON lunghe che contengono l'HTML della descrizione
                if "job-detail" in m.group(1) or "\\u003c" in m.group(1):
                    try:
                        parts.append(json.loads('"' + m.group(1) + '"'))
                    except ValueError:
                        parts.append(re.sub(r"\\u([0-9a-fA-F]{4})", lambda x: chr(int(x.group(1), 16)), m.group(1)))
            return strip_html(" ".join(parts))
        elif job["ats"] == "phenom":
            # pagina dell'annuncio: il testo e' nel codice della pagina (JSON dei dati), qui basta per Power BI e RAL
            raw = get_text(job["detail_url"], ua=BROWSER_UA, limit=600_000)
            parts = []
            for m in re.finditer(r'"(?:description|jobDescription|responsibilities|qualifications|jobSummary)"\s*:\s*"((?:[^"\\]|\\.)*)"', raw):
                try:
                    parts.append(json.loads('"' + m.group(1) + '"'))
                except ValueError:
                    parts.append(m.group(1))
            # i dati sono dentro blocchi <script>, che strip_html scarta: si leggono i campi di descrizione dal JSON
            return strip_html(" ".join(parts)) if parts else strip_html(raw)
        else:
            data = get_json(job["detail_url"], ua=BROWSER_UA if job["ats"] in ("oracle", "eightfold") else "bi-job-board/1.0")
        if job["ats"] == "oracle":
            item = (data.get("items") or [{}])[0]
            return strip_html(" ".join(str(v) for k, v in item.items() if k.endswith("Str") and isinstance(v, str)))
        if job["ats"] == "eightfold":
            return strip_html(((data.get("data") or {}).get("jobDescription")) or data.get("job_description") or "")
        if job["ats"] == "workday":
            info = data.get("jobPostingInfo") or {}
            job["detail_mode"] = parse_mode(info.get("remoteType"))
            job["detail_country"] = ((info.get("country") or {}).get("descriptor") or "")
            locs = [str(info.get("location") or "")] + [str(x) for x in (info.get("additionalLocations") or [])]
            job["detail_locs"] = [x.strip() for x in locs if x and x.strip()]   # tutte le sedi ("India - Chennai", ...), per gli annunci "3 Locations"
            return strip_html(info.get("jobDescription"))
        if job["ats"] == "workable":
            return strip_html(" ".join(str(data.get(k) or "") for k in ("description", "requirements", "benefits")))
        if job["ats"] == "smartrecruiters":
            sections = ((data.get("jobAd") or {}).get("sections") or {}).values()
            text = strip_html(" ".join((s or {}).get("text", "") for s in sections))
            comp = data.get("compensation") or {}  # campo strutturato: {"min", "max", "currency", "period"}
            if comp.get("min") and comp.get("max") and str(comp.get("period", "")).upper() == "YEARLY":
                cur = comp.get("currency") or "EUR"
                text += f" Compensation: {cur} {int(comp['min']):,} - {cur} {int(comp['max']):,} yearly".replace(",", ".")
            elif comp.get("min") and str(comp.get("period", "")).upper() == "YEARLY":   # solo minimo: "from EUR 64.000 - yearly"
                cur = comp.get("currency") or "EUR"
                text += f" Compensation: from {cur} {int(comp['min']):,} yearly".replace(",", ".")
            return text
    except Exception as exc:
        print(f"[detail] {job['company']} {job['title']}: {exc}", file=sys.stderr)
        DETAIL_ERRORS.append(f"{job['company']}: {exc}")
    return ""


CONSULTANT_IS_GRADE = {"Dell Technologies"}


FTC_RE = re.compile(
    r"(?:contract(?:ual)? type|type of contract|tipo(?:logia)? (?:di )?contratt\w*|worker type|employment type|job type|contratto)\W{0,8}(?:fixed[\s-]?term|temporary|tempo determinato|a termine)"
    r"|(?:fixed[\s-]?term|temporary) (?:contract|position|role|assignment|employment)"
    r"|contratt\w* (?:di lavoro )?a tempo determinato|assunzione a tempo determinato|tempo determinato"
    r"|maternity (?:cover|leave replacement)|sostituzione (?:di )?maternit",
    re.IGNORECASE)
PERMANENT_RE = re.compile(r"permanent|indeterminat|open[\s-]?ended|unlimited|regular", re.IGNORECASE)


def is_fixed_term(text):
    """True se il testo dichiara un contratto a termine (e non lo presenta come alternativa a uno stabile)."""
    for m in FTC_RE.finditer(text or ""):
        near = (text or "")[max(0, m.start() - 70):m.end() + 70]
        if not PERMANENT_RE.search(near):
            return True
    return False


def is_bi(job):
    check = job["title"]
    if job["company"] in CONSULTANT_IS_GRADE:  # es. Dell: "Consultant" e' un livello, non una consulenza
        check = re.sub(r"\bconsultants?\b", "", check, flags=re.IGNORECASE)
    title_ok = bool(TITLE_RE.search(job["title"])) and not EXCLUDE_RE.search(check)
    return title_ok and (job["remote"] or not job["remote_required"])


def group_jobs(jobs):
    """Unisce gli annunci identici con piu' sedi: chiave = requisition id, se c'e', altrimenti azienda + titolo."""
    groups = {}
    for j in jobs:
        if not j["url"]:
            continue
        key = (j["company"], j["req_id"] or j["title"].lower())
        g = groups.get(key)
        place = {"loc": j["location"], "url": j["url"],
                 "country": guess_country(j["location"], iso=(j["ats"] in ("smartrecruiters", "successfactors", "oracle", "eightfold", "amazon", "kundenheimat", "ferrero", "lufthansa", "sf_rss", "cornerstone")))}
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


US_STATES = "AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC"


def infer_country(title, text):
    """Paese di un annuncio senza sede nel feed: caratteri cinesi/giapponesi/coreani nel titolo, riga "Location(s) ...",
    oppure "Citta', ST" con sigla di uno stato USA nel testo. Restituisce il codice paese o ''."""
    if re.search(r"[\u3040-\u30ff]", title or ""):
        return "JP"
    if re.search(r"[\uac00-\ud7af]", title or ""):
        return "KR"
    if re.search(r"[\u4e00-\u9fff]{2,}", title or ""):
        return "CN"
    t = (text or "")[:20000]
    for m in re.finditer(r"\bLocations?(?:\(s\))?\s*:?\s*[*\u2022-]?\s*([A-Z][^|\n]{2,90}?)(?=\s{2,}|\s+(?:About|Job|Responsib|Description|Who|Our|The|What|Why|Organi[sz]ation|Company|Contract|Posted|Apply|Salary)\b|$)", t):
        cand = m.group(1)
        code = guess_country(cand, iso=True)
        if code:
            return code
        if re.search(r",\s*(?:%s)\b" % US_STATES, cand):
            return "US"
    if re.search(r"\b[A-Z][a-z]{2,}(?: [A-Z][a-z]+)*, (?:%s)\b(?!\w)" % US_STATES, t):
        return "US"
    if re.search(r"\b401\s?\(k\)|(?:salary|pay) range:?\s*\$\s?\d{2,3},\d{3}", t, re.IGNORECASE):   # benefit/stipendio tipici USA (Kraft Heinz: "Location(s) Chicago/Aon Center")
        return "US"
    return ""


NO_GEO_FILTER = {c["name"] for c in COMPANIES if c.get("no_geo_filter")}


def in_scope(job):
    """Tiene l'annuncio se almeno una sede e' in Europa o se il paese non e' riconosciuto."""
    if job.get("company") in NO_GEO_FILTER:      # aziende con flag "no_geo_filter": si tengono tutti i paesi
        return True
    return not job["countries"] or any(c in EUROPE for c in job["countries"])


def career_search_links():
    working = {c["name"].split(" (")[0] for c in COMPANIES if c["token"]}
    return [{"name": c["name"],
             "url": "https://www.google.com/search?q=" + urllib.parse.quote(f"{c['name']} business intelligence careers")}
            for c in COMPANIES if not c["token"] and c["name"] not in working]


HTML_TEMPLATE = r"""<!doctype html>
<html lang="it"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Radar BI - ruoli Business Intelligence nelle grandi aziende</title>
<link rel="icon" type="image/png" href="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAAt0lEQVR42u3bwQ3CMBAEQFdCLSmFnqgh71RBU0gICogSYYOl425O2r933t7WOu+ybK/Iab++6IWngfx78a8gspXvQsha/iOE7OVPEaqUP0QoDVCt/A4BAIDCANEfOXJdCAAAAAAAAAAAAAAAAJie6/roDgAAAAAAAAAAAAAAAAAAiAJwuz+HAgAAAAAAAAAAAAAAAAAAogCM/BXMAjD8UxRAdQCbAYsRuyHLMdtB61Eb4tzFq8zn39vMMpEtFyNyAAAAAElFTkSuQmCC">
<style>
*{box-sizing:border-box}
body{font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;background:#0b0e14;color:#d7dbe6}
.top{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:12px 24px;border-bottom:1px solid #1c2230;background:#0e121b}
.brand{font-weight:800;letter-spacing:-.02em;font-size:18px;color:#fff;margin-right:6px}.brand i{color:#f2c811;font-style:normal}
main{max-width:1560px;margin:0 auto;padding:14px 24px 40px}
.cnt{font-size:12px;color:#6b7590;margin:4px 0 10px;display:flex;gap:6px;align-items:center}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
input,select{font-family:inherit}
input[type=text]{flex:1;min-width:200px;background:#151a26;border:1px solid #232b3d;border-radius:8px;padding:9px 14px;color:#d7dbe6;font-size:13px}
input[type=text]::placeholder{color:#5d6781}
label{font-size:12px;color:#9aa3b8;display:flex;gap:6px;align-items:center;cursor:pointer}
.scroll{overflow:auto;max-height:calc(100vh - 135px)}
.scroll{scrollbar-width:none;-ms-overflow-style:none}
.scroll::-webkit-scrollbar{display:none}
html{scrollbar-width:none}
html::-webkit-scrollbar{display:none}
main{padding-bottom:12px}
.cols{display:grid;grid-template-columns:28px 112px minmax(164px,1fr) 70px 24px 130px 78px 88px 96px 112px 156px 116px 30px;gap:8px;align-items:center}
.scroll .cols{min-width:1330px}
.head{position:sticky;top:0;z-index:5;background:#0b0e14;font-size:11px;text-transform:uppercase;letter-spacing:.08em;color:#6b7590;padding:8px 10px;border-bottom:1px solid #1c2230}
.card{padding:8px 10px;border-bottom:1px solid #151b28}
.card:hover{background:#11161f}
.card.hid{opacity:.45}
.card.trkd{background:#0f1520;box-shadow:inset 3px 0 0 #2e8b57}
.card.gone .t a{text-decoration:line-through}
.logo{width:26px;height:26px;border-radius:7px;object-fit:contain;background:#fff;padding:2px}
.t{min-width:0;overflow:hidden;text-overflow:ellipsis}
.card a{color:#fff;font-weight:600;text-decoration:none;font-size:13px}
.card a:hover{color:#f2c811}
.co{font-size:13px;font-weight:500;color:#aab2c8;overflow:hidden;text-overflow:ellipsis}
.loc{font-size:13px;color:#8b95ad;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dt{font-size:12px;color:#6b7590}
.flags{display:flex;gap:4px;flex-wrap:wrap}
.flag{vertical-align:-2px;border-radius:2px}
.bi{display:flex;justify-content:center}
.cell{display:flex}
.dd{position:relative}
.ddb{padding:8px 12px;border:1px solid #232b3d;border-radius:8px;font-size:12px;background:#151a26;color:#9aa3b8;cursor:pointer;white-space:nowrap}
.ddb:hover{border-color:#34405a}
.ddb.on{border-color:#f2c811;color:#f2c811}
.ddp{position:absolute;z-index:40;top:100%;left:0;margin-top:4px;background:#121723;border:1px solid #232b3d;border-radius:10px;box-shadow:0 10px 30px rgba(0,0,0,.5);min-width:230px;max-height:340px;overflow:auto;padding:4px}
.opt{display:flex;gap:8px;align-items:center;width:100%;text-align:left;border:0;background:none;color:#d7dbe6;padding:7px 10px;font-size:13px;cursor:pointer;border-radius:6px}
.opt:hover,.opt.sel{background:#1b2336}
.opt .n{margin-left:auto;color:#6b7590;font-size:12px}
.reset{border:0;background:none;color:#f2c811;cursor:pointer;font-size:12px;text-decoration:underline}
.tool{position:relative;display:inline-grid;place-items:center;width:34px;height:34px;padding:0;border:1px solid #232b3d;border-radius:8px;background:#151a26;color:#9aa3b8;cursor:pointer}
.tool svg{width:17px;height:17px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.tool[data-tip]:hover::after,.tool[data-tip]:focus-visible::after{content:attr(data-tip);position:absolute;top:calc(100% + 6px);right:0;white-space:nowrap;background:#1b2336;color:#d7dbe6;border:1px solid #2b3550;border-radius:6px;padding:5px 9px;font-size:12px;z-index:60;pointer-events:none}
.tool:hover{border-color:#34405a;color:#d7dbe6}
#syncst{font-size:11px;color:#6b7590}
.pill{font-size:11px;padding:3px 8px;border-radius:5px;background:#1a2132;color:#9aa3b8;white-space:nowrap}
.pill.lvl{background:#1a2132;color:#9fb4e0}
.pill.mode{background:#1d1a32;color:#b4a6ec}
.pill.ral-green{background:#10301f;color:#4ade80}
.pill.ral-yellow{background:#3a3010;color:#facc15}
.pill.ral-red{background:#3a1515;color:#f87171}
.stsel{width:100%;font-size:12px;padding:5px;border:1px solid #232b3d;border-radius:6px;background:#151a26;color:#9aa3b8}
.stsel.on{background:#10301f;border-color:#2e8b57;color:#4ade80}
.stsel option{background:#151a26}
.sedi{border:0;background:none;color:#f2c811;cursor:pointer;font-size:13px;padding:0}
.cell input.hd{width:100%;font-size:12px;padding:4px 6px;border:1px solid #232b3d;border-radius:6px;background:#151a26;color:#d7dbe6;color-scheme:dark}
.hide{border:0;background:none;cursor:pointer;font-size:14px;color:#5d6781}
.hide:hover{color:#f87171}
.card.sedi{border:0;background:none;color:#f2c811;cursor:pointer;font-size:13px;padding:0}
.places{font-size:12px;padding:6px 0 4px 40px;color:#8b95ad}
.places a{font-weight:400;margin-right:10px;color:#9fb4e0}
.pbi{vertical-align:-2px}
.tag{font-size:10px;background:#1a2132;color:#9aa3b8;padding:2px 6px;border-radius:4px;margin-left:6px;font-weight:600}
.tag.fit-c{background:#14532d;color:#bbf7d0}.tag.fit-r{background:#713f12;color:#fde68a}.tag.fit-s{background:#7f1d1d;color:#fecaca}
.new{background:#f2c811;color:#0b0e14;font-weight:700}
details{margin-top:28px;background:#0e121b;border:1px solid #1c2230;padding:12px 16px;border-radius:10px;font-size:13px;color:#8b95ad}
details a{display:block;padding:3px 0;color:#9fb4e0}
#dash{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 0 10px;font-size:12px;color:#8b95ad}
#dash .k{background:#0e121b;border:1px solid #1c2230;border-radius:8px;padding:6px 10px;cursor:pointer;color:#c9d1e6}
#dash .k b{font-size:15px;margin-right:5px;color:#fff}#dash .k.on{border-color:#f2c811}#dash .k.z{opacity:.45}
.empty{color:#6b7590;padding:30px;text-align:center}
</style></head><body>
<div class="top"><div class="brand">Radar<i>BI</i></div>
  <input type="text" id="q" placeholder="Cerca titolo, azienda, localita...">
  <div id="dds" class="bar" style="margin:0"></div>
  <label title="Annunci comparsi negli ultimi 3 giorni"><input type="checkbox" id="nw"> Solo nuovi</label>
  <label><input type="checkbox" id="p"> Solo Power BI <svg class="pbi" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><rect x="1" y="9" width="3.6" height="6" rx=".8" fill="#E8B800"/><rect x="6.2" y="5" width="3.6" height="10" rx=".8" fill="#F2C811"/><rect x="11.4" y="1" width="3.6" height="14" rx=".8" fill="#F2C811"/></svg></label>
  <button type="button" class="tool" id="sync" data-tip="Sincronizza le candidature tra dispositivi" aria-label="Sincronizza"><svg viewBox="0 0 24 24"><path d="M21 12a9 9 0 0 1-15.5 6.2M3 12a9 9 0 0 1 15.5-6.2"/><path d="M18.5 2v4h-4M5.5 22v-4h4"/></svg></button><button type="button" class="tool" id="exp" data-tip="Esporta candidature (file JSON)" aria-label="Esporta"><svg viewBox="0 0 24 24"><path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg></button><button type="button" class="tool" id="imp" data-tip="Importa candidature (file JSON)" aria-label="Importa"><svg viewBox="0 0 24 24"><path d="M12 15V3M7 8l5-5 5 5M4 20h16"/></svg></button><input type="file" id="impf" accept=".json" hidden><span id="syncst"></span>
</div>
<main>
<div class="cnt">__COUNT__ annunci &middot; <svg class="pbi" viewBox="0 0 16 16" width="13" height="13" aria-hidden="true"><rect x="1" y="9" width="3.6" height="6" rx=".8" fill="#E8B800"/><rect x="6.2" y="5" width="3.6" height="10" rx=".8" fill="#F2C811"/><rect x="11.4" y="1" width="3.6" height="14" rx=".8" fill="#F2C811"/></svg> = Power BI citato nell'annuncio &middot; aggiornato __UPDATED__ (UTC)</div>
<div id="dash"></div>
<div class="scroll"><div class="cols head" id="head"></div><div id="list"></div></div>
<details><summary>Aziende senza feed automatico: cerca sul loro sito carriere</summary><div id="links"></div></details>
</main>
<script>
const JOBS = __DATA__;
const LINKS = __LINKS__;
const ST = ["Candidatura inviata", "Colloquio HR", "Colloquio tecnico", "Offerta", "Rifiutato", "Ritirato"];
const STC = {"Candidatura inviata": "#60a5fa", "Colloquio HR": "#a78bfa", "Colloquio tecnico": "#22d3ee", "Offerta": "#4ade80", "Rifiutato": "#f87171", "Ritirato": "#94a3b8"};
const stStyle = x => STC[x] ? 'color:' + STC[x] + ';border-color:' + STC[x] + ';background:' + STC[x] + '22' : '';
const LS = {get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch (e) {} }, del: k => { try { localStorage.removeItem(k); } catch (e) {} }};
const today = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
let STATE = {};
try { STATE = JSON.parse(LS.get("radarbi_state") || "{}"); } catch (e) { STATE = {}; }
JOBS.forEach(j => { j._k = j.company + "|" + j.places[0].url; });
(function(){ // annunci il cui indirizzo e' cambiato (j.alias = vecchio indirizzo): le candidature passano alla nuova chiave, senza doppioni "non piu' online"
  let moved = false;
  JOBS.forEach(j => {
    if (!j.alias) return;
    const ok = j.company + "|" + j.alias, e = STATE[ok];
    if (!e || ok === j._k) return;
    if (!STATE[j._k] || !STATE[j._k].st) { STATE[j._k] = e; e.t = Date.now(); const c = Object.assign({}, j); delete c.gone; if (e.st) e.snap = c; }
    delete STATE[ok]; moved = true;
  });
  // annunci ripubblicati con un nuovo id (stessa azienda e stesso titolo, es. Vinted): la candidatura passa sul nuovo annuncio
  const norm = x => (x || "").toLowerCase().replace(/\s+/g, " ").trim(), live = new Set(JOBS.map(j => j._k));
  Object.keys(STATE).forEach(k => {
    const e = STATE[k];
    if (!e || !e.st || !e.snap || live.has(k)) return;
    const j = JOBS.find(x => x.company === e.snap.company && norm(x.title) === norm(e.snap.title) && !(STATE[x._k] && STATE[x._k].st));
    if (!j) return;
    STATE[j._k] = e; e.t = Date.now(); const c = Object.assign({}, j); delete c.gone; e.snap = c; delete STATE[k]; moved = true;
  });
  if (moved) LS.set("radarbi_state", JSON.stringify(STATE));
})();
(function(){ // annunci seguiti che non sono piu' nel feed: si riprendono dalla copia salvata
  const have = new Set(JOBS.map(j => j._k));
  Object.keys(STATE).forEach(k => { const e = STATE[k]; if (e && e.st && e.snap && !have.has(k)) JOBS.push(Object.assign({}, e.snap, {_k: k, gone: true})); });
})();
const entry = k => STATE[k] || (STATE[k] = {h: 0, st: "", hist: [], note: "", t: 0});
let syncTimer = null;
function saveState(job){
  const e = job && STATE[job._k];
  if (e) { e.t = Date.now(); if (e.st && job) { const c = Object.assign({}, job); delete c.gone; e.snap = c; } }
  LS.set("radarbi_state", JSON.stringify(STATE));
  clearTimeout(syncTimer); syncTimer = setTimeout(sync, 1500);
}
function mergeState(remote){
  let changed = false;
  Object.keys(remote || {}).forEach(k => { const r = remote[k]; if (r && (!STATE[k] || (r.t || 0) > (STATE[k].t || 0))) { STATE[k] = r; changed = true; } });
  return changed;
}
const GH = "https://api.github.com";
const ghHead = () => ({"Authorization": "Bearer " + LS.get("radarbi_gh"), "Accept": "application/vnd.github+json"});
const setSt = t => { document.getElementById("syncst").textContent = t; };
async function sync(){
  if (!LS.get("radarbi_gh")) { setSt(""); return; }
  try {
    setSt("sync...");
    let id = LS.get("radarbi_gist");
    if (!id) {
      const list = await (await fetch(GH + "/gists?per_page=100", {headers: ghHead()})).json();
      const f = Array.isArray(list) && list.find(g => g.description === "radar-bi tracking");
      if (f) id = f.id;
      else {
        const r = await fetch(GH + "/gists", {method: "POST", headers: ghHead(), body: JSON.stringify({description: "radar-bi tracking", public: false, files: {"radar-bi.json": {content: "{}"}}})});
        if (!r.ok) throw new Error("creazione gist " + r.status);
        id = (await r.json()).id;
      }
      LS.set("radarbi_gist", id);
    }
    const g = await fetch(GH + "/gists/" + id, {headers: ghHead()});
    if (!g.ok) throw new Error("lettura " + g.status);
    const gj = await g.json(), file = gj.files["radar-bi.json"];
    let remote = {};
    try { remote = JSON.parse(file.truncated ? await (await fetch(file.raw_url)).text() : file.content) || {}; } catch (e) { remote = {}; }
    const changedLocal = mergeState(remote);
    LS.set("radarbi_state", JSON.stringify(STATE));
    if (JSON.stringify(STATE) !== JSON.stringify(remote)) {
      const r = await fetch(GH + "/gists/" + id, {method: "PATCH", headers: ghHead(), body: JSON.stringify({files: {"radar-bi.json": {content: JSON.stringify(STATE)}}})});
      if (!r.ok) throw new Error("scrittura " + r.status);
    }
    setSt("sincronizzato " + new Date().toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"}));
    if (changedLocal) { addGone(); render(); }
  } catch (e) { setSt("sync non riuscita: " + e.message); }
}
function addGone(){
  const have = new Set(JOBS.map(j => j._k));
  Object.keys(STATE).forEach(k => { const e = STATE[k]; if (e && e.st && e.snap && !have.has(k)) JOBS.push(Object.assign({}, e.snap, {_k: k, gone: true})); });
}
// una sola barra di scorrimento: la tabella occupa lo spazio fino al fondo della finestra (sotto resta la riga delle aziende senza feed)
function fitTable(){
  const sc = document.querySelector(".scroll"); if(!sc) return;
  const de = document.documentElement, dt = document.querySelector("main details");
  de.style.overflowY = ""; sc.style.maxHeight = "";
  const top = sc.getBoundingClientRect().top + window.scrollY;
  const below = de.scrollHeight - (top + sc.offsetHeight);
  const h = window.innerHeight - top - below - 2;
  if(h > 240){ sc.style.maxHeight = h + "px"; if(!(dt && dt.open)) de.style.overflowY = "hidden"; }
}
window.addEventListener("resize", fitTable); window.addEventListener("load", fitTable);
document.addEventListener("toggle", fitTable, true);
const q = document.getElementById("q"), p = document.getElementById("p"), nw = document.getElementById("nw"), list = document.getElementById("list");
const F = {country: "", company: "", level: "", mode: "", ral: "", fit: "", stato: ""};
const regionNames = (() => { try { return new Intl.DisplayNames(["it"], {type: "region"}); } catch (e) { return null; } })();
function countryName(code){ try { return regionNames ? regionNames.of(code === "UK" ? "GB" : code) : code; } catch (e) { return code; } }
function flag(code){
  const k = (code === "UK" ? "gb" : code).toLowerCase();
  return '<img class="flag" src="https://flagcdn.com/w20/' + esc(k) + '.png" width="20" height="15" alt="' + esc(code) + '" title="' + esc(countryName(code)) + '" onerror="this.outerHTML=\'<span class=&quot;tag&quot;>\'+this.alt+\'</span>\'">';
}
function logo(j){
  return j.domain
    ? '<img class="logo" src="https://www.google.com/s2/favicons?domain=' + encodeURIComponent(j.domain) + '&sz=64" alt="" onerror="this.style.visibility=\'hidden\'">'
    : '<span class="logo"></span>';
}
function esc(s){return String(s == null ? "" : s).replace(/[&<>"']/g, m => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[m]));}
const PBI = '<svg class="pbi" viewBox="0 0 16 16" width="14" height="14" role="img" aria-label="Power BI"><rect x="1" y="9" width="3.6" height="6" rx=".8" fill="#E8B800"/><rect x="6.2" y="5" width="3.6" height="10" rx=".8" fill="#F2C811"/><rect x="11.4" y="1" width="3.6" height="14" rx=".8" fill="#F2C811"/></svg>';
const MODE = {Remote: "Remoto", Hybrid: "Ibrido", Onsite: "In sede"};
const RALTXT = {green: "RAL alta (oltre 75k)", yellow: "RAL media", red: "RAL bassa (sotto 60k)"};
const count = f => JOBS.filter(f).length;
const DEFS = [
  {key: "country", label: "Paese", opts: [...new Set(JOBS.flatMap(j => j.countries))].sort((a, b) => countryName(a).localeCompare(countryName(b), "it"))
      .map(c => ({v: c, html: flag(c) + " " + esc(countryName(c)), n: count(j => j.countries.includes(c))}))},
  {key: "company", label: "Azienda", opts: [...new Set(JOBS.map(j => j.company))].sort((a, b) => a.localeCompare(b, "it"))
      .map(c => ({v: c, html: esc(c), n: count(j => j.company === c)}))},
  {key: "level", label: "Livello", opts: ["Head", "Director", "Lead", "Manager", "Senior"].filter(l => count(j => j.level === l))
      .map(l => ({v: l, html: esc(l), n: count(j => j.level === l)})).concat([{v: "_none", html: "Senza livello", n: count(j => !j.level)}])},
  {key: "mode", label: "Modalità", opts: ["Remote", "Hybrid", "Onsite"].filter(m => count(j => j.mode === m))
      .map(m => ({v: m, html: esc(MODE[m]), n: count(j => j.mode === m)})).concat([{v: "_none", html: "Non indicata", n: count(j => !j.mode)}])},
  {key: "ral", label: "RAL", opts: [{v: "any", html: "Con RAL", n: count(j => j.ral)}, {v: "green", html: '<span class="pill ral-green">' + RALTXT.green + '</span>', n: count(j => j.ral_c === "green")},
      {v: "yellow", html: '<span class="pill ral-yellow">' + RALTXT.yellow + '</span>', n: count(j => j.ral_c === "yellow")},
      {v: "red", html: '<span class="pill ral-red">' + RALTXT.red + '</span>', n: count(j => j.ral_c === "red")}, {v: "none", html: "Senza RAL", n: count(j => !j.ral)}]}
];
const FIT = {C: ["candidabile", "fit-c"], R: ["con riserve", "fit-r"], S: ["scarto", "fit-s"]};
if (JOBS.some(j => j.fit)) DEFS.push({key: "fit", label: "Idoneità", opts: [{v: "keep", html: "Nascondi gli scarti", n: count(j => !j.fit || j.fit.v !== "S")}, {v: "C", html: "Candidabile", n: count(j => j.fit && j.fit.v === "C")},
  {v: "R", html: "Con riserve", n: count(j => j.fit && j.fit.v === "R")}, {v: "S", html: "Scarto", n: count(j => j.fit && j.fit.v === "S")}, {v: "none", html: "Non ancora valutati", n: count(j => !j.fit)}]});
DEFS.push({key: "stato", label: "Stato", opts: [{v: "tracked", html: "Con candidatura (tutte)", n: 0}].concat(ST.map(x => ({v: x, html: esc(x), n: 0})), [{v: "hidden", html: "Nascosti", n: 0}])});
const dds = document.getElementById("dds");
function drawDropdowns(){
  dds.innerHTML = DEFS.map(d => {
    const cur = d.opts.find(o => o.v === F[d.key]);
    return '<div class="dd" data-k="' + d.key + '"><button type="button" class="ddb' + (cur ? " on" : "") + '">' + esc(d.label) + ': ' +
      (cur ? cur.html : "tutti") + ' &#9662;</button><div class="ddp" hidden><button type="button" class="opt' + (F[d.key] ? "" : " sel") + '" data-v="">Tutti</button>' +
      d.opts.map(o => '<button type="button" class="opt' + (o.v === F[d.key] ? " sel" : "") + '" data-v="' + esc(o.v) + '">' + o.html + '<span class="n">' + o.n + '</span></button>').join("") +
      '</div></div>';
  }).join("") + (Object.values(F).some(Boolean) ? '<button type="button" class="reset" id="reset">azzera filtri</button>' : "");
}
dds.onclick = e => {
  e.stopPropagation();
  if (e.target.closest("#reset")) { Object.keys(F).forEach(k => F[k] = ""); drawDropdowns(); render(); return; }
  const o = e.target.closest(".opt");
  if (o) { F[o.closest(".dd").dataset.k] = o.dataset.v; drawDropdowns(); render(); return; }
  const b = e.target.closest(".ddb");
  if (b) { const panel = b.nextElementSibling, open = panel.hidden; document.querySelectorAll(".ddp").forEach(x => x.hidden = true); panel.hidden = !open; }
};
document.addEventListener("click", () => document.querySelectorAll(".ddp").forEach(x => x.hidden = true));
document.getElementById("head").innerHTML = ["", "Azienda", "Annuncio", "Paese", "BI", "Sede", "Data", "Livello", "RAL", "Modalit\u00e0", "Stato", "Candidatura", ""].map(h => "<div>" + h + "</div>").join("");
function statoOk(j){
  const e = STATE[j._k] || {}, f = F.stato;
  if (!f) return !e.h;
  if (f === "hidden") return !!e.h;
  if (f === "tracked") return !!e.st;
  return e.st === f;
}
function drawDash(){
  const el = document.getElementById("dash"), es = Object.values(STATE).filter(e => e && e.st);
  if (!es.length) { el.innerHTML = ""; return; }
  const wk = new Date(Date.now() - 7 * 864e5), lim = wk.getFullYear() + "-" + String(wk.getMonth() + 1).padStart(2, "0") + "-" + String(wk.getDate()).padStart(2, "0");
  const recent = es.filter(e => (e.hist[0] || {}).d >= lim).length;
  el.innerHTML = '<span class="k' + (F.stato === "tracked" ? ' on' : '') + '" data-s="tracked"><b>' + es.length + '</b>candidature</span>' +
    ST.map(x => { const n = es.filter(e => e.st === x).length; return '<span class="k' + (n ? '' : ' z') + (F.stato === x ? ' on' : '') + '" data-s="' + esc(x) + '" style="border-left:3px solid ' + STC[x] + '"><b' + (n ? ' style="color:' + STC[x] + '"' : '') + '>' + n + '</b>' + esc(x.replace("Candidatura inviata", "Inviate")) + '</span>'; }).join("") +
    '<span>' + recent + ' negli ultimi 7 giorni</span>';
}
document.getElementById("dash").onclick = e => { const k = e.target.closest(".k"); if (!k) return; F.stato = F.stato === k.dataset.s ? "" : k.dataset.s; drawDropdowns(); render(); };
function render(){
  drawDash();
  const t = q.value.toLowerCase();
  const rows = JOBS.filter(j => (!F.country || j.countries.includes(F.country)) && (!F.company || j.company === F.company) &&
    (!F.level || (F.level === "_none" ? !j.level : j.level === F.level)) && (!F.mode || (F.mode === "_none" ? !j.mode : j.mode === F.mode)) &&
    (!F.ral || (F.ral === "any" ? j.ral : F.ral === "none" ? !j.ral : j.ral_c === F.ral)) && (!p.checked || j.powerbi) && (!nw.checked || j.isNew) && statoOk(j) &&
    (!F.fit || (F.fit === "keep" ? (!j.fit || j.fit.v !== "S") : F.fit === "none" ? !j.fit : (j.fit && j.fit.v === F.fit))) &&
    (!t || [j.title, j.company, j.places.map(x => x.loc).join(" ")].join(" ").toLowerCase().includes(t)));
  // ordine: 1) nuovi senza stato, 2) candidature in corso (stato piu' avanzato in alto; a parita', data piu' vecchia in alto),
  // 3) tutti gli altri, 4) in fondo rifiutate e ritirate. Nei gruppi 1) e 3): Power BI prima, poi paese (Italia, poi alfabetico)
  const rk = j => { const e = STATE[j._k] || {}; if (!e.st) return j.isNew ? 0 : 2; return e.st === "Rifiutato" || e.st === "Ritirato" ? 3 : 1; };
  const dk = j => { const e = STATE[j._k] || {}; return (e.hist && e.hist.length ? e.hist[e.hist.length - 1].d : "") || "9999"; };
  const cname = new Map();
  const ck = j => {   // chiave paese: "0" Italia, "1 nome" alfabetico (il primo in ordine se piu' paesi), "2" nessun paese
    if (j.countries.includes("IT")) return "0";
    if (!j.countries.length) return "2";
    return "1 " + j.countries.map(c => { if (!cname.has(c)) cname.set(c, countryName(c).toLowerCase()); return cname.get(c); }).sort((x, y) => x.localeCompare(y, "it"))[0];
  };
  const order = new Map(rows.map((j, i) => [j, i]));
  rows.sort((a, b) => {
    const ra = rk(a), rb = rk(b);
    if (ra !== rb) return ra - rb;
    if (ra === 1 || ra === 3) {
      const sa = ST.indexOf((STATE[a._k] || {}).st), sb = ST.indexOf((STATE[b._k] || {}).st);
      if (sa !== sb) return ra === 3 ? sa - sb : sb - sa;
      const da = dk(a), db = dk(b);
      if (da !== db) return da < db ? -1 : 1;
    } else {   // senza candidatura (nuovi e altri): prima chi cita Power BI, poi paese (Italia per prima, poi in ordine alfabetico, senza paese in fondo)
      if (!!a.powerbi !== !!b.powerbi) return a.powerbi ? -1 : 1;
      const ca = ck(a), cb = ck(b);
      if (ca !== cb) return ca < cb ? -1 : 1;
    }
    return order.get(a) - order.get(b);
  });
  list.innerHTML = rows.length ? rows.map(j => {
    const first = j.places[0], many = j.places.length > 1;
    const modeTxt = j.mode ? MODE[j.mode] + (j.mode === "Hybrid" && j.remote_days ? " · " + (j.days_derived ? "~" : "") + j.remote_days + " gg" : "") : "";
    const where = many ? '<button class="sedi" type="button">' + j.places.length + ' sedi &#9662;</button>' : esc(first.loc || 'località n.d.');
    const places = many
      ? '<div class="places" hidden>' + j.places.map(x => '<a href="' + esc(x.url) + '" target="_blank" rel="noopener">' + esc(x.loc || 'sede n.d.') + '</a>').join(" &middot; ") + '</div>'
      : "";
    const e = STATE[j._k] || {};
    return '<div class="card' + (e.st ? ' trkd' : '') + (e.h ? ' hid' : '') + (j.gone ? ' gone' : '') + '" data-k="' + esc(j._k) + '"><div class="cols">' + logo(j) +
      '<div class="co" title="' + esc(j.company) + '">' + esc(j.company) + '</div>' +
      '<div class="t"><a href="' + esc(first.url) + '" target="_blank" rel="noopener" title="' + esc(j.title) + '">' + esc(j.title) + '</a>' + (j.isNew ? '<span class="tag new">nuovo</span>' : '') + (j.fit && FIT[j.fit.v] ? '<span class="tag ' + FIT[j.fit.v][1] + '" title="Giudizio automatico: ' + FIT[j.fit.v][0] + (j.fit.c ? ' (' + esc(j.fit.c) + ')' : '') + '">' + FIT[j.fit.v][0] + '</span>' : '') + '</div>' +
      '<div class="flags">' + j.countries.map(flag).join("") + '</div>' +
      '<div class="bi">' + (j.powerbi ? '<span title="Power BI citato nell\'annuncio">' + PBI + '</span>' : '') + '</div>' +
      '<div class="loc" title="' + esc(first.loc) + '">' + where + '</div><div class="dt">' + esc(j.updated) + '</div>' +
      '<div class="cell">' + (j.level ? '<span class="pill lvl">' + esc(j.level) + '</span>' : '') + '</div>' +
      '<div class="cell">' + (j.ral ? '<span class="pill ral-' + esc(j.ral_c) + '" title="' + esc(j.ral_note || 'Retribuzione indicata nell\'annuncio') + '">' + esc(j.ral) + '</span>' : '') + '</div>' +
      '<div class="cell">' + (j.mode ? '<span class="pill mode" title="' + (j.days_derived ? 'Giorni da remoto ricavati dai giorni in ufficio' : 'Modalità di lavoro') + '">' + esc(modeTxt) + '</span>' : '') + '</div>' +
      '<div><select class="stsel' + (e.st ? ' on' : '') + '" style="' + stStyle(e.st) + '"><option value="">Stato...</option>' + ST.map(x => '<option style="color:' + STC[x] + '"' + (x === e.st ? ' selected' : '') + '>' + esc(x) + '</option>').join("") + '</select></div>' +
      '<div class="cell">' + (e.st && e.hist.length ? '<input type="date" class="hd" data-i="' + (e.hist.length - 1) + '" value="' + esc(e.hist[e.hist.length - 1].d) + '" title="Data: ' + esc(e.st) + (e.hist.length > 1 ? ' | Storico: ' + esc(e.hist.map(h => h.s + ' ' + h.d).join(', ')) : '') + (j.gone ? ' | annuncio non piu\' online' : '') + '">' : '') + '</div>' +
      '<button type="button" class="hide" title="' + (e.h ? 'Ripristina' : 'Nascondi') + '">' + (e.h ? '&#8617;' : '&#10005;') + '</button>' +
      '</div>' + places + '</div>';
  }).join("") : '<div class="empty">Nessun annuncio con questi filtri.</div>';
  fitTable();
}
const jobOf = el => { const k = el.closest(".card").dataset.k; return JOBS.find(j => j._k === k); };
list.onchange = e => {
  const j = jobOf(e.target), en = entry(j._k);
  if (e.target.classList.contains("stsel")) {
    const v = e.target.value;
    if (v) { en.st = v; en.hist.push({s: v, d: today()}); } else { en.st = ""; en.hist = []; }
    saveState(j); render();
  } else if (e.target.classList.contains("hd")) { en.hist[+e.target.dataset.i].d = e.target.value; saveState(j); }
};
list.onclick = e => {
  const hb = e.target.closest(".hide");
  if (hb) { const j = jobOf(hb), en = entry(j._k); en.h = en.h ? 0 : 1; saveState(j); render(); return; }
  const xb = e.target.closest(".x");
  if (xb) { const j = jobOf(xb), en = entry(j._k); en.hist.splice(+xb.dataset.i, 1); en.st = en.hist.length ? en.hist[en.hist.length - 1].s : ""; saveState(j); render(); return; }
  const b = e.target.closest(".sedi");
  if (b) { const pl = b.closest(".card").querySelector(".places"); pl.hidden = !pl.hidden; }
};
q.oninput = render; p.onchange = render; nw.onchange = render; drawDropdowns(); render();
document.getElementById("sync").onclick = () => {
  if (LS.get("radarbi_gh")) { if (confirm("Disattivare la sincronizzazione su questo dispositivo? I dati restano nel browser.")) { LS.del("radarbi_gh"); LS.del("radarbi_gist"); setSt(""); } return; }
  const t = prompt("Per sincronizzare tra dispositivi incolla un token GitHub classic con il solo permesso 'gist'. I dati vanno in un gist segreto del tuo account.");
  if (t && t.trim()) { LS.set("radarbi_gh", t.trim()); sync(); }
};
document.getElementById("exp").onclick = () => {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([JSON.stringify(STATE, null, 1)], {type: "application/json"}));
  a.download = "radar-bi-candidature-" + today() + ".json"; a.click();
};
document.getElementById("imp").onclick = () => document.getElementById("impf").click();
document.getElementById("impf").onchange = ev => {
  const f = ev.target.files[0]; if (!f) return;
  f.text().then(t => { try { mergeState(JSON.parse(t)); saveState(); addGone(); render(); setSt("importato"); } catch (e) { setSt("file non valido"); } });
};
sync();
document.getElementById("links").innerHTML = LINKS.map(l =>
  '<a href="' + esc(l.url) + '" target="_blank" rel="noopener">' + esc(l.name) + ' - ricerca carriere</a>').join("");
</script></body></html>
"""


def trial_companies():
    """Modalita' prova: se esiste PROVA.txt (un nome azienda per riga, # = commento) e il run non e' quello
    pianificato, si scaricano solo quelle aziende e le altre riusano i dati dell'ultimo sito pubblicato."""
    f = ROOT / "PROVA.txt"
    if not f.exists() or "--completo" in sys.argv or os.environ.get("GITHUB_EVENT_NAME") == "schedule":
        return None
    names = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.strip().startswith("#")]
    return names or None


JOBS_FILE = OUT_DIR / "jobs.json"   # dati degli annunci separati dalla pagina: {"updated": ..., "jobs": [...]}


def apply_verdicts(jobs):
    """Applica il giudizio di idoneita' (docs/verdetti.json, scritto dalla sessione pianificata) agli annunci."""
    try:
        verdicts = json.loads(VERDICTS_FILE.read_text(encoding="utf-8")) if VERDICTS_FILE.exists() else {}
    except Exception:
        verdicts = {}
    for j in jobs:
        j.pop("fit", None)
        v = verdicts.get(j["places"][0]["url"])
        if isinstance(v, dict) and v.get("v") in ("C", "R", "S"):
            j["fit"] = {"v": v["v"], "c": str(v.get("c", ""))[:40]}


def render_page(jobs, updated):
    data_js = json.dumps(jobs, ensure_ascii=False).replace("</", "<\\/")
    links_js = json.dumps(career_search_links(), ensure_ascii=False).replace("</", "<\\/")
    page = (HTML_TEMPLATE
            .replace("__DATA__", data_js)
            .replace("__LINKS__", links_js)
            .replace("__UPDATED__", updated)
            .replace("__COUNT__", str(len(jobs))))
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"OK: {len(jobs)} annunci ({sum(j['powerbi'] for j in jobs)} con Power BI) -> {OUT_HTML}")


def write_jobs_and_page(jobs, updated):
    apply_verdicts(jobs)
    JOBS_FILE.write_text(json.dumps({"updated": updated, "jobs": jobs, "links": career_search_links()}, ensure_ascii=False), encoding="utf-8")
    render_page(jobs, updated)


def genera_sito():
    """`--sito`: ricava dal template le tre parti del sito Cloudflare in sito/pagine/ (index.html, stile.css, app.txt).
    La pagina non contiene i dati: li legge da /api/dati; le candidature stanno su D1 (/api/stato) invece che nel gist.
    Va rilanciato (e il risultato committato) dopo ogni modifica al template."""
    t = HTML_TEMPLATE
    m_css = re.search(r"<style>(.*?)</style>", t, re.S)
    m_js = re.search(r"<script>\n(.*?)</script>", t, re.S)
    css, js = m_css.group(1), m_js.group(1)
    html = t.replace(m_css.group(0), '<link rel="stylesheet" href="/stile.css">')
    html = html.replace(m_js.group(0), '<script src="/app.js" defer></script>')
    html = html.replace("__COUNT__", '<span id="count"></span>').replace("__UPDATED__", '<span id="updated"></span>')
    esci = ('<form method="post" action="/esci" class="esci"><button class="tool" data-tip="Esci" aria-label="Esci" '
            'type="submit">Esci</button></form>\n</div>\n<main>')
    assert html.count("</div>\n<main>") == 1
    html = html.replace("</div>\n<main>", esci)

    def sub(old, new):
        nonlocal js
        assert js.count(old) == 1, old[:60]
        js = js.replace(old, new)
    sub("const JOBS = __DATA__;\nconst LINKS = __LINKS__;",
        'const D = await (await fetch("/api/dati")).json();\nconst JOBS = D.jobs, LINKS = D.links;\n'
        'document.getElementById("count").textContent = JOBS.length; document.getElementById("updated").textContent = D.updated;')
    a, b = js.index("const GH = "), js.index("function addGone(){")
    nuovo_sync = """const setSt = t => { document.getElementById("syncst").textContent = t; };
async function sync(){   // candidature su D1: si uniscono quelle del server e del browser (vince la modifica piu' recente), poi si rimanda il nuovo
  try {
    setSt("sync...");
    const r = await fetch("/api/stato");
    if (r.status === 401) { location.reload(); return; }
    if (!r.ok) throw new Error("lettura " + r.status);
    const remote = await r.json();
    const changedLocal = mergeState(remote);
    LS.set("radarbi_state", JSON.stringify(STATE));
    const diff = {};
    Object.keys(STATE).forEach(k => { const x = STATE[k], y = remote[k]; if (x && (x.st || x.h || (x.hist && x.hist.length)) && (!y || (x.t || 0) > (y.t || 0))) diff[k] = x; });
    if (Object.keys(diff).length) {
      const w = await fetch("/api/stato", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(diff)});
      if (!w.ok) throw new Error("scrittura " + w.status);
    }
    setSt("sincronizzato " + new Date().toLocaleTimeString("it-IT", {hour: "2-digit", minute: "2-digit"}));
    if (changedLocal) { addGone(); render(); }
  } catch (e) { setSt("sync non riuscita: " + e.message); }
}
"""
    js = js[:a] + nuovo_sync + js[b:]
    sub("""document.getElementById("sync").onclick = () => {
  if (LS.get("radarbi_gh")) { if (confirm("Disattivare la sincronizzazione su questo dispositivo? I dati restano nel browser.")) { LS.del("radarbi_gh"); LS.del("radarbi_gist"); setSt(""); } return; }
  const t = prompt("Per sincronizzare tra dispositivi incolla un token GitHub classic con il solo permesso 'gist'. I dati vanno in un gist segreto del tuo account.");
  if (t && t.trim()) { LS.set("radarbi_gh", t.trim()); sync(); }
};""", 'document.getElementById("sync").onclick = sync;')
    # niente gestori inline (la pagina ha script-src 'self'): bandiere e logo si sistemano con un ascoltatore unico
    sub(""" onerror="this.outerHTML=\\'<span class=&quot;tag&quot;>\\'+this.alt+\\'</span>\\'">';""", ">';")
    sub(""" onerror="this.style.visibility=\\'hidden\\'">'""", ">'")
    js = "(async () => {\n" + js.rstrip() + """
document.addEventListener("error", ev => {
  const x = ev.target; if (!x || x.tagName !== "IMG") return;
  if (x.classList.contains("flag")) { const s = document.createElement("span"); s.className = "tag"; s.textContent = x.alt; x.replaceWith(s); }
  else if (x.classList.contains("logo")) x.style.visibility = "hidden";
}, true);
fitTable();
})();
"""
    css += "\n.esci{display:inline;margin:0}.esci .tool{width:auto;padding:0 10px;font-size:12px}\n"
    d = ROOT / "sito" / "pagine"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(html, encoding="utf-8")
    (d / "stile.css").write_text(css, encoding="utf-8")
    (d / "app.txt").write_text(js, encoding="utf-8")
    print(f"OK: sito/pagine ({len(html)} + {len(css)} + {len(js)} byte)")


def render_only():
    """`--solo-pagina`: rigenera index.html dai dati gia' scaricati (docs/jobs.json), senza nessuna richiesta di rete.
    Serve quando cambia solo la pagina (grafica, ordinamenti) o i giudizi di idoneita'."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if JOBS_FILE.exists():
        d = json.loads(JOBS_FILE.read_text(encoding="utf-8"))
        jobs, updated = d["jobs"], d["updated"]
    else:   # prima volta: i dati si leggono dalla vecchia pagina con i dati incorporati
        jobs = previous_jobs()
        if jobs is None:
            raise SystemExit("Nessun dato: ne' docs/jobs.json ne' una pagina precedente da cui ricavarli")
        try:
            updated = json.loads(REPORT_FILE.read_text(encoding="utf-8")).get("eseguito_utc", "")
        except Exception:
            updated = ""
    write_jobs_and_page(jobs, updated)


def previous_jobs():
    try:
        if JOBS_FILE.exists():
            return json.loads(JOBS_FILE.read_text(encoding="utf-8"))["jobs"]
    except Exception:
        pass
    try:
        m = re.search(r"const JOBS = (\[.*?\]);\n", OUT_HTML.read_text(encoding="utf-8"), re.S)
        return json.loads(m.group(1))
    except Exception:
        return None


def run_workday_all(workday):
    res = []
    # siti diversi in parallelo (2 alla volta: meno richieste ravvicinate); ogni sito ha le sue pause
    with concurrent.futures.ThreadPoolExecutor(max_workers=WORKDAY_PARALLEL) as wp:
        for r in wp.map(fetch_company, workday):
            res.extend(r)
    # secondo passaggio: le aziende saltate per 429 si riprovano una alla volta, dopo una pausa lunga (limite per IP).
    # Si ferma se il tempo a disposizione finisce o se troppe riprove falliscono di fila.
    failed = [c for c in workday if "429" in ERRORS.get(c["name"], "")]
    if failed:
        print(f"[workday] secondo passaggio: {len(failed)} aziende in 429, pausa {WORKDAY_RETRY_WAIT}s", file=sys.stderr)
        time.sleep(WORKDAY_RETRY_WAIT)
        t0, bad = time.time(), 0
        for c in failed:
            if time.time() - t0 > WORKDAY_RETRY_BUDGET or bad >= WORKDAY_RETRY_MAX_BAD:
                print("[workday] secondo passaggio interrotto (tempo o troppi errori)", file=sys.stderr)
                break
            old = ERRORS.pop(c["name"], None)
            r = fetch_company(c)
            if c["name"] in ERRORS:
                bad += 1
            else:
                bad = 0
                res.extend(r)
                print(f"[workday] {c['name']}: recuperata al secondo passaggio ({len(r)} annunci)", file=sys.stderr)
            time.sleep(WORKDAY_RETRY_GAP)
    return res


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    phase("avvio")
    load_fx()
    # seen.json: {indirizzo: data di prima comparsa}. Il vecchio formato (lista) vale "gia' visto da prima" (2000-01-01).
    raw_seen = json.loads(SEEN_FILE.read_text()) if SEEN_FILE.exists() else {}
    seen = raw_seen if isinstance(raw_seen, dict) else {u: "2000-01-01" for u in raw_seen}
    today = datetime.date.today()
    NEW_DAYS = 3        # un annuncio resta "nuovo" per 3 giorni dalla prima comparsa
    cache = json.loads(CACHE_FILE.read_text()) if CACHE_FILE.exists() else {}

    active = [c for c in COMPANIES if c["token"]]
    reused, prev_report, trial = [], {}, trial_companies()
    if trial:
        old = previous_jobs()
        names = {c["name"] for c in active}
        unknown = [n for n in trial if n not in names]
        if old is None:
            WARNINGS.append("Modalita' prova richiesta ma il sito precedente non e' leggibile: eseguito il run completo")
        elif unknown:
            WARNINGS.append("PROVA.txt: aziende sconosciute o senza feed (run completo): " + ", ".join(unknown))
        else:
            if REPORT_FILE.exists():
                prev_report = json.loads(REPORT_FILE.read_text(encoding="utf-8")).get("per_azienda", {})
            reused = [j for j in old if j.get("company") not in trial]
            for j in reused:
                j["_reuse"] = True
            WARNINGS.append("Modalita' prova: scaricate solo " + ", ".join(trial) +
                            "; le altre aziende riusano i dati del run precedente")
            fetched_names = set(trial)
            active_all = active
            active = [c for c in active if c["name"] in fetched_names]
    # Workday si scarica una azienda alla volta: il suo limite di richieste e' il piu' stretto.
    workday = [c for c in active if c["ats"] == "workday"]
    others = [c for c in active if c["ats"] != "workday"]
    raw = []
    # le aziende Workday (lente, una alla volta) girano in parallelo a tutte le altre
    with concurrent.futures.ThreadPoolExecutor(max_workers=9) as pool:
        wd_future = pool.submit(run_workday_all, workday)
        for res in pool.map(fetch_company, others):
            raw.extend(res)
        raw.extend(wd_future.result())
    phase(f"download completato ({len(raw)} annunci grezzi)")

    if "--debug" in sys.argv:
        print(f"[debug] annunci grezzi ricevuti: {len(raw)}", file=sys.stderr)
        for j in raw[:60]:
            print(f"[debug] {j['company']} | {j['title']} | {j['location']} | req={j['req_id']}", file=sys.stderr)

    # Aziende il cui feed e' andato in errore in questo run (429, timeout...): si tengono gli annunci del run precedente,
    # cosi' non spariscono dal sito e le candidature seguite non risultano "non piu' online".
    kept_on_error = []
    err_names = {c["name"] for c in active if c["name"] in ERRORS}
    if err_names:
        old_jobs = previous_jobs() or []
        kept_on_error = [j for j in old_jobs if j.get("company") in err_names]
        for j in kept_on_error:
            j["_reuse"] = True
            j["isNew"] = False
        if kept_on_error:
            WARNINGS.append(f"Feed in errore ({len(err_names)} aziende): tenuti {len(kept_on_error)} annunci del run precedente")

    raw_count = {}
    for j in raw:
        raw_count[j["company"]] = raw_count.get(j["company"], 0) + 1
    jobs = group_jobs([j for j in raw if is_bi(j)])
    # Filtro geografico: solo Italia ed Europa (si tiene anche chi ha il paese non riconosciuto).
    out_of_scope = {}
    for j in jobs:
        if not in_scope(j):
            out_of_scope[j["company"]] = out_of_scope.get(j["company"], 0) + 1
    # Workday: la localita' nell'elenco spesso non dice il paese ("Hengelo", "MEX-Queretaro"). Per chi e' rimasto
    # senza paese si legge il campo paese del dettaglio (con cache), poi si rifa' il filtro geografico.
    for j in jobs:
        if j["countries"] or j["ats"] != "workday" or not j["detail_url"] or j.get("geo_eu"):
            continue
        gkey = "geo:" + j["places"][0]["url"]
        hit4 = cache.get("geo4:" + j["places"][0]["url"])
        if not hit4:
            body = fetch_text(j)
            if body and j.get("detail_locs"):
                hit4 = cache["geo4:" + j["places"][0]["url"]] = {"v": "geo4", "locs": j["detail_locs"]}
                j["text"] = body
        if hit4:   # elenco completo delle sedi: l'annuncio resta se almeno una e' in Europa (in_scope)
            codes = [guess_country(x) for x in hit4["locs"]]
            if any(codes):
                j["places"][0]["loc"] = " | ".join(hit4["locs"])
                j["places"][0]["country"] = next((c for c in codes if c in EUROPE), next((c for c in codes if c), ""))
                j["countries"] = sorted({c for c in codes if c})
                continue
        hit = cache.get(gkey)
        if not hit:
            body = fetch_text(j)
            name = j.get("detail_country") or ""
            if not body or not name:
                continue  # dettaglio non letto: resta senza paese, si riprova al prossimo run
            j["text"] = body
            hit = {"v": "geo", "country": name}
            cache[gkey] = hit
        code = guess_country(hit["country"])
        if code:
            j["places"][0]["country"] = code
            j["countries"] = sorted({p["country"] for p in j["places"] if p["country"]})
    # Workday senza paese e dettaglio non letto (429): l'indirizzo dell'annuncio contiene la sede principale
    # (".../job/USA---New-Jersey---Rahway/..."), che basta per scartare gli annunci fuori Europa.
    for j in jobs:
        if j["countries"] or j["ats"] != "workday":
            continue
        wm = re.search(r"/job/([^/]+)/", j["places"][0]["url"])
        if wm:
            code = guess_country(" - ".join(p.replace("-", " ") for p in wm.group(1).split("---")))
            if code:
                j["places"][0]["country"] = code
                j["countries"] = [code]
    # Annunci rimasti senza paese: lo si ricava dal titolo (caratteri cinesi...) o dal testo del dettaglio ("Location(s) * Beijing ... China",
    # "Morristown, NJ"); il risultato e' in cache ("geo2:") e poi si rifa' il filtro geografico.
    for j in jobs:
        if j["countries"]:
            continue
        gkey = "geo5:" + j["places"][0]["url"]
        hit = cache.get(gkey)
        if not hit:
            code = infer_country(j["title"], "")
            if not code:
                body = fetch_text(j) if (j["text"] or j["detail_url"]) else ""
                if not body:
                    continue    # testo non letto: resta senza paese, si riprova al prossimo run
                j["text"] = body
                code = infer_country(j["title"], body)
            hit = {"v": "geo2", "country": code}
            cache[gkey] = hit
        if hit.get("country"):
            for pl in j["places"]:
                if not pl["country"]:
                    pl["country"] = hit["country"]
            j["countries"] = sorted({p["country"] for p in j["places"] if p["country"]})
    jobs = [j for j in jobs if in_scope(j)]

    # Diagnosi: per le aziende con annunci grezzi ma nessuno rimasto, quali titoli sono stati scartati e perche'.
    kept_names = {j["company"] for j in jobs}
    scartati = {}
    for name in sorted({j["company"] for j in raw} - kept_names):
        mine = [j for j in raw if j["company"] == name]
        bi, altri = [], []
        for j in mine:
            if TITLE_RE.search(j["title"]):
                if EXCLUDE_RE.search(j["title"]):
                    bi.append(f"{j['title']} [escluso: junior/stage/consulenza]")
                else:
                    g = group_jobs([j])
                    bi.append(f"{j['title']} [fuori Europa: {j['location']}]" if g and not in_scope(g[0]) else j["title"])
            else:
                altri.append(j["title"])
        scartati[name] = {"titoli_bi_scartati": bi[:20], "altri_titoli_esempi": altri[:25], "altri_totale": len(altri)}

    # Power BI e RAL nel corpo: solo sugli annunci che hanno passato i filtri su titolo e paese.
    # La cache salva {"v": 3, "pbi", "ral", "mode", "days", "derived", "src"}; le voci di versione diversa vengono rifatte.
    phase("filtri e sedi completati")

    def check(job):
        key = job["places"][0]["url"]
        hit = cache.get(key)
        ver = 19 if job["ats"] == "smartrecruiters" else 18  # v18: RAL mensile singola ("3 800 EUR / Month"); v17: RAL mensili con un decimale; v16: Cornerstone (Henkel, MSC) legge il testo dalla pagina; v15: salaire/"et"/"à" (francese), Mercedes sede dal dettaglio; v14: zl/PLN mensile, "9-22k" con la k solo sul secondo numero; v13: contratto a termine (ftc); v12: Sanofi Salary Range, SR solo minimo; v11: sitemap_jobs senza testo non in cache; v10: phenom legge la descrizione dal JSON (script scartati dal v6); v9: importo unico dopo RAL/retribuzione/salary, "euro"; v8: CA$ e 68.6K; v7: RAL con importo unico ("Minimum annual salary: ...")
        if isinstance(hit, dict) and hit.get("v") == ver:
            return key, hit, True
        body = "" if elapsed() > RUN_DEADLINE_DETAIL else fetch_text(job)   # oltre il tetto: dettaglio rimandato al prossimo run
        text = job["title"] + " " + body
        # se il dettaglio non si e' potuto leggere non si memorizza: sara' ritentato al prossimo run
        ok = bool(body) or not (job["detail_url"] or job["ats"] in ("successfactors", "listing", "sitemap_jobs"))
        if not ok and isinstance(hit, dict) and "pbi" in hit:
            # lettura fallita (es. 429): si tiene il dato vecchio in cache, verra' ritentata al prossimo run
            return key, hit, True
        mode, days, derived, src = decide_mode(job, body)
        return key, {"v": ver, "pbi": bool(PBI_RE.search(text)), "ral": extract_ral(body),
                     "mode": mode, "days": days, "derived": derived, "src": src, "ftc": is_fixed_term(body)}, ok

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for job, (key, res, ok) in zip(jobs, pool.map(check, jobs)):
            job["powerbi"] = res["pbi"]
            job["ral"], job["ral_note"] = ral_to_eur(res["ral"])
            job["ral_c"] = ral_color(job["ral"])
            job["mode"] = res["mode"]
            job["remote_days"] = res["days"]
            job["days_derived"] = res["derived"]
            job["mode_src"] = res["src"]
            job["ftc"] = bool(res.get("ftc"))
            if ok:
                cache[key] = res
            else:
                cache.pop(key, None)

    ftc_dropped = [j for j in jobs if j.get("ftc")]
    jobs = [j for j in jobs if not j.get("ftc")]     # contratti a termine: esclusi
    jobs.extend(reused)
    jobs.extend(kept_on_error)
    mode_count, mode_src_count = {}, {}
    for j in jobs:
        mode_count[j["mode"] or "n.d."] = mode_count.get(j["mode"] or "n.d.", 0) + 1
        if j["mode"] and j.get("mode_src"):
            mode_src_count[j["mode_src"]] = mode_src_count.get(j["mode_src"], 0) + 1
    # Testi degli annunci: si conservano tra un run e l'altro; i mancanti si leggono (al massimo TEXT_BUDGET a run, per non
    # sovraccaricare i siti) e quelli degli annunci spariti si eliminano.
    try:
        texts = json.loads(TEXTS_FILE.read_text(encoding="utf-8")) if TEXTS_FILE.exists() else {}
    except (ValueError, OSError):
        texts = {}
    TEXT_BUDGET, spent, kept_texts = 80, 0, {}
    for j in jobs:
        tkey = j["places"][0]["url"]
        body = texts.get(tkey) or ""
        if "base64," in body[:7000]:
            body = ""     # testo salvato pieno di immagini incorporate: si rilegge
        if not body:
            body = j.get("text") or ""
            if not body and j.get("detail_url") and spent < TEXT_BUDGET and not j.get("_reuse"):
                spent += 1
                body = fetch_text(j)
        if body:
            kept_texts[tkey] = body[:7000]
    TEXTS_FILE.write_text(json.dumps(kept_texts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for j in jobs:
        j["level"] = guess_level(j["title"])
        j.pop("_reuse", None)
        first = seen.setdefault(j["places"][0]["url"], today.isoformat())
        j["isNew"] = (today - datetime.date.fromisoformat(first)).days < NEW_DAYS
        for k in ("text", "detail_url", "ats_id", "remote", "remote_required", "url", "location", "country", "ats", "req_id",
                  "mode_raw", "detail_mode", "mode_src", "geo_eu", "ftc", "detail_locs"):
            j.pop(k, None)
    jobs.sort(key=lambda j: j["updated"], reverse=True)
    jobs.sort(key=lambda j: not j["powerbi"])

    cur = {j["places"][0]["url"] for j in jobs}
    SEEN_FILE.write_text(json.dumps({u: d for u, d in sorted(seen.items()) if u in cur}, ensure_ascii=False, indent=0))
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False))

    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M")
    kept = {}
    for j in jobs:
        kept[j["company"]] = kept.get(j["company"], 0) + 1
    phase("dettagli completati")
    report = {
        "eseguito_utc": now,
        "durata_min": round(elapsed() / 60),
        "fasi_secondi": dict(PHASES),
        "annunci_totali": len(jobs),
        "annunci_con_power_bi": sum(j["powerbi"] for j in jobs),
        "annunci_con_ral": sum(1 for j in jobs if j["ral"]),
        "cambi_bce": {"data": FX_DATE, "valute": len(FX_RATES)},
        "annunci_senza_paese": sum(1 for j in jobs if not j["countries"]),
        "scartati_tempo_determinato": [f"{j['company']}: {j['title']}" for j in ftc_dropped][:40],
        "modalita_lavoro": mode_count,
        "modalita_fonte": mode_src_count,
        "ibridi_con_giorni": sum(1 for j in jobs if j["mode"] == "Hybrid" and j["remote_days"]),
        "per_azienda": {c["name"]: ({"grezzi": raw_count.get(c["name"], 0), "dopo_filtro": kept.get(c["name"], 0),
                                     "fuori_europa": out_of_scope.get(c["name"], 0)}
                                    if (not reused or c["name"] in trial) else
                                    dict(prev_report.get(c["name"], {}), riusato=True))
                        for c in (active_all if reused else active)},
        "scartati": scartati,
        "avvisi": WARNINGS,
        "errori_feed": ERRORS,
        "errori_dettaglio": DETAIL_ERRORS[:20],
        "errori_dettaglio_totali": len(DETAIL_ERRORS),
    }
    REPORT_FILE.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    write_jobs_and_page(jobs, now)
    if not active:
        print("Nota: nessun token ATS impostato in COMPANIES; compila 'token' per attivare i feed.")


if __name__ == "__main__":
    if "--sito" in sys.argv:
        genera_sito()
    elif "--solo-pagina" in sys.argv:
        render_only()
    else:
        main()
