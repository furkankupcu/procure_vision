"""ProcureVision — Piyasa İstihbarat Servisi (Market Intelligence)

4 ücretsiz API'den veri toplayarak AI analizine bağlam sağlar:
  - frankfurter.app  → Döviz kurları (API key gerekmez)
  - GDELT API        → Jeopolitik olaylar/haberler (API key gerekmez)
  - NewsData.io      → Bölgesel haberler (ücretsiz key)
  - Commodities-API  → Emtia fiyatları (ücretsiz key)
"""

import time
import logging
from typing import Optional
from datetime import datetime

import aiohttp

import config

logger = logging.getLogger(__name__)

# ─── Basit Cache ────────────────────────────────────────────────
_cache: dict = {}


def _get_cached(key: str, ttl: int) -> Optional[dict]:
    """Cache'den veri al (TTL kontrolü ile)."""
    entry = _cache.get(key)
    if entry and (time.time() - entry["ts"]) < ttl:
        return entry["data"]
    return None


def _set_cache(key: str, data: dict):
    """Cache'e veri yaz."""
    _cache[key] = {"data": data, "ts": time.time()}


# ─── 1. Döviz Kurları (frankfurter.app) ────────────────────────

async def get_exchange_rates(base: str = "TRY") -> dict:
    """Güncel döviz kurlarını getir."""
    cache_key = f"currency_{base}"
    cached = _get_cached(cache_key, config.CACHE_CURRENCY_TTL)
    if cached:
        return cached

    try:
        # frankfurter.app ECB verileri kullanır
        url = f"https://api.frankfurter.dev/v1/latest?from={base}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        result = {
            "base": data.get("base", base),
            "date": data.get("date", ""),
            "rates": data.get("rates", {}),
            "source": "frankfurter.app (ECB)"
        }
        _set_cache(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"Döviz kuru alınamadı: {e}")
        return {
            "base": base,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "rates": {},
            "source": "unavailable",
            "error": str(e)
        }


# ─── 2. Jeopolitik Haberler (GDELT API) ────────────────────────

