"""ProcureVision — What-If (Ya Olursa) Simülatörü

Teklifleri gelecekteki risk senaryolarına göre simüle eder:
  - Kur Değişimi: "Dolar X TL olursa hangi teklif avantajlı?"
  - Lojistik Risk: "Lojistik koridoru kapanırsa hangi tedarikçi etkilenir?"
  - Gemini AI:    Senaryo bazlı analiz ve yeniden sıralama
"""

import json
import logging

from services import gemini

logger = logging.getLogger(__name__)


# ─── Kur Değişimi Senaryosu ──────────────────────────────────────

CURRENCY_SCENARIO_PROMPT = """Sen bir satın alma ve finans uzmanısın. Aşağıdaki teklifleri,
verilen kur senaryosuna göre yeniden değerlendir.

## Senaryo
**{senaryo_aciklama}**

Mevcut kur:
- 1 {currency} = {mevcut_kur} TRY

Senaryo kuru:
- 1 {currency} = {senaryo_kur} TRY

## Teklifler
{teklifler_text}

---

Aşağıdaki JSON yapısını doldur:

```json
{{
  "senaryo_ozeti": "Senaryonun kısa açıklaması",
  "etki_analizi": [
    {{
      "firma_adi": "Firma A",
      "mevcut_fiyat_try": 100000,
      "senaryo_fiyat_try": 120000,
      "degisim_yuzde": 20.0,
      "etki_seviyesi": "Düşük | Orta | Yüksek | Kritik",
      "aciklama": "Bu firma için senaryonun etkisi..."
    }}
  ],
  "yeni_siralama": ["En avantajlı firma", "İkinci", "..."],
  "tavsiye": "Genel değerlendirme ve tavsiye...",
  "risk_uyarilari": ["Uyarı 1", "Uyarı 2"]
}}
```

SADECE JSON döndür, başka hiçbir şey yazma.
"""


async def simulate_currency_change(
    extractions: list[dict],
    currency: str,
    mevcut_kur: float,
    senaryo_kur: float,
) -> dict:
    """Tek bir para birimi için kur değişimi senaryosu simüle et."""
    gemini.get_client()

    teklifler_parts = []
    for i, ext in enumerate(extractions, 1):
        if not isinstance(ext, dict) or "error" in ext:
            continue
        teklifler_parts.append(
            f"### Teklif {i}: {ext.get('firma_adi') or 'Bilinmeyen'}\n"
            f"- Toplam Fiyat: {ext.get('toplam_fiyat', 'N/A')} {ext.get('para_birimi', '')}\n"
            f"- Konum: {ext.get('konum', 'N/A')}\n"
            f"- Teslimat: {ext.get('teslimat_suresi', 'N/A')}\n"
        )

    senaryo_aciklama = (
        f"{currency}/TRY kuru {mevcut_kur:.2f}'den {senaryo_kur:.2f}'ye değişirse"
    )

    prompt = CURRENCY_SCENARIO_PROMPT.format(
        senaryo_aciklama=senaryo_aciklama,
        currency=currency,
        mevcut_kur=mevcut_kur,
        senaryo_kur=senaryo_kur,
        teklifler_text="\n".join(teklifler_parts),
    )

    return await _run_gemini_scenario(prompt, "kur_degisimi")


# ─── Lojistik Risk Senaryosu ────────────────────────────────────

