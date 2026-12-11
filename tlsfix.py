"""Server con catena TLS incompleta (manca il certificato intermedio, es. *.join-us.it).

La verifica NON viene disattivata: si legge dal certificato del sito l'indirizzo pubblico dell'emittente (estensione AIA,
come fanno i browser), si scarica l'intermedio e lo si aggiunge ai certificati fidati solo per quella richiesta.
Il certificato finale deve comunque risalire a una CA di sistema e corrispondere al nome del sito."""
import re
import ssl
import urllib.request
from urllib.parse import urlparse

_CACHE = {}


def context_for(host, port=443):
    if host in _CACHE:
        return _CACHE[host]
    leaf = ssl.get_server_certificate((host, port))          # solo lettura del certificato, nessuna fiducia concessa
    der = ssl.PEM_cert_to_DER_cert(leaf)
    urls = re.findall(rb"http://[\x21-\x7e]+?\.(?:crt|cer|der)", der)
    if not urls:
        raise ssl.SSLError("tlsfix: nessun indirizzo AIA dell'emittente nel certificato")
    with urllib.request.urlopen(urls[0].decode(), timeout=20) as r:
        data = r.read()
    pem = data.decode() if b"BEGIN CERTIFICATE" in data else ssl.DER_cert_to_PEM_cert(data)
    ctx = ssl.create_default_context()                       # verifica completa attiva
    ctx.load_verify_locations(cadata=pem)
    _CACHE[host] = ctx
    return ctx


def is_chain_error(exc):
    reason = getattr(exc, "reason", exc)
    return isinstance(reason, ssl.SSLCertVerificationError) and "local issuer" in str(reason)


def urlopen_fixed(req, timeout=25):
    return urllib.request.urlopen(req, timeout=timeout, context=context_for(urlparse(req.full_url).hostname))
