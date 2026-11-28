"""ProcureVision — Piyasa İstihbarat Servisi (Market Intelligence)

Güçlü ve güvenilir veri kaynakları kullanarak piyasa istihbaratı sağlar:
  - Yahoo Finance (yfinance) → Döviz kurları, emtia ETF'leri ve çelik futures
  - GDELT API               → Jeopolitik olaylar/haberler (API key gerekmez)
  - Commodities-API         → Emtia fiyatları yedek (ücretsiz key)
"""

import os
import time
import asyncio
import logging
from typing import Optional
from datetime import datetime

import aiohttp
import yfinance as yf

import config

# Vercel'de yfinance cache dizinini /tmp'ye yönlendir (home dizini read-only)
if config.IS_VERCEL:
    os.makedirs("/tmp/yfinance_cache", exist_ok=True)
    yf.set_tz_cache_location("/tmp/yfinance_cache")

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


def _latest_close(symbol: str) -> Optional[tuple[float, str]]:
    """Yahoo Finance'ten son kapanış fiyatını ve tarihini al (bloklayan çağrı)."""
    data = yf.Ticker(symbol).history(period="5d")
    if data.empty:
        return None
    return float(data["Close"].iloc[-1]), data.index[-1].strftime("%Y-%m-%d")


async def _latest_close_async(symbol: str) -> Optional[tuple[float, str]]:
    """yfinance çağrısını event loop'u bloklamadan çalıştır."""
    return await asyncio.to_thread(_latest_close, symbol)


# ─── 1. Döviz Kurları (Yahoo Finance - Çok Güvenilir) ────────

SUPPORTED_CURRENCIES = ("TRY", "USD", "EUR", "GBP", "CHF")

async def get_exchange_rates(base: str = "TRY") -> dict:
    """Yahoo Finance'den güncel döviz kurlarını getir.

    Çok daha güvenilir ve güncel veri sağlar.
    """
    cache_key = f"currency_{base}"
    cached = _get_cached(cache_key, config.CACHE_CURRENCY_TTL)
    if cached:
        return cached

    try:
        rates = {}

        # Ana para birimleri (TRY dahil — bütçe USD/EUR olsa bile TRY karşılığı gerekir)
        currencies = [c for c in SUPPORTED_CURRENCIES if c != base]
        results = await asyncio.gather(
            *[_latest_close_async(f"{base}{c}=X") for c in currencies],
            return_exceptions=True,
        )

        for currency, res in zip(currencies, results):
            if isinstance(res, Exception):
                logger.warning(f"Yahoo Finance {base}{currency}=X alınamadı: {res}")
            elif res:
                rates[currency] = round(res[0], 6)

        if not rates:
            # Yahoo Finance hiç veri döndürmediyse yedeğe geç
            return await _fallback_exchange_rates(base)

        result = {
            "base": base,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "rates": rates,
            "source": "Yahoo Finance (yfinance)"
        }
        _set_cache(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"Yahoo Finance döviz kurları alınamadı: {e}")
        # Fallback to frankfurter.app
        return await _fallback_exchange_rates(base)


