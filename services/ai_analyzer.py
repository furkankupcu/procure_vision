"""ProcureVision — AI Analiz Servisi (Gemini)

İki aşamalı analiz:
  Aşama 1: Her teklif dosyasından yapılandırılmış veri çıkarma
  Aşama 2: Tüm teklifleri istihbarat verileriyle karşılaştırma + öneri
"""

import json
import logging
from typing import Optional

from google import genai
from google.genai import types

import config

logger = logging.getLogger(__name__)

# ─── Gemini Client ──────────────────────────────────────────────

def _get_client() -> genai.Client:
    """Gemini client oluştur."""
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.startswith("your_"):
        raise ValueError(
            "GEMINI_API_KEY yapılandırılmamış. "
            ".env dosyasına geçerli bir API key ekleyin. "
            "https://aistudio.google.com/ adresinden ücretsiz alabilirsiniz."
        )
    return genai.Client(api_key=config.GEMINI_API_KEY)


# ─── Aşama 1: Teklif Verisi Çıkarma ────────────────────────────

EXTRACTION_PROMPT = """Sen bir satın alma uzmanısın. Aşağıdaki teklif dosyasının içeriğini analiz et 
ve yapılandırılmış JSON formatında çıkar.

**Dosya Adı:** {filename}

**İçerik:**
{content}

---

Aşağıdaki JSON yapısını doldur. Bulunamayan bilgileri null olarak bırak:

```json
{{
  "firma_adi": "Firma/şirket adı",
  "konum": "Şehir, ülke",
  "iletisim": {{
    "telefon": "",
    "email": "",
    "yetkili": ""
  }},
  "urunler": [
    {{
      "ad": "Ürün/hizmet adı",
      "aciklama": "Kısa açıklama",
      "birim_fiyat": 0.00,
      "miktar": 0,
      "birim": "adet/kg/m2/...",
      "toplam": 0.00,
      "para_birimi": "TRY/USD/EUR/..."
    }}
  ],
  "toplam_fiyat": 0.00,
  "para_birimi": "TRY/USD/EUR/...",
  "kdv_dahil": true,
  "odeme_kosullari": "Ödeme koşulları açıklaması",
  "teslimat_suresi": "Teslimat süresi (gün/hafta)",
  "teslimat_yeri": "Teslimat adresi/yeri",
  "garanti_sartlari": "Garanti bilgileri",
  "gecerlilik_suresi": "Teklifin geçerlilik süresi",
  "ozel_notlar": "Ek bilgiler, özel şartlar vb."
}}
```

SADECE JSON döndür, başka hiçbir şey yazma. JSON'un valid olduğundan emin ol.
"""

async def extract_offer_data(filename: str, content: str) -> dict:
    """Teklif dosyasından yapılandırılmış veri çıkar."""
    client = _get_client()

    prompt = EXTRACTION_PROMPT.format(filename=filename, content=content[:15000])

    try:
        response = await client.aio.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=4096,
            ),
        )

        raw = response.text.strip()

        # JSON bloğunu çıkar (```json ... ``` arasından)
        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        return json.loads(raw)

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse hatası ({filename}): {e}")
        return {"error": f"Veri çıkarma hatası: {e}", "raw_response": raw[:500]}
    except Exception as e:
        logger.error(f"AI çıkarma hatası ({filename}): {e}")
        return {"error": str(e)}


# ─── Aşama 2: Karşılaştırma & Öneri ────────────────────────────

