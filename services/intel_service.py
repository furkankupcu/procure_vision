"""ProcureVision — Piyasa İstihbarat Servisi (Market Intelligence)

Güçlü ve güvenilir veri kaynakları kullanarak piyasa istihbaratı sağlar:
  - Yahoo Finance (yfinance) → Döviz kurları ve emtia fiyatları (çok güvenilir)
  - GDELT API              → Jeopolitik olaylar/haberler (API key gerekmez)
  - NewsData.io            → Bölgesel haberler (ücretsiz key)
  - Commodities-API        → Emtia fiyatları yedek (ücretsiz key)
  - Investpy (gelecek)     → Özel emtialar ve teknik sinyaller
"""

import time
import logging
from typing import Optional
from datetime import datetime

import aiohttp
import yfinance as yf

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


# ─── 1. Döviz Kurları (Yahoo Finance - Çok Güvenilir) ────────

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

        # Ana para birimleri
        currency_pairs = {
            "USD": f"{base}USD=X" if base != "USD" else None,
            "EUR": f"{base}EUR=X" if base != "EUR" else None,
            "GBP": f"{base}GBP=X" if base != "GBP" else None,
            "CHF": f"{base}CHF=X" if base != "CHF" else None,
        }

        for currency, ticker_symbol in currency_pairs.items():
            if ticker_symbol:
                try:
                    ticker = yf.Ticker(ticker_symbol)
                    # Son 1 günün verisini al
                    data = ticker.history(period="1d")
                    if not data.empty:
                        # En son kapanış fiyatı
                        latest_price = data['Close'].iloc[-1]
                        rates[currency] = round(float(latest_price), 4)
                        logger.debug(f"{base}/{currency}: {rates[currency]}")
                except Exception as e:
                    logger.warning(f"Yahoo Finance {ticker_symbol} alınamadı: {e}")
                    continue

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
        url = f"https://api.frankfurter.dev/v1/latest?from={base}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                resp.raise_for_status()
                data = await resp.json()

        return {
            "base": data.get("base", base),
            "date": data.get("date", ""),
            "rates": data.get("rates", {}),
            "source": "frankfurter.app (fallback)"
        }
    except Exception as e:
        logger.error(f"Fallback döviz kuru alınamadı: {e}")
        return {
            "base": base,
            "date": datetime.now().strftime("%Y-%m-%d"),
            "rates": {},
            "source": "unavailable",
            "error": str(e)
        }


# ─── 2. Emtia Fiyatları (Yahoo Finance - Birincil) ────────────

async def get_commodity_prices(symbols: list[str] | None = None) -> dict:
    """Yahoo Finance'den güncel emtia fiyatlarını getir.

    Çok daha güvenilir ve kapsamlı veri.
    """
    if symbols is None:
        # Satın alma için yaygın emtialar - Yahoo Finance ETF sembolleri
        symbols = ["GLD", "SLV", "USO", "UNG", "CPER"]  # Gold ETF, Silver ETF, Oil ETF, Natural Gas ETF, Copper ETF

    symbols_str = ",".join(symbols)
    cache_key = f"commodities_yf_{symbols_str}"
    cached = _get_cached(cache_key, config.CACHE_COMMODITY_TTL)
    if cached:
        return cached

    try:
        result = {}

        # Commodity name mapping
        commodity_names = {
            "GLD": "GOLD_ETF",
            "SLV": "SILVER_ETF",
            "USO": "OIL_ETF",
            "UNG": "NATURAL_GAS_ETF",
            "CPER": "COPPER_ETF",
        }

        for symbol in symbols:
            try:
                ticker = yf.Ticker(symbol)
                data = ticker.history(period="1d")

                if not data.empty:
                    latest_price = data['Close'].iloc[-1]
                    commodity_name = commodity_names.get(symbol, symbol)

                    result[commodity_name] = {
                        "price": round(float(latest_price), 2),
                        "unit": "USD",
                        "symbol": symbol,
                        "source": "Yahoo Finance",
                        "date": data.index[-1].strftime("%Y-%m-%d")
                    }
                    logger.debug(f"{commodity_name}: ${result[commodity_name]['price']}")

            except Exception as e:
                logger.warning(f"Yahoo Finance {symbol} alınamadı: {e}")
                continue

        _set_cache(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"Yahoo Finance emtia fiyatları alınamadı: {e}")
        # Fallback to Commodities-API
        return await _fallback_commodity_prices(symbols)


async def _fallback_commodity_prices(symbols: list[str] | None = None) -> dict:
    """Yahoo Finance başarısız olursa Commodities-API yedeği."""
    if not config.COMMODITIES_API_KEY or config.COMMODITIES_API_KEY.startswith("your_"):
        return {}

    if symbols is None:
        symbols = ["GOLD", "COPPER", "ALUMINUM", "BRENTOIL"]

    try:
        url = "https://commodities-api.com/api/latest"
        params = {
            "access_key": config.COMMODITIES_API_KEY,
            "base": "USD",
            "symbols": ",".join(symbols),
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


# ─── 4. Bölgesel Haberler (NewsData.io) ────────────────────────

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
                "url": item.get("link", ""),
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


# ─── Birleşik İstihbarat ───────────────────────────────────────

async def gather_intel(
    supplier_countries: list[str] | None = None,
    relevant_commodities: list[str] | None = None,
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
        "regional_news": [],
        "commodity_prices": {},
        "data_sources": {
            "primary": "Yahoo Finance (yfinance)",
            "fallbacks": ["frankfurter.app", "GDELT", "NewsData.io", "Commodities-API"]
        }
    }

    # 1. Döviz kurları — Yahoo Finance (çok güvenilir)
    intel["exchange_rates"] = await get_exchange_rates(currency_base)

    # 2. Jeopolitik haberler — ticaret, savaş, lojistik riskleri
    queries = [
        "trade war sanctions shipping route disruption",
        "supply chain crisis logistics risk",
        "commodity price volatility market disruption"
    ]
    if supplier_countries:
        for country in supplier_countries:
            queries.append(f"{country} trade economy risk geopolitical")

    for q in queries[:3]:  # Rate limit koruması
        news = await get_geopolitical_news(query=q, max_results=5)
        intel["geopolitical_alerts"].extend(news)

    # 3. Bölgesel haberler
    countries = supplier_countries or ["tr"]
    for country in countries[:3]:
        regional = await get_regional_news(country=country)
        intel["regional_news"].extend(regional)

    # 4. Emtia fiyatları — Yahoo Finance (çok güvenilir)
    if relevant_commodities:
        # Convert commodity names to Yahoo symbols
        yahoo_symbols = []
        commodity_mapping = {
            "GOLD": "GLD",
            "SILVER": "SLV",
            "OIL": "USO",
            "COPPER": "CPER",
            "NATURAL_GAS": "UNG"
        }

        for commodity in relevant_commodities:
            symbol = commodity_mapping.get(commodity.upper(), None)
            if symbol:
                yahoo_symbols.append(symbol)

        if yahoo_symbols:
            intel["commodity_prices"] = await get_commodity_prices(yahoo_symbols)
        else:
            intel["commodity_prices"] = await get_commodity_prices()
    else:
        intel["commodity_prices"] = await get_commodity_prices()

    return intel

