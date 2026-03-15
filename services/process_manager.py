"""ProcureVision — Süreç Yönetimi (JSON Dosya Tabanlı)

Süreç verilerini JSON dosyaları olarak saklar.
Vercel'de /tmp, lokalde data/ klasörü kullanılır.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import config

# Depolama dizini
_DATA_DIR = Path("/tmp/procurevision_data") if config.IS_VERCEL else (config.BASE_DIR / "data")
_DATA_DIR.mkdir(exist_ok=True)


def _process_path(process_id: str) -> Path:
    """Süreç JSON dosya yolu."""
    return _DATA_DIR / f"{process_id}.json"


def _save(process: dict):
    """Süreci JSON dosyasına kaydet."""
    _process_path(process["id"]).write_text(
        json.dumps(process, ensure_ascii=False, default=str), encoding="utf-8"
    )


def _load(process_id: str) -> Optional[dict]:
    """Süreç JSON dosyasından oku."""
    path = _process_path(process_id)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def create_process(
    name: str,
    deadline: str = "",
    budget: float = 0,
    budget_currency: str = "TRY",
    description: str = ""
) -> dict:
    """Yeni bir satın alma süreci oluştur."""
    process_id = str(uuid.uuid4())[:8]
    process = {
        "id": process_id,
        "name": name,
        "deadline": deadline,
        "budget": budget,
        "budget_currency": budget_currency,
        "description": description,
        "status": "draft",  # draft → analyzing → completed
        "created_at": datetime.now().isoformat(),
        "files": [],           # Yüklenen dosya bilgileri
        "extractions": [],     # AI çıkarma sonuçları (her dosya için)
        "comparison": "",      # AI karşılaştırma/öneri raporu (markdown)
        "intel_data": None,    # Piyasa istihbaratı snapshot
        "trust_data": None,    # Firma güven analizi sonuçları
    }
    _save(process)
    return process


def get_process(process_id: str) -> Optional[dict]:
    """Süreç detaylarını getir."""
    return _load(process_id)


def list_processes() -> list[dict]:
    """Tüm süreçleri listele (özet bilgilerle)."""
    result = []
    for path in _DATA_DIR.glob("*.json"):
        try:
            p = json.loads(path.read_text(encoding="utf-8"))
            result.append({
                "id": p["id"],
                "name": p["name"],
                "status": p["status"],
                "deadline": p["deadline"],
                "budget": p["budget"],
                "budget_currency": p["budget_currency"],
                "file_count": len(p["files"]),
                "created_at": p["created_at"],
            })
        except (json.JSONDecodeError, KeyError, OSError):
            continue
    # En yeni ilk sırada
    result.sort(key=lambda x: x["created_at"], reverse=True)
    return result


def update_process(process_id: str, **kwargs) -> Optional[dict]:
    """Süreç bilgilerini güncelle."""
    process = _load(process_id)
    if not process:
        return None

    for key, value in kwargs.items():
        if key in process:
            process[key] = value

    _save(process)
    return process


def add_file_to_process(
    process_id: str,
    filename: str,
    filepath: str,
    content_text: str,
    char_count: int
) -> Optional[dict]:
    """Sürece dosya bilgisi ekle."""
    process = _load(process_id)
    if not process:
        return None

    file_info = {
        "id": str(uuid.uuid4())[:8],
        "filename": filename,
        "filepath": filepath,
        "content_preview": content_text[:200] + "..." if len(content_text) > 200 else content_text,
        "full_content": content_text,
        "char_count": char_count,
        "uploaded_at": datetime.now().isoformat(),
    }

    process["files"].append(file_info)
    _save(process)
    return file_info


def delete_file_from_process(process_id: str, file_id: str) -> bool:
    """Süreçten dosya sil."""
    process = _load(process_id)
    if not process:
        return False

    initial_count = len(process["files"])
    process["files"] = [f for f in process["files"] if f["id"] != file_id]
    if len(process["files"]) < initial_count:
        _save(process)
        return True
    return False


def delete_process(process_id: str) -> bool:
    """Süreci sil."""
    path = _process_path(process_id)
    if path.exists():
        path.unlink()
        return True
    return False
