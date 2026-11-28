"""ProcureVision — Ortak Gemini yardımcıları

Tüm servisler aynı client oluşturma, JSON ayrıştırma ve veri normalizasyonu
mantığını buradan kullanır.
"""

import json
import re
from typing import Any, Optional

from google import genai
from google.genai import types

import config


def get_client() -> genai.Client:
    """Gemini client oluştur."""
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.startswith("your_"):
        raise ValueError(
            "GEMINI_API_KEY yapılandırılmamış. "
            ".env dosyasına geçerli bir API key ekleyin. "
            "https://aistudio.google.com/ adresinden ücretsiz alabilirsiniz."
        )
    return genai.Client(api_key=config.GEMINI_API_KEY)


async def generate_text(
    prompt: str, temperature: float, max_output_tokens: int
) -> str:
    """Gemini'den metin yanıtı al. Boş yanıtta anlaşılır bir hata fırlatır."""
    client = get_client()
    response = await client.aio.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=max_output_tokens,
        ),
    )
    text = response.text
    if not text:
        raise ValueError(
            "Gemini boş yanıt döndürdü (içerik filtresi veya token limiti olabilir)."
        )
    return text.strip()


def parse_json_response(raw: str) -> Any:
    """Model yanıtından JSON çıkar (```json ... ``` bloklarını da destekler)."""
    raw = raw.strip()
    if "```json" in raw:
        raw = raw.split("```json", 1)[1].split("```", 1)[0].strip()
    elif "```" in raw:
        raw = raw.split("```", 1)[1].split("```", 1)[0].strip()
    return json.loads(raw)


# ─── Sayı normalizasyonu ─────────────────────────────────────────

_NUMBER_RE = re.compile(r"-?[\d.,]+")


def to_number(value: Any) -> Optional[float]:
    """AI'ın döndürdüğü fiyat/miktar değerini float'a çevir.

    "12.500,00 TL", "1,234.56", "₺ 9.999", 1500 gibi tüm biçimleri destekler.
    Çevrilemeyen değerlerde None döner.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None

    match = _NUMBER_RE.search(value.replace(" ", ""))
    if not match:
        return None
    num = match.group(0).strip(".,")
    if not num or num == "-":
        return None

    has_dot, has_comma = "." in num, "," in num
    if has_dot and has_comma:
        # Sonda gelen ayraç ondalık ayracıdır
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")  # 12.500,00
        else:
            num = num.replace(",", "")  # 12,500.00
    elif has_comma:
        parts = num.split(",")
        # "12,5" → ondalık; "12,500" / "1,250,000" → binlik
        if len(parts) == 2 and len(parts[1]) != 3:
            num = num.replace(",", ".")
        else:
            num = num.replace(",", "")
    elif has_dot:
        parts = num.split(".")
        # "12.500" / "1.250.000" → binlik (TR); "12.5" → ondalık
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3):
            num = num.replace(".", "")

    try:
        return float(num)
    except ValueError:
        return None


def normalize_extraction(data: Any) -> dict:
    """Teklif çıkarım sonucunu şablonların güvenle kullanabileceği biçime getir."""
    if isinstance(data, list):
        data = next((d for d in data if isinstance(d, dict)), None)
    if not isinstance(data, dict):
        return {"error": "AI beklenen formatta (JSON nesnesi) veri döndürmedi."}

    data["toplam_fiyat"] = to_number(data.get("toplam_fiyat"))

    urunler = data.get("urunler")
    if not isinstance(urunler, list):
        urunler = []
    clean_items = []
    for item in urunler:
        if not isinstance(item, dict):
            continue
        for key in ("birim_fiyat", "miktar", "toplam"):
            item[key] = to_number(item.get(key))
        clean_items.append(item)
    data["urunler"] = clean_items

    if not isinstance(data.get("iletisim"), dict):
        data["iletisim"] = {}

    return data


def normalize_trust_score(data: Any) -> dict:
    """Güven skoru yanıtını normalize et (risk_puani her zaman 1-100 arası int)."""
    if not isinstance(data, dict):
        data = {}
    score = to_number(data.get("risk_puani"))
    data["risk_puani"] = int(min(max(score, 1), 100)) if score is not None else 50
    for key in ("risk_nedenleri", "olumlu_bulgular"):
        if not isinstance(data.get(key), list):
            data[key] = []
    data.setdefault("finansal_durum", "Bilinmiyor")
    data.setdefault("karar_tavsiyesi", "Beklet")
    return data
