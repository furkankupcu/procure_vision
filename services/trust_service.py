"""ProcureVision — Firma Güven ve İstihbarat Servisi

Teklif veren firmaların güvenilirliğini skorlar:
  - Tavily AI    → Firma dijital ayak izi araması (şikayet, dava, referans)
  - Gemini AI    → Toplanan verilerden 1-100 arası güven skoru üretimi
"""

import json
import asyncio
import time
import logging
from typing import Optional

import aiohttp

from google import genai
from google.genai import types

import config

logger = logging.getLogger(__name__)

# ─── Cache (intel_service.py pattern'ı) ──────────────────────────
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


# ─── Gemini Client (ai_analyzer.py pattern'ı) ───────────────────

def _get_client() -> genai.Client:
    """Gemini client oluştur."""
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.startswith("your_"):
        raise ValueError(
            "GEMINI_API_KEY yapılandırılmamış. "
            ".env dosyasına geçerli bir API key ekleyin."
        )
    return genai.Client(api_key=config.GEMINI_API_KEY)


# ─── 1. Firma Dijital Ayak İzi Araması (Tavily) ─────────────────

async def search_company_reputation(firma_adi: str) -> dict:
    """Tavily API ile firma itibar araması yap.

    3 farklı sorgu paralel olarak çalıştırılır:
      - Şikayet araması
      - Dava/iflas araması
      - Referans/müşteri araması
    """
    if not config.TAVILY_API_KEY or config.TAVILY_API_KEY.startswith("your_"):
        logger.info("Tavily API key yapılandırılmamış, güven araması atlanıyor.")
        return {
            "firma_adi": firma_adi,
            "available": False,
            "message": "Tavily API key yapılandırılmamış. Firma araştırması yapılamadı.",
            "results": [],
        }

    # Cache kontrolü
    cache_key = f"trust_{firma_adi}"
    cached = _get_cached(cache_key, config.CACHE_TRUST_TTL)
    if cached:
        return cached

    queries = [
        f'"{firma_adi}" şikayet',
        f'"{firma_adi}" dava iflas',
        f'"{firma_adi}" referans müşteri',
    ]

    all_results = []

    async with aiohttp.ClientSession() as session:
        tasks = [_tavily_search(session, q) for q in queries]
        responses = await asyncio.gather(*tasks, return_exceptions=True)

    for i, resp in enumerate(responses):
        if isinstance(resp, Exception):
            logger.warning(f"Tavily arama hatası ('{queries[i]}'): {resp}")
            continue
        if isinstance(resp, list):
            all_results.extend(resp)

    result = {
        "firma_adi": firma_adi,
        "available": True,
        "result_count": len(all_results),
        "results": all_results,
    }

    _set_cache(cache_key, result)
    return result


async def _tavily_search(session: aiohttp.ClientSession, query: str) -> list:
    """Tek bir Tavily arama sorgusu çalıştır."""
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": config.TAVILY_API_KEY,
        "query": query,
        "search_depth": "basic",
        "max_results": 5,
        "include_answer": True,
    }

    async with session.post(
        url,
        json=payload,
        timeout=aiohttp.ClientTimeout(total=15),
    ) as resp:
        resp.raise_for_status()
        data = await resp.json()

    results = []

    # Tavily'nin AI özet cevabı
    if data.get("answer"):
        results.append({
            "type": "ai_summary",
            "query": query,
            "content": data["answer"],
            "source": "Tavily AI",
        })

    # Arama sonuçları
    for item in data.get("results", []):
        results.append({
            "type": "search_result",
            "query": query,
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "content": item.get("content", "")[:500],
            "score": item.get("score", 0),
            "source": "Tavily",
        })

    return results


# ─── 2. Fiyat Anomali Tespiti (yfinance — PLACEHOLDER) ──────────

async def check_price_anomaly(
    urun: str,
    birim_fiyat: float,
    para_birimi: str = "USD",
) -> dict:
    """Teklifteki birim fiyatı borsa/emtia fiyatıyla karşılaştır.

    NOT: Bu fonksiyon şu an placeholder'dır.
    yfinance entegrasyonu başka bir branch'te eklenmektedir.
    Entegrasyon tamamlandığında bu fonksiyon güncellenecektir.

    Args:
        urun: Ürün/emtia türü (örn: "Bakır", "Alüminyum")
        birim_fiyat: Teklifteki birim fiyat
        para_birimi: Fiyatın para birimi

    Returns:
        Anomali analiz sonucu dict'i
    """
    return {
        "status": "not_implemented",
        "urun": urun,
        "teklif_fiyat": birim_fiyat,
        "para_birimi": para_birimi,
        "message": "yfinance entegrasyonu bekleniyor. Fiyat anomali tespiti henüz aktif değil.",
    }


# ─── 3. LLM Tabanlı Güven Skorlama (Gemini) ────────────────────

