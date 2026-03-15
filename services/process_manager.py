"""ProcureVision — Süreç Yönetimi

Depolama stratejisi:
  1. Upstash Redis varsa → Redis (Vercel'de kalıcı)
  2. Yoksa → JSON dosyaları (lokal geliştirme)
"""

import json
import uuid
import logging
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from typing import Optional

import config

logger = logging.getLogger(__name__)

# ─── Redis Helper (Upstash REST API — ek paket gerektirmez) ───

_REDIS_URL = config.UPSTASH_REDIS_REST_URL
_REDIS_TOKEN = config.UPSTASH_REDIS_REST_TOKEN
_USE_REDIS = bool(_REDIS_URL and _REDIS_TOKEN)


def _redis_cmd(*args):
    """Upstash REST API üzerinden Redis komutu çalıştır."""
    req = urllib.request.Request(
        _REDIS_URL,
        data=json.dumps(list(args)).encode(),
        headers={
            "Authorization": f"Bearer {_REDIS_TOKEN}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read())["result"]


# ─── JSON Dosya Fallback (lokal geliştirme) ───

_DATA_DIR = Path("/tmp/procurevision_data") if config.IS_VERCEL else (config.BASE_DIR / "data")
_DATA_DIR.mkdir(exist_ok=True)


def _json_path(process_id: str) -> Path:
    return _DATA_DIR / f"{process_id}.json"


# ─── CRUD (Redis öncelikli, JSON fallback) ───

def _save(process: dict):
    """Süreci kaydet."""
    data = json.dumps(process, ensure_ascii=False, default=str)
    if _USE_REDIS:
        try:
            _redis_cmd("SET", f"process:{process['id']}", data)
            return
        except Exception as e:
            logger.warning(f"Redis SET hatası, JSON fallback: {e}")
    _json_path(process["id"]).write_text(data, encoding="utf-8")


def _load(process_id: str) -> Optional[dict]:
    """Süreci yükle."""
    if _USE_REDIS:
        try:
            result = _redis_cmd("GET", f"process:{process_id}")
            if result:
                return json.loads(result)
            return None
        except Exception as e:
            logger.warning(f"Redis GET hatası, JSON fallback: {e}")

    path = _json_path(process_id)
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    return None


def _delete_store(process_id: str) -> bool:
    """Süreç verisini sil."""
    deleted = False
    if _USE_REDIS:
        try:
            result = _redis_cmd("DEL", f"process:{process_id}")
            deleted = result and int(result) > 0
        except Exception as e:
            logger.warning(f"Redis DEL hatası: {e}")

    path = _json_path(process_id)
    if path.exists():
        path.unlink()
        deleted = True
    return deleted


def _list_all() -> list[dict]:
    """Tüm süreçleri yükle."""
    processes = []

    if _USE_REDIS:
        try:
            keys = _redis_cmd("KEYS", "process:*")
            if keys:
                for key in keys:
                    try:
                        data = _redis_cmd("GET", key)
                        if data:
                            processes.append(json.loads(data))
                    except Exception:
                        continue
            return processes
        except Exception as e:
            logger.warning(f"Redis KEYS hatası, JSON fallback: {e}")

    for path in _DATA_DIR.glob("*.json"):
        try:
            processes.append(json.loads(path.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, KeyError, OSError):
            continue
    return processes


# ─── Public API ───────────────────────────────────────────────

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
        "status": "draft",
        "created_at": datetime.now().isoformat(),
        "files": [],
        "extractions": [],
        "comparison": "",
        "intel_data": None,
        "trust_data": None,
    }
    _save(process)
    return process


def get_process(process_id: str) -> Optional[dict]:
    """Süreç detaylarını getir."""
    return _load(process_id)


def list_processes() -> list[dict]:
    """Tüm süreçleri listele (özet bilgilerle)."""
    result = []
    for p in _list_all():
        try:
            result.append({
                "id": p["id"],
                "name": p["name"],
                "status": p["status"],
                "deadline": p["deadline"],
                "budget": p["budget"],
                "budget_currency": p["budget_currency"],
                "file_count": len(p.get("files", [])),
                "created_at": p["created_at"],
            })
        except KeyError:
            continue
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
    return _delete_store(process_id)
