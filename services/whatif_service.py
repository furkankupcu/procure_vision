"""ProcureVision — What-If (Ya Olursa) Simülatörü

Teklifleri gelecekteki risk senaryolarına göre simüle eder:
  - Kur Değişimi: "Dolar X TL olursa hangi teklif avantajlı?"
  - Lojistik Risk: "Lojistik koridoru kapanırsa hangi tedarikçi etkilenir?"
  - Gemini AI:    Senaryo bazlı analiz ve yeniden sıralama
"""

import json
import logging

from google import genai
from google.genai import types

import config

logger = logging.getLogger(__name__)


def _get_client() -> genai.Client:
    """Gemini client oluştur."""
    if not config.GEMINI_API_KEY or config.GEMINI_API_KEY.startswith("your_"):
        raise ValueError(
            "GEMINI_API_KEY yapılandırılmamış. "
            ".env dosyasına geçerli bir API key ekleyin."
        )
    return genai.Client(api_key=config.GEMINI_API_KEY)


# ─── Kur Değişimi Senaryosu ──────────────────────────────────────

CURRENCY_SCENARIO_PROMPT = """Sen bir satın alma ve finans uzmanısın. Aşağıdaki teklifleri,
verilen kur senaryosuna göre yeniden değerlendir.

## Senaryo
**{senaryo_aciklama}**

Mevcut kurlar:
- 1 USD = {mevcut_usd_try} TRY
- 1 EUR = {mevcut_eur_try} TRY

Senaryo kurları:
- 1 USD = {senaryo_usd_try} TRY
- 1 EUR = {senaryo_eur_try} TRY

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
    mevcut_usd_try: float,
    mevcut_eur_try: float,
    senaryo_usd_try: float,
    senaryo_eur_try: float,
) -> dict:
    """Kur değişimi senaryosu simüle et.

    Args:
        extractions: AI tarafından çıkarılmış teklif verileri
        mevcut_usd_try: Mevcut USD/TRY kuru
        mevcut_eur_try: Mevcut EUR/TRY kuru
        senaryo_usd_try: Senaryo USD/TRY kuru
        senaryo_eur_try: Senaryo EUR/TRY kuru

    Returns:
        Senaryo analiz sonucu
    """
    client = _get_client()

    teklifler_parts = []
    for i, ext in enumerate(extractions, 1):
        if not isinstance(ext, dict) or "error" in ext:
            continue
        teklifler_parts.append(
            f"### Teklif {i}: {ext.get('firma_adi', 'Bilinmeyen')}\n"
            f"- Toplam Fiyat: {ext.get('toplam_fiyat', 'N/A')} {ext.get('para_birimi', '')}\n"
            f"- Konum: {ext.get('konum', 'N/A')}\n"
            f"- Teslimat: {ext.get('teslimat_suresi', 'N/A')}\n"
        )

    senaryo_aciklama = (
        f"USD/TRY kuru {mevcut_usd_try:.2f}'den {senaryo_usd_try:.2f}'ye, "
        f"EUR/TRY kuru {mevcut_eur_try:.2f}'den {senaryo_eur_try:.2f}'ye değişirse"
    )

    prompt = CURRENCY_SCENARIO_PROMPT.format(
        senaryo_aciklama=senaryo_aciklama,
        mevcut_usd_try=mevcut_usd_try,
        mevcut_eur_try=mevcut_eur_try,
        senaryo_usd_try=senaryo_usd_try,
        senaryo_eur_try=senaryo_eur_try,
        teklifler_text="\n".join(teklifler_parts),
    )

    return await _run_gemini_scenario(client, prompt, "kur_degisimi")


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
    client = _get_client()

    teklifler_parts = []
    for i, ext in enumerate(extractions, 1):
        if not isinstance(ext, dict) or "error" in ext:
            continue
        teklifler_parts.append(
            f"### Teklif {i}: {ext.get('firma_adi', 'Bilinmeyen')}\n"
            f"- Toplam Fiyat: {ext.get('toplam_fiyat', 'N/A')} {ext.get('para_birimi', '')}\n"
            f"- Konum: {ext.get('konum', 'N/A')}\n"
            f"- Teslimat: {ext.get('teslimat_suresi', 'N/A')}\n"
            f"- Teslimat Yeri: {ext.get('teslimat_yeri', 'N/A')}\n"
        )

    prompt = LOGISTICS_SCENARIO_PROMPT.format(
        senaryo_aciklama=senaryo_aciklama,
        teklifler_text="\n".join(teklifler_parts),
    )

    return await _run_gemini_scenario(client, prompt, "lojistik_risk")


# ─── Ortak Gemini çağrısı ───────────────────────────────────────

async def _run_gemini_scenario(client: genai.Client, prompt: str, senaryo_tipi: str) -> dict:
    """Gemini'ye senaryo prompt'u gönder ve JSON sonuç al."""
    try:
        response = await client.aio.models.generate_content(
            model=config.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=4096,
            ),
        )

        raw = response.text.strip()

        if "```json" in raw:
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif "```" in raw:
            raw = raw.split("```")[1].split("```")[0].strip()

        result = json.loads(raw)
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