async def get_geopolitical_news(query: str = "trade war sanctions shipping route", max_results: int = 10) -> list:
    """GDELT API'den jeopolitik haber/olay verisi al."""
    cache_key = f"gdelt_{query[:30]}"
    cached = _get_cached(cache_key, config.CACHE_NEWS_TTL)
    if cached:
        return cached

    try:
        # GDELT DOC 2.0 API — full text search
        url = "https://api.gdeltproject.org/api/v2/doc/doc"
        params = {
            "query": query,
            "mode": "ArtList",
            "maxrecords": max_results,
            "format": "json",
            "sort": "DateDesc",
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                resp.raise_for_status()
                data = await resp.json(content_type=None)

        articles = []
        for article in data.get("articles", [])[:max_results]:
            articles.append({
                "title": article.get("title", ""),
                "url": article.get("url", ""),
                "source": article.get("domain", ""),
                "date": article.get("seendate", ""),
                "language": article.get("language", ""),
                "tone": article.get("tone", 0),
                "origin": "GDELT"
            })

        _set_cache(cache_key, articles)
        return articles

    except Exception as e:
        logger.warning(f"GDELT verileri alınamadı: {e}")
        return []


# ─── 3. Bölgesel Haberler (NewsData.io) ────────────────────────

async def get_regional_news(country: str = "tr", category: str = "business", max_results: int = 5) -> list:
    """NewsData.io'dan bölgesel haberler al."""
    if not config.NEWSDATA_API_KEY or config.NEWSDATA_API_KEY.startswith("your_"):
        logger.info("NewsData.io API key yapılandırılmamış, atlanıyor.")
        return []

    cache_key = f"newsdata_{country}_{category}"
    cached = _get_cached(cache_key, config.CACHE_NEWS_TTL)
    if cached:
        return cached

    try:
        url = "https://newsdata.io/api/1/latest"
        params = {
            "apikey": config.NEWSDATA_API_KEY,
            "country": country,
            "category": category,
            "language": "tr,en",
            "size": max_results,
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        articles = []
        for item in data.get("results", [])[:max_results]:
            articles.append({
                "title": item.get("title", ""),
                "description": item.get("description", ""),
                "country": country,
                "category": category,
                "date": item.get("pubDate", ""),
                "source": item.get("source_name", ""),
                "origin": "NewsData.io"
            })

        _set_cache(cache_key, articles)
        return articles

    except Exception as e:
        logger.warning(f"NewsData.io verileri alınamadı: {e}")
        return []


# ─── 4. Emtia Fiyatları (Commodities-API) ─────────────────────

async def get_commodity_prices(symbols: list[str] | None = None) -> dict:
    """Güncel emtia fiyatlarını getir."""
    if not config.COMMODITIES_API_KEY or config.COMMODITIES_API_KEY.startswith("your_"):
        logger.info("Commodities-API key yapılandırılmamış, atlanıyor.")
        return {}

    if symbols is None:
        # Satın alma için yaygın emtialar
        symbols = ["STEEL", "COPPER", "ALUMINUM", "BRENTOIL", "GOLD"]

    symbols_str = ",".join(symbols)
    cache_key = f"commodities_{symbols_str}"
    cached = _get_cached(cache_key, config.CACHE_COMMODITY_TTL)
    if cached:
        return cached

    try:
        url = "https://commodities-api.com/api/latest"
        params = {
            "access_key": config.COMMODITIES_API_KEY,
            "base": "USD",
            "symbols": symbols_str,
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        if not data.get("success"):
            logger.warning(f"Commodities-API hatası: {data.get('error', {})}")
            return {}

        rates = data.get("data", {}).get("rates", {})
        result = {}
        for symbol, rate in rates.items():
            try:
                # API ters oran veriyor (1 emtia = X USD)
                price = round(1 / float(rate), 2) if float(rate) > 0 else 0
                result[symbol] = {
                    "price": price,
                    "unit": "USD",
                    "source": "Commodities-API"
                }
            except (ValueError, ZeroDivisionError):
                continue

        _set_cache(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"Emtia fiyatları alınamadı: {e}")
        return {}


# ─── Birleşik İstihbarat ───────────────────────────────────────

async def gather_intel(
    supplier_countries: list[str] | None = None,
    relevant_commodities: list[str] | None = None,
    currency_base: str = "TRY"
) -> dict:
    """
    Tüm istihbarat kaynaklarından veri toplayarak birleşik rapor oluştur.
    Bu rapor AI'a analiz bağlamı olarak gönderilir.
    """
    intel = {
        "timestamp": datetime.now().isoformat(),
        "exchange_rates": {},
        "geopolitical_alerts": [],
        "regional_news": [],
        "commodity_prices": {},
    }

    # 1. Döviz kurları
    intel["exchange_rates"] = await get_exchange_rates(currency_base)

    # 2. Jeopolitik haberler — ticaret, savaş, lojistik riskleri
    queries = [
        "trade war sanctions shipping route disruption",
        "supply chain crisis logistics",
    ]
    if supplier_countries:
        for country in supplier_countries:
            queries.append(f"{country} trade economy risk")

    for q in queries[:3]:  # Rate limit koruması
        news = await get_geopolitical_news(query=q, max_results=5)
        intel["geopolitical_alerts"].extend(news)

    # 3. Bölgesel haberler
    countries = supplier_countries or ["tr"]
    for country in countries[:3]:
        regional = await get_regional_news(country=country)
        intel["regional_news"].extend(regional)

    # 4. Emtia fiyatları
    if relevant_commodities:
        intel["commodity_prices"] = await get_commodity_prices(relevant_commodities)
    else:
        intel["commodity_prices"] = await get_commodity_prices()

    return intel
