"""ProcureVision MVP — FastAPI Ana Uygulama"""

import logging
import uuid
from pathlib import Path

from fastapi import FastAPI, Request, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

import config
from services import (
    process_manager,
    file_parser,
    ai_analyzer,
    intel_service,
    trust_service,
    whatif_service,
)

# ─── Logging ────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# ─── FastAPI App ────────────────────────────────────────────────
app = FastAPI(
    title="ProcureVision",
    description="Satın alma teklif analizi ve karşılaştırma platformu",
    version="0.1.0",
)

# Static dosyalar & template'ler
app.mount(
    "/static", StaticFiles(directory=str(config.BASE_DIR / "static")), name="static"
)
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))


def _format_number(value, decimals: int = 2) -> str:
    """Şablonlarda sayıları güvenle biçimlendir (sayı değilse olduğu gibi göster)."""
    if isinstance(value, bool) or value is None:
        return "-"
    if isinstance(value, (int, float)):
        # Türkçe biçim: 1.234.567,89
        return (
            f"{value:,.{decimals}f}".replace(",", "\x00").replace(".", ",").replace("\x00", ".")
        )
    return str(value)


def _to_float(value) -> float:
    """Şablon karşılaştırmaları için güvenli float dönüşümü."""
    try:
        return float(value)
    except Exception:  # None, metin, Jinja Undefined vb.
        return 0.0


def _icon(name: str, size: int = 18, cls: str = "") -> Markup:
    """templates/_icons.html içindeki SVG sprite'tan bir ikon üret."""
    return Markup(
        f'<svg class="icon {escape(cls)}" width="{int(size)}" height="{int(size)}" '
        f'aria-hidden="true"><use href="#i-{escape(name)}"/></svg>'
    )


templates.env.filters["num"] = _format_number
templates.env.filters["to_float"] = _to_float
templates.env.globals["icon"] = _icon


def _safe_filename(filename: str | None) -> str:
    """Yüklenen dosya adından dizin bileşenlerini temizle."""
    name = Path((filename or "").replace("\\", "/")).name.strip()
    return name or "dosya"


def _get_process_or_raise(process_id: str) -> dict:
    """Süreci güvenli şekilde getir; depolama kaynaklı durumlarda anlamlı hata ver."""
    process = process_manager.get_process(process_id)
    if process:
        return process

    diagnostics = process_manager.get_storage_diagnostics()
    if diagnostics["is_vercel"] and not diagnostics["is_persistent"]:
        raise HTTPException(
            status_code=503,
            detail=(
                "Vercel ortaminda kalici depolama bulunamadi. "
                "SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY ayarlayin "
                "(alternatif: UPSTASH_REDIS_REST_URL ve UPSTASH_REDIS_REST_TOKEN)."
            ),
        )

    raise HTTPException(status_code=404, detail="Süreç bulunamadı")