COMPARISON_PROMPT = """Sen deneyimli bir satın alma danışmanısın. Aşağıdaki teklifleri analiz edip
en uygun teklifi belirle.

## Süreç Bilgileri
- **Süreç Adı:** {process_name}
- **Bütçe:** {budget} {budget_currency}
- **Son Tarih:** {deadline}
- **Açıklama:** {description}

## Teklifler
{offers_text}

## Firma Güven Analizi (Risk Skorları)
{trust_text}

## Piyasa İstihbarat Verileri
{intel_text}

## Güncel Döviz Kurları (Yahoo Finance — BUNLARI KULLAN)
{exchange_rates_text}

---

**KRİTİK KURALLAR:**
1. Risk puanı %50'nin üzerinde olan firmayı KESİNLİKLE önerme. Bu firmalar güvenilir değil.
   Eğer tüm firmaların riski %50 üstündeyse, en düşük riskli olanı "dikkatli yaklaşım" notuyla öner.
2. Fiyat dönüşümlerinde (USD→TRY, EUR→TRY vb.) yukarıdaki güncel Yahoo Finance kurlarını kullan.
   Asla tahminî kur kullanma.

---

Aşağıdaki formatta detaylı bir analiz raporu oluştur. SIRALAMA ÖNEMLİ — bölümleri tam bu sırayla yaz:

### 0. YÖNETİCİ ÖZETİ
> Bu bölüm karar alıcı için tasarlanmıştır. Teknik detaylara girmeden, doğrudan sonuca odaklan.

- **🏆 Önerilen Teklif:** [Firma adı] — [Toplam fiyat ve para birimi]
- **📌 Kısa Gerekçe:** En fazla 2-3 cümle. Neden bu firma? (fiyat, teslimat süresi, güvenilirlik, kur avantajı vb.)
- **⚠️ Kritik Uyarı:** Varsa en önemli tek risk veya dikkat edilmesi gereken husus.
- **🥈 Alternatif:** [İkinci firma adı] — eğer birinci firma tercih edilmezse.

---

### 1. KARŞILAŞTIRMA TABLOSU
Tüm teklifleri yan yana karşılaştıran bir tablo oluştur. Kolonlar:
Firma | Toplam Fiyat (orijinal) | Toplam Fiyat (TRY) | Risk Puanı | Teslimat Süresi | Ödeme Koşulları | Konum | Puan (100 üzerinden)

---

### 2. DETAYLI ANALİZ
Her teklif için aşağıdaki YAPIyı AYNEN kullan. Düz metin YAZMA, madde listesi kullan:

#### [Firma Adı]

**✅ Güçlü Yönler**
- [madde 1]
- [madde 2]
- ...

**⚠️ Zayıf Yönler / Riskler**
- [madde 1]
- [madde 2]
- ...

**💱 Fiyat Rekabetçiliği**
- Kur dönüşümü dahil değerlendirme ve rakiplere göre fiyat konumu.

**🛡️ Güven Durumu**
- Risk puanı, güven skoru ve karar tavsiyesi.

**🚢 Lojistik Risk**
- Bölgesel istikrar, ticaret rotaları, ulaşım değerlendirmesi.

**📈 Emtia Fiyat Trendi**
- İlgili emtia fiyat trendinin bu teklife etkisi.

---

### 3. RİSK DEĞERLENDİRMESİ
- **🌍 Jeopolitik Riskler:** Savaş, yaptırım, ticaret kısıtlamaları
- **💹 Kur Riski:** Kur oynaklığı ve korunma önerileri
- **🔗 Tedarik Zinciri Riskleri:** Tedarikçi güvenilirliği, alternatif kaynaklar
- **🚛 Lojistik/Rota Riskleri:** Taşıma süreleri ve alternatif rotalar

---

### 4. SONUÇ VE ÖNERİ
- **En uygun teklif:** [Firma adı]
- **Neden:** Detaylı gerekçe
- **Dikkat edilmesi gerekenler:** Uyarılar ve öneriler
- **Alternatif:** İkinci en iyi seçenek ve neden

Yanıtını Markdown formatında ver.
"""


async def compare_and_recommend(
    process_info: dict,
    extractions: list[dict],
    intel_data: dict,
    trust_data: list[dict] | None = None,
) -> str:
    """Tüm teklifleri karşılaştır ve AI önerisi oluştur."""
    client = _get_client()

    # Teklifleri metin olarak formatla
    offers_parts = []
    for i, ext in enumerate(extractions, 1):
        if "error" in ext:
            offers_parts.append(f"### Teklif {i}\n⚠️ Veri çıkarma hatası: {ext['error']}")
            continue
        offers_parts.append(f"### Teklif {i}: {ext.get('firma_adi', 'Bilinmeyen')}\n```json\n{json.dumps(ext, ensure_ascii=False, indent=2)}\n```")
    offers_text = "\n\n".join(offers_parts)

    # Güven verilerini formatla
    trust_parts = []
    if trust_data:
        for t in trust_data:
            ts = t.get("trust_score", {})
            trust_parts.append(
                f"- **{t['firma_adi']}**: Risk Puanı={ts.get('risk_puani', '?')}/100, "
                f"Durum={ts.get('finansal_durum', '?')}, "
                f"Tavsiye={ts.get('karar_tavsiyesi', '?')}"
            )
    trust_text = "\n".join(trust_parts) if trust_parts else "Güven verisi mevcut değil."

    # Güncel döviz kurlarını formatla
    rates = intel_data.get("exchange_rates", {}).get("rates", {})
    base = intel_data.get("exchange_rates", {}).get("base", "TRY")
    if rates:
        rates_lines = [f"- 1 {base} = {rate} {cur}" for cur, rate in rates.items()]
        exchange_rates_text = f"Kaynak: Yahoo Finance, Tarih: {intel_data.get('exchange_rates', {}).get('date', '?')}\n" + "\n".join(rates_lines)
    else:
        exchange_rates_text = "Kur verisi alınamadı."

    # İstihbarat verisini formatla (kurları ayrı verdik, burada tekrar etmesin)
    intel_text = json.dumps(intel_data, ensure_ascii=False, indent=2)

    prompt = COMPARISON_PROMPT.format(
        process_name=process_info.get("name", ""),
        budget=process_info.get("budget", "Belirtilmemiş"),
        budget_currency=process_info.get("budget_currency", "TRY"),
        deadline=process_info.get("deadline", "Belirtilmemiş"),
        description=process_info.get("description", ""),
        offers_text=offers_text,
        trust_text=trust_text,
        intel_text=intel_text[:10000],
        exchange_rates_text=exchange_rates_text,
    )

    try:
        response = await client.aio.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=8192,
            ),
        )

        return response.text.strip()

    except Exception as e:
        logger.error(f"AI karşılaştırma hatası: {e}")
        return f"## ⚠️ Analiz Hatası\n\nAI analizi sırasında bir hata oluştu:\n\n`{e}`\n\nLütfen API key'inizi kontrol edin ve tekrar deneyin."
