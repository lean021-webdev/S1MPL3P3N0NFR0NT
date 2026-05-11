from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"
CACHE_DIR = DATA_DIR / "cache"
HTML_DIR = DATA_DIR / "html"
PDF_DIR = DATA_DIR / "pdfs"
JSON_DIR = DATA_DIR / "json"
TMP_DIR = DATA_DIR / "tmp"

EXPORTS_DIR = BASE_DIR / "exports"
LOG_DIR = BASE_DIR / "logs"

DB_PATH = DATA_DIR / "tecdados.sqlite3"

REQUEST_TIMEOUT = 30.0
MAX_REQUESTS_PER_MINUTE = 20
MAX_PDF_SIZE_MB = 20
MAX_RESPONSE_BYTES = 25 * 1024 * 1024
CACHE_TTL_SECONDS = 24 * 60 * 60

CSV_DELIMITER = ";"
TIMEZONE = "UTC"

USER_AGENTS = [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 Safari/605.1.15",
]

KEYWORDS = [
    "tecdados",
    "lgpd",
    "governanca de dados",
    "dados integrados",
    "ciencia e tecnologia",
]

URLS = {
    "transparencia": "https://www.marica.rj.gov.br/transparencia/",
    "camara": "https://www.cmmarica.rj.gov.br/",
    "sinfor": "https://sinfor.marica.rj.gov.br/",
    "diario": "https://www.marica.rj.gov.br/diario-oficial/",
}