# ─── Sayfa Route'ları ───────────────────────────────────────────


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Ana sayfa — süreç listesi."""
    processes = process_manager.list_processes()
    stats = {
        "total": len(processes),
        "completed": sum(1 for p in processes if p["status"] == "completed"),
        "in_progress": sum(1 for p in processes if p["status"] in ("draft", "analyzing")),
        "files": sum(p["file_count"] for p in processes),
    }
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "processes": processes,
            "stats": stats,
        },
    )


@app.get("/process/new", response_class=HTMLResponse)
async def new_process_page(request: Request):
    """Yeni süreç oluşturma formu."""
    return templates.TemplateResponse(
        "new_process.html",
        {
            "request": request,
        },
    )


@app.post("/process/new")
async def create_process(
    request: Request,
    name: str = Form(...),
    deadline: str = Form(""),
    budget: float = Form(0),
    budget_currency: str = Form("TRY"),
    description: str = Form(""),
):
    """Yeni süreç oluştur."""
    if budget_currency not in config.SUPPORTED_CURRENCIES:
        raise HTTPException(status_code=400, detail="Desteklenmeyen para birimi")
    if budget < 0:
        raise HTTPException(status_code=400, detail="Bütçe negatif olamaz")

    diagnostics = process_manager.get_storage_diagnostics()
    if diagnostics["is_vercel"] and not diagnostics["is_persistent"]:
        raise HTTPException(
            status_code=503,
            detail=(
                "Vercel ortaminda kalici depolama gerekli. "
                "SUPABASE_URL ve SUPABASE_SERVICE_ROLE_KEY ayarlayin "
                "(alternatif: UPSTASH_REDIS_REST_URL ve UPSTASH_REDIS_REST_TOKEN)."
            ),
        )

    process = process_manager.create_process(
        name=name.strip() or "Adsız Süreç",
        deadline=deadline,
        budget=budget,
        budget_currency=budget_currency,
        description=description,
    )
    return RedirectResponse(url=f"/process/{process['id']}", status_code=303)


@app.get("/process/{process_id}", response_class=HTMLResponse)
async def process_detail(request: Request, process_id: str):
    """Süreç detay sayfası."""
    process = _get_process_or_raise(process_id)

    return templates.TemplateResponse(
        "process.html",
        {
            "request": request,
            "process": process,
        },
    )


# ─── API Endpoint'leri ──────────────────────────────────────────


@app.post("/api/upload/{process_id}")
async def upload_files(process_id: str, files: list[UploadFile] = File(...)):
    """Sürece dosya yükle."""
    process = _get_process_or_raise(process_id)

    uploaded = []
    errors = []

    for file in files:
        filename = _safe_filename(file.filename)

        # Uzantı kontrolü
        ext = Path(filename).suffix.lower()
        if ext not in config.ALLOWED_EXTENSIONS:
            hint = ""
            if ext in (".xls", ".doc"):
                hint = f" — lütfen {'.xlsx' if ext == '.xls' else '.docx'} olarak kaydedin"
            errors.append(f"{filename}: Desteklenmeyen format ({ext or 'uzantısız'}){hint}")
            continue

        save_path = None
        try:
            # Dosyayı oku
            content_bytes = await file.read()

            # Boyut kontrolü
            if len(content_bytes) > config.MAX_FILE_SIZE_MB * 1024 * 1024:
                errors.append(
                    f"{filename}: Dosya çok büyük (max {config.MAX_FILE_SIZE_MB}MB)"
                )
                continue

            # Dosyayı kaydet (aynı ada sahip dosyalar birbirini ezmesin)
            save_path = (
                config.UPLOAD_FOLDER / f"{process_id}_{uuid.uuid4().hex[:6]}_{filename}"
            )
            save_path.write_bytes(content_bytes)

            # Dosyayı ayrıştır
            parsed = file_parser.parse_file(save_path)

            # Sürece ekle
            file_info = process_manager.add_file_to_process(
                process_id=process_id,
                filename=filename,
                filepath=str(save_path),
                content_text=parsed["content"],
                char_count=parsed["char_count"],
            )

            uploaded.append(
                {
                    "id": file_info["id"],
                    "filename": filename,
                    "char_count": parsed["char_count"],
                }
            )
            logger.info(f"Dosya yüklendi: {filename} ({parsed['char_count']} karakter)")

        except Exception as e:
            logger.error(f"Dosya yükleme hatası ({filename}): {e}")
            errors.append(f"{filename}: Dosya okunamadı ({e})")
            if save_path is not None:
                save_path.unlink(missing_ok=True)

    updated = process_manager.get_process(process_id) or process
    return JSONResponse(
        {
            "uploaded": uploaded,
            "errors": errors,
            "total_files": len(updated["files"]),
        }
    )


@app.delete("/api/file/{process_id}/{file_id}")
async def delete_file(process_id: str, file_id: str):
    """Süreçten dosya sil."""
    success = process_manager.delete_file_from_process(process_id, file_id)
    if not success:
        raise HTTPException(status_code=404, detail="Dosya bulunamadı")
    return {"success": True}


@app.post("/api/analyze/{process_id}")
async def analyze_process(process_id: str):
    """AI analizi başlat — veri çıkarma + karşılaştırma + öneri."""
    process = _get_process_or_raise(process_id)

    if not process["files"]:
        raise HTTPException(status_code=400, detail="Henüz dosya yüklenmemiş")

    # Durumu güncelle
    process_manager.update_process(process_id, status="analyzing")

    try:
        # ─── Aşama 1: Her dosyadan veri çıkar ───
        extractions = []
        for f in process["files"]:
            logger.info(f"Veri çıkarılıyor: {f['filename']}")
            extraction = await ai_analyzer.extract_offer_data(
                filename=f["filename"],
                content=f["full_content"],
            )
            extractions.append(extraction)

        process_manager.update_process(process_id, extractions=extractions)

        # ─── Piyasa istihbaratı topla ───
        logger.info("Piyasa istihbaratı toplanıyor...")

        # Tedarikçi ülkelerini çıkar
        supplier_countries = []
        for ext in extractions:
            if isinstance(ext, dict) and isinstance(ext.get("konum"), str):
                supplier_countries.append(ext["konum"])

        intel_data = await intel_service.gather_intel(
            supplier_countries=supplier_countries,
            currency_base=process.get("budget_currency", "TRY"),
        )
        process_manager.update_process(process_id, intel_data=intel_data)

        # ─── Güven analizi (Tavily + Gemini skorlama) ───
        logger.info("Firma güven analizi başlatılıyor...")
        trust_results = await trust_service.run_trust_analysis(extractions)
        process_manager.update_process(process_id, trust_data=trust_results)

        # ─── Aşama 2: Karşılaştır & öner ───
        logger.info("AI karşılaştırma ve öneri oluşturuluyor...")
        recommendation = await ai_analyzer.compare_and_recommend(
            process_info=process,
            extractions=extractions,
            intel_data=intel_data,
            trust_data=trust_results,
        )
        process_manager.update_process(
            process_id, comparison=recommendation, status="completed"
        )

        return JSONResponse(
            {
                "status": "completed",
                "extraction_count": len(extractions),
                "has_intel": bool(intel_data.get("exchange_rates", {}).get("rates")),
                "has_trust_data": bool(trust_results),
            }
        )

    except Exception as e:
        logger.error(f"Analiz hatası: {e}")
        process_manager.update_process(process_id, status="error")
        if isinstance(e, ValueError):
            # Yapılandırma hataları (ör. eksik API key) kullanıcıya olduğu gibi gösterilir
            raise HTTPException(status_code=400, detail=str(e))
        raise HTTPException(status_code=500, detail=f"Analiz sırasında hata oluştu: {e}")


@app.get("/api/status/{process_id}")
async def get_status(process_id: str):
    """Süreç durumunu sorgula."""
    process = _get_process_or_raise(process_id)

    return JSONResponse(
        {
            "status": process["status"],
            "file_count": len(process["files"]),
            "extraction_count": len(process["extractions"]),
            "has_comparison": bool(process["comparison"]),
        }
    )


@app.get("/api/result/{process_id}")
async def get_result(process_id: str):
    """Analiz sonucunu getir."""
    process = _get_process_or_raise(process_id)

    return JSONResponse(
        {
            "status": process["status"],
            "extractions": process["extractions"],
            "comparison": process["comparison"],
            "intel_data": process["intel_data"],
            "trust_data": process.get("trust_data"),
        }
    )


@app.delete("/api/process/{process_id}")
async def delete_process(process_id: str):
    """Süreci sil."""
    success = process_manager.delete_process(process_id)
    if not success:
        raise HTTPException(status_code=404, detail="Süreç bulunamadı")
    return {"success": True}


# ─── What-If Simülatörü Endpoint'leri ────────────────────────────


async def _json_body(request: Request) -> dict:
    """İstek gövdesini JSON olarak oku; bozuksa 400 döndür."""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Geçersiz JSON gövdesi")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Geçersiz JSON gövdesi")
    return body


def _try_per_unit(intel: dict, currency: str) -> float | None:
    """İstihbarat verisinden '1 {currency} = ? TRY' değerini hesapla.

    Kurlar `base` para birimine göre tutulur (ör. base=TRY ise rates["USD"] = 1 TRY'nin
    USD karşılığıdır), bu yüzden doğrudan kullanmak yerine dönüştürmek gerekir.
    """
    fx = intel.get("exchange_rates") or {}
    base = fx.get("base", "TRY")
    rates = fx.get("rates") or {}

    def rate(cur: str) -> float | None:
        value = rates.get(cur)
        return float(value) if isinstance(value, (int, float)) and value > 0 else None

    if base == "TRY":
        r = rate(currency)
        return 1 / r if r else None
    if base == currency:
        return rate("TRY")
    # Çapraz kur: 1 base = r_try TRY, 1 base = r_cur currency
    r_try, r_cur = rate("TRY"), rate(currency)
    return r_try / r_cur if r_try and r_cur else None


@app.post("/api/whatif/{process_id}/currency")
async def whatif_currency(process_id: str, request: Request):
    """Kur değişimi senaryosu simüle et."""
    process = _get_process_or_raise(process_id)

    if not process["extractions"]:
        raise HTTPException(status_code=400, detail="Önce analiz yapılmalı")

    body = await _json_body(request)
    currency = str(body.get("senaryo_currency", "USD")).upper()
    try:
        senaryo_rate = float(body.get("senaryo_rate", 0))
    except (TypeError, ValueError):
        senaryo_rate = 0

    if currency not in ("USD", "EUR", "GBP", "CHF"):
        raise HTTPException(status_code=400, detail="Desteklenmeyen para birimi")
    if senaryo_rate <= 0:
        raise HTTPException(status_code=400, detail="Geçerli bir kur değeri giriniz")

    # Mevcut kur: 1 {currency} kaç TRY?
    mevcut_kur = _try_per_unit(process.get("intel_data") or {}, currency)
    if mevcut_kur is None:
        fresh = await intel_service.get_exchange_rates("TRY")
        mevcut_kur = _try_per_unit({"exchange_rates": fresh}, currency)

    if not mevcut_kur:
        raise HTTPException(
            status_code=400, detail=f"{currency}/TRY için mevcut kur verisi bulunamadı"
        )

    try:
        result = await whatif_service.simulate_currency_change(
            extractions=process["extractions"],
            currency=currency,
            mevcut_kur=round(mevcut_kur, 4),
            senaryo_kur=senaryo_rate,
        )
        return JSONResponse(result)

    except Exception as e:
        logger.error(f"What-If kur simülasyon hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/whatif/{process_id}/logistics")
async def whatif_logistics(process_id: str, request: Request):
    """Lojistik risk senaryosu simüle et."""
    process = _get_process_or_raise(process_id)

    if not process["extractions"]:
        raise HTTPException(status_code=400, detail="Önce analiz yapılmalı")

    body = await _json_body(request)
    senaryo_aciklama = str(body.get("senaryo_aciklama") or "").strip()[:1000]

    if not senaryo_aciklama:
        raise HTTPException(status_code=400, detail="Senaryo açıklaması giriniz")

    try:
        result = await whatif_service.simulate_logistics_risk(
            extractions=process["extractions"],
            senaryo_aciklama=senaryo_aciklama,
        )
        return JSONResponse(result)

    except Exception as e:
        logger.error(f"What-If lojistik simülasyon hatası: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Uvicorn Başlatma ───────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