async def _fallback_exchange_rates(base: str = "TRY") -> dict:
    """Yahoo Finance başarısız olursa frankfurter.app yedeği."""
    try:
        url = "https://api.frankfurter.dev/v1/latest"
        params = {
            "base": base,
            "symbols": ",".join(c for c in SUPPORTED_CURRENCIES if c != base),
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        result = {
            "base": data.get("base", base),
            "date": data.get("date", ""),
            "rates": data.get("rates", {}),
            "source": "frankfurter.app (fallback)"
        }
        if result["rates"]:
            _set_cache(f"currency_{base}", result)
        return result
    except Exception as e:
        logger.error(f"Fallback döviz kuru alınamadı: {e}")
        return {
            "base": base,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "rates": {},
            "source": "unavailable",
            "error": str(e)
        }


# ─── 2. Emtia Fiyatları (Yahoo Finance) ──────────────────────

# Yahoo Finance — ETF'ler + Çelik/Demir
COMMODITY_SYMBOLS = {
    "GLD": "Altın (Gold ETF)",
    "SLV": "Gümüş (Silver ETF)",
    "USO": "Petrol (Oil ETF)",
    "UNG": "Doğalgaz (Natural Gas ETF)",
    "CPER": "Bakır (Copper ETF)",
    "SLX": "Çelik ETF (SLX)",
}


async def get_commodity_prices() -> dict:
    """Yahoo Finance'den güncel emtia fiyatlarını getir.

    Altın, Gümüş, Petrol, Doğalgaz, Bakır ETF + Çelik ETF ve HRC Futures.
    """
    cache_key = "commodities_yf"
    cached = _get_cached(cache_key, config.CACHE_COMMODITY_TTL)
    if cached:
        return cached

    result = {}
    symbols = list(COMMODITY_SYMBOLS.items())
    responses = await asyncio.gather(
        *[_latest_close_async(symbol) for symbol, _ in symbols],
        return_exceptions=True,
    )

    for (symbol, label), res in zip(symbols, responses):
        if isinstance(res, Exception):
            logger.warning(f"Yahoo Finance {symbol} alınamadı: {res}")
        elif res:
            price, date = res
            result[label] = {
                "price": round(price, 2),
                "unit": "USD",
                "symbol": symbol,
                "source": "Yahoo Finance",
                "date": date,
            }

    if not result:
        result = await _fallback_commodity_prices()

    # Boş sonucu 24 saat cache'lemeyelim; bir sonraki analizde tekrar denensin
    if result:
        _set_cache(cache_key, result)
    return result


async def _fallback_commodity_prices() -> dict:
    """Yahoo Finance başarısız olursa Commodities-API yedeği."""
    if not config.COMMODITIES_API_KEY or config.COMMODITIES_API_KEY.startswith("your_"):
        return {}

    fallback_symbols = ["GOLD", "COPPER", "ALUMINUM", "BRENTOIL"]

    try:
        url = "https://commodities-api.com/api/latest"
        params = {
            "access_key": config.COMMODITIES_API_KEY,
            "base": "USD",
            "symbols": ",".join(fallback_symbols),
        }
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        if not data.get("success"):
            return {}

        rates = data.get("data", {}).get("rates", {})
        result = {}
        for symbol, rate in rates.items():
            try:
                price = round(1 / float(rate), 2) if float(rate) > 0 else 0
                result[symbol] = {
                    "price": price,
                    "unit": "USD",
                    "source": "Commodities-API (fallback)"
                }
            except (ValueError, ZeroDivisionError):
                continue

        return result

    except Exception as e:
        logger.warning(f"Fallback emtia fiyatları alınamadı: {e}")
        return {}


# ─── 3. Jeopolitik Haberler (GDELT API) ────────────────────────

async def get_geopolitical_news(query: str = "trade war sanctions shipping route", max_results: int = 10) -> list:
    """GDELT API'den jeopolitik haber/olay verisi al."""
    cache_key = f"gdelt_{query}"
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

        if articles:
            _set_cache(cache_key, articles)
        return articles

    except Exception as e:
        logger.warning(f"GDELT verileri alınamadı: {e}")
        return []


# ─── Birleşik İstihbarat ───────────────────────────────────────

async def gather_intel(
    supplier_countries: list[str] | None = None,
    currency_base: str = "TRY"
) -> dict:
    """
    Tüm istihbarat kaynaklarından veri toplayarak birleşik rapor oluştur.
    Yahoo Finance öncelikli, API'ler yedek olarak kullanılır.
    Bu rapor AI'a analiz bağlamı olarak gönderilir.
    """
    intel = {
        "timestamp": datetime.now().isoformat(),
        "exchange_rates": {},
        "geopolitical_alerts": [],
        "commodity_prices": {},
        "data_sources": {
            "primary": "Yahoo Finance (yfinance)",
            "fallbacks": ["frankfurter.app", "GDELT", "Commodities-API"]
        }
    }

    # 1. Döviz kurları — Yahoo Finance (çok güvenilir)
    intel["exchange_rates"] = await get_exchange_rates(currency_base)

    # 2. Jeopolitik haberler — GDELT'te boşluk = VE, bu yüzden konuları VEYA ile bağla
    topic_query = '("supply chain" OR sanctions OR "trade war" OR "shipping disruption")'
    countries = []
    for loc in supplier_countries or []:
        # "İstanbul, Türkiye" → "Türkiye"
        country = str(loc).split(",")[-1].strip().replace('"', "")
        if len(country) > 2 and country not in countries:
            countries.append(country)

    news = []
    if countries:
        country_query = " OR ".join(f'"{c}"' for c in countries[:3])
        if len(countries[:3]) > 1:
            country_query = f"({country_query})"
        news = await get_geopolitical_news(query=f"{topic_query} {country_query}", max_results=10)
    if not news:
        news = await get_geopolitical_news(query=topic_query, max_results=10)

    seen_titles = set()
    for article in news:
        normalized = (article.get("title") or "").strip().lower()
        if normalized not in seen_titles:
            seen_titles.add(normalized)
            intel["geopolitical_alerts"].append(article)

    # 3. Emtia fiyatları — Yahoo Finance (çelik/demir dahil)
    intel["commodity_prices"] = await get_commodity_prices()

    return intel