LOGISTICS_SCENARIO_PROMPT = """Sen bir lojistik ve tedarik zinciri uzmanısın. Aşağıdaki teklifleri,
verilen lojistik risk senaryosuna göre yeniden değerlendir.

## Senaryo
**{senaryo_aciklama}**

## Teklifler
{teklifler_text}

---

Her tedarikçiyi konumuna, teslimat rotasına ve lojistik bağımlılığına göre değerlendir.

Aşağıdaki JSON yapısını doldur:

```json
{{
  "senaryo_ozeti": "Senaryonun kısa açıklaması",
  "etki_analizi": [
    {{
      "firma_adi": "Firma A",
      "konum": "Ülke/Şehir",
      "etkilenen_rota": "Etkilenen lojistik rotası",
      "alternatif_rota": "Varsa alternatif rota önerisi",
      "ek_maliyet_tahmini": "Tahmini ek maliyet yüzdesi",
      "ek_sure_tahmini": "Tahmini ek teslimat süresi",
      "etki_seviyesi": "Düşük | Orta | Yüksek | Kritik",
      "aciklama": "Bu firma için senaryonun etkisi..."
    }}
  ],
  "yeni_siralama": ["En az etkilenen firma", "İkinci", "..."],
  "tavsiye": "Genel değerlendirme ve tavsiye...",
  "risk_uyarilari": ["Uyarı 1", "Uyarı 2"]
}}
```

SADECE JSON döndür, başka hiçbir şey yazma.
"""


async def simulate_logistics_risk(
    extractions: list[dict],
    senaryo_aciklama: str,
) -> dict:
    """Lojistik risk senaryosu simüle et.

    Args:
        extractions: AI tarafından çıkarılmış teklif verileri
        senaryo_aciklama: Lojistik risk senaryo açıklaması
            Örn: "Süveyş Kanalı kapanırsa", "Türkiye-AB sınır kapıları kapatılırsa"

    Returns:
        Senaryo analiz sonucu
    """
    gemini.get_client()

    teklifler_parts = []
    for i, ext in enumerate(extractions, 1):
        if not isinstance(ext, dict) or "error" in ext:
            continue
        teklifler_parts.append(
            f"### Teklif {i}: {ext.get('firma_adi') or 'Bilinmeyen'}\n"
            f"- Toplam Fiyat: {ext.get('toplam_fiyat', 'N/A')} {ext.get('para_birimi', '')}\n"
            f"- Konum: {ext.get('konum', 'N/A')}\n"
            f"- Teslimat: {ext.get('teslimat_suresi', 'N/A')}\n"
            f"- Teslimat Yeri: {ext.get('teslimat_yeri', 'N/A')}\n"
        )

    prompt = LOGISTICS_SCENARIO_PROMPT.format(
        senaryo_aciklama=senaryo_aciklama,
        teklifler_text="\n".join(teklifler_parts),
    )

    return await _run_gemini_scenario(prompt, "lojistik_risk")


# ─── Ortak Gemini çağrısı ───────────────────────────────────────

async def _run_gemini_scenario(prompt: str, senaryo_tipi: str) -> dict:
    """Gemini'ye senaryo prompt'u gönder ve JSON sonuç al."""
    try:
        raw = await gemini.generate_text(prompt, temperature=0.3, max_output_tokens=4096)
        result = gemini.parse_json_response(raw)
        if not isinstance(result, dict):
            raise json.JSONDecodeError("JSON nesnesi bekleniyordu", raw, 0)
        result["senaryo_tipi"] = senaryo_tipi
        return result

    except json.JSONDecodeError as e:
        logger.error(f"What-If JSON parse hatası ({senaryo_tipi}): {e}")
        return {
            "senaryo_tipi": senaryo_tipi,
            "senaryo_ozeti": "Analiz sırasında hata oluştu",
            "etki_analizi": [],
            "yeni_siralama": [],
            "tavsiye": f"Simülasyon sırasında veri ayrıştırma hatası oluştu: {e}",
            "risk_uyarilari": [],
        }
    except Exception as e:
        logger.error(f"What-If analiz hatası ({senaryo_tipi}): {e}")
        return {
            "senaryo_tipi": senaryo_tipi,
            "senaryo_ozeti": "Analiz sırasında hata oluştu",
            "etki_analizi": [],
            "yeni_siralama": [],
            "tavsiye": f"Simülasyon sırasında bir hata oluştu: {e}",
            "risk_uyarilari": [],
        }
