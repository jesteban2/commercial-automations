import re
import logging
import time
import os

log = logging.getLogger(__name__)

# ─── LIMPIEZA DE NOMBRES ─────────────────────────────────────
def clean_company_name(name: str) -> str:
    n = name.strip()
    n = re.sub(r'\bS\.?\s*A\.?\s*S\.?\b', '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bS\.?\s*A\.?\b',         '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bL\s*T\s*D\s*A\.?\b',    '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bLTDA\.?\b',              '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bSAS\b',                  '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bE\.?\s*S\.?\s*P\.?\b',  '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bS\.?\s*C\.?\s*A\.?\b',  '', n, flags=re.IGNORECASE)
    n = re.sub(r'\bCIA\.?\b',               '', n, flags=re.IGNORECASE)
    n = re.sub(r'\s+', ' ', n).strip()
    stop = {'de','del','la','el','los','las','y','en','a','&'}
    words = n.split()
    if not words:
        return name
    result = [words[0].title()] + [
        w.lower() if w.lower() in stop else w.title()
        for w in words[1:]
    ]
    return ' '.join(result)

# -- UTILIDAD PARA DIVIDIR EN CHUNKS
def chunked(lst, size=50):
    for i in range(0, len(lst), size):
        yield lst[i:i + size]

# --Manejo de errores requests HTTP
def handle_error(e, source):
        code = getattr(getattr(e, "response", None), "status_code", "?")
        if   code == 401: log.error(f"    401 — API Key inválida [{source}]")
        elif code == 403: log.warning(f"    403 — Sin permisos / plan insuficiente [{source}]")
        elif code == 422: log.warning(f"    422 — Parámetro no válido [{source}]")
        elif code == 429: log.warning(f"    Rate limit [{source}] — esperando 60s"); time.sleep(60)
        else:             log.error(f"    HTTP {code} [{source}]: {e}")

def is_running_in_azure():
    return os.getenv("WEBSITE_INSTANCE_ID") is not None