TRUST_SCORE_PROMPT = """Sen bir firma güvenilirlik analiz uzmanısın. Aşağıdaki bilgileri değerlendir
ve firmanın güvenilirliğini skorla.

## Firma Bilgileri
- **Firma Adı:** {firma_adi}
- **Konum:** {konum}
- **Toplam Teklif Fiyatı:** {toplam_fiyat} {para_birimi}
- **Ürün Sayısı:** {urun_sayisi}
- **Teslimat Süresi:** {teslimat_suresi}

## İnternet Araştırma Sonuçları
{arama_sonuclari}

---

Yukarıdaki verileri değerlendirerek aşağıdaki JSON yapısını doldur.

**Skorlama kuralları:**
- risk_puani: 1-100 arası (1 = çok güvenilir, 100 = çok riskli)
- Şikayet/dava bulguları varsa puanı yükselt
- Hiç bilgi bulunamazsa "Bilinmiyor" olarak işaretle
- Referans/olumlu bulgu varsa puanı düşür

```json
{{
  "risk_puani": 35,
  "risk_nedenleri": [
    "Neden 1",
    "Neden 2"
  ],
  "olumlu_bulgular": [
    "Olumlu bulgu 1"
  ],
  "finansal_durum": "Güvenilir | Şüpheli | Bilinmiyor",
  "karar_tavsiyesi": "Onay | Beklet | Reddet",
  "detayli_analiz": "2-3 paragraflık detaylı değerlendirme..."
}}
```

SADECE JSON döndür, başka hiçbir şey yazma. JSON'un valid olduğundan emin ol.
"""


async def generate_trust_score(
    firma_adi: str,
    teklif_ozeti: dict,
    arama_sonuclari: dict,
) -> dict:
    """Gemini ile firma güven skoru üret.

    Args:
        firma_adi: Firma adı
        teklif_ozeti: AI tarafından çıkarılmış teklif verisi
        arama_sonuclari: Tavily arama sonuçları

    Returns:
        risk_puani, risk_nedenleri, finansal_durum, karar_tavsiyesi içeren dict
    """
    client = _get_client()

    # Arama sonuçlarını metne dönüştür
    arama_text = ""
    if arama_sonuclari.get("available") and arama_sonuclari.get("results"):
        for r in arama_sonuclari["results"]:
            if r["type"] == "ai_summary":
                arama_text += f"\n**AI Özet ({r['query']}):** {r['content']}\n"
            else:
                arama_text += f"\n- [{r['title']}]({r.get('url', '')}) — {r['content'][:200]}\n"
    else:
        arama_text = "İnternet araştırması yapılamadı veya sonuç bulunamadı."

    prompt = TRUST_SCORE_PROMPT.format(
        firma_adi=firma_adi,
        konum=teklif_ozeti.get("konum", "Bilinmiyor"),
        toplam_fiyat=teklif_ozeti.get("toplam_fiyat", "Belirtilmemiş"),
        para_birimi=teklif_ozeti.get("para_birimi", ""),
        urun_sayisi=len(teklif_ozeti.get("urunler", [])),
        teslimat_suresi=teklif_ozeti.get("teslimat_suresi", "Belirtilmemiş"),
        arama_sonuclari=arama_text,
    )

    try:
        response = await client.aio.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=2048,
            ),
        )

        raw = response.text.strip()

        # JSON bloğunu çıkar
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        return json.loads(raw)

    except json.JSONDecodeError as e:
        logger.error(f"Güven skoru JSON parse hatası ({firma_adi}): {e}")
        return {
            "risk_puani": 50,
            "risk_nedenleri": ["Güven analizi sırasında veri ayrıştırma hatası oluştu"],
            "olumlu_bulgular": [],
            "finansal_durum": "Bilinmiyor",
            "karar_tavsiyesi": "Beklet",
            "detayli_analiz": f"Analiz sırasında bir hata oluştu: {e}",
        }
    except Exception as e:
        logger.error(f"Güven skoru üretme hatası ({firma_adi}): {e}")
        return {
            "risk_puani": 50,
            "risk_nedenleri": [f"Analiz hatası: {str(e)}"],
            "olumlu_bulgular": [],
            "finansal_durum": "Bilinmiyor",
            "karar_tavsiyesi": "Beklet",
            "detayli_analiz": f"Güven analizi sırasında bir hata oluştu: {e}",
        }


# ─── 5. Orchestrator ────────────────────────────────────────────

async def run_trust_analysis(extractions: list[dict]) -> list[dict]:
    """Tüm teklifler için güven analizi çalıştır.

    Her extraction'dan firma bilgilerini çıkarır,
    Tavily ile itibar araştırması yapar ve Gemini ile skorlar.
    """
    trust_results = []

    for ext in extractions:
        if not isinstance(ext, dict) or "error" in ext:
            continue

        firma_adi = ext.get("firma_adi", "Bilinmeyen Firma")
        logger.info(f"Güven analizi başlatılıyor: {firma_adi}")

        arama_sonuclari = await search_company_reputation(firma_adi)

        trust_score = await generate_trust_score(
            firma_adi=firma_adi,
            teklif_ozeti=ext,
            arama_sonuclari=arama_sonuclari,
        )

        trust_results.append({
            "firma_adi": firma_adi,
            "arama_sonuclari": arama_sonuclari,
            "trust_score": trust_score,
        })

        logger.info(
            f"Güven analizi tamamlandı: {firma_adi} — "
            f"Risk: {trust_score.get('risk_puani', '?')}/100, "
            f"Tavsiye: {trust_score.get('karar_tavsiyesi', '?')}"
        )

    return trust_results
