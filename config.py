"""ProcureVision MVP — Konfigürasyon"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Proje kök dizini
BASE_DIR = Path(__file__).resolve().parent

# Vercel ortam kontrolü
IS_VERCEL = bool(os.getenv("VERCEL"))

# Dosya yükleme — Vercel'de /tmp kullanılır (read-only filesystem)
if IS_VERCEL:
    UPLOAD_FOLDER = Path("/tmp/uploads")
else:
    UPLOAD_FOLDER = BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads")
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
# Not: Eski .xls / .doc formatları openpyxl / python-docx ile okunamaz
ALLOWED_EXTENSIONS = {".pdf", ".xlsx", ".docx"}
MAX_FILE_SIZE_MB = 50

# Gemini AI
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite-preview")

# Desteklenen bütçe para birimleri
SUPPORTED_CURRENCIES = ("TRY", "USD", "EUR", "GBP")

# NewsData.io
NEWSDATA_API_KEY = os.getenv("NEWSDATA_API_KEY", "")

# Commodities-API
COMMODITIES_API_KEY = os.getenv("COMMODITIES_API_KEY", "")

# Tavily AI (Firma güven araştırması)
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

# Upstash Redis (Vercel kalıcı depolama)
UPSTASH_REDIS_REST_URL = os.getenv("UPSTASH_REDIS_REST_URL", "")
UPSTASH_REDIS_REST_TOKEN = os.getenv("UPSTASH_REDIS_REST_TOKEN", "")

# Supabase (kalıcı depolama - önerilen)
SUPABASE_URL = os.getenv("SUPABASE_URL", "")
SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
SUPABASE_TABLE = os.getenv("SUPABASE_TABLE", "processes")

# Cache süreleri (saniye)
CACHE_CURRENCY_TTL = 3600  # 1 saat
CACHE_NEWS_TTL = 1800  # 30 dakika
CACHE_COMMODITY_TTL = 86400  # 24 saat
CACHE_TRUST_TTL = 3600  # 1 saat
