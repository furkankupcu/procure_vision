"""ProcureVision — Süreç Yönetimi (In-Memory)

MVP için bellekte süreç (ihale) verisi tutar.
Uygulama kapanınca veriler silinir.
"""

import uuid
from datetime import datetime
from typing import Optional


# In-memory store
_processes: dict[str, dict] = {}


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
    _processes[process_id] = process
    return process


def get_process(process_id: str) -> Optional[dict]:
    """Süreç detaylarını getir."""
    return _processes.get(process_id)


def list_processes() -> list[dict]:
    """Tüm süreçleri listele (özet bilgilerle)."""
    result = []
    for p in _processes.values():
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
    # En yeni ilk sırada
    result.sort(key=lambda x: x["created_at"], reverse=True)
    return result


def update_process(process_id: str, **kwargs) -> Optional[dict]:
    """Süreç bilgilerini güncelle."""
    process = _processes.get(process_id)
    if not process:
        return None

    for key, value in kwargs.items():
        if key in process:
            process[key] = value

    return process


def add_file_to_process(
    process_id: str,
    filename: str,
    filepath: str,
    content_text: str,
    char_count: int
) -> Optional[dict]:
    """Sürece dosya bilgisi ekle."""
    process = _processes.get(process_id)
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
    return file_info


def delete_file_from_process(process_id: str, file_id: str) -> bool:
    """Süreçten dosya sil."""
    process = _processes.get(process_id)
    if not process:
        return False

    initial_count = len(process["files"])
    process["files"] = [f for f in process["files"] if f["id"] != file_id]
    return len(process["files"]) < initial_count


def delete_process(process_id: str) -> bool:
    """Süreci sil."""
    if process_id in _processes:
        del _processes[process_id]
        return True
    return False
