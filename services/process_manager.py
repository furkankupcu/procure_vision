"""ProcureVision — Süreç Yönetimi

Depolama stratejisi:
    1. Supabase varsa → Supabase (Vercel'de kalıcı)
    2. Supabase yoksa ve Upstash Redis varsa → Redis (Vercel'de kalıcı)
    3. Hiçbiri yoksa → JSON dosyaları (lokal geliştirme)
"""

import json
import re
import uuid
import logging
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime
from pathlib import Path
from typing import Optional

import config

logger = logging.getLogger(__name__)

# ─── Supabase Helper (REST API — ek paket gerektirmez) ───

_SUPABASE_URL = config.SUPABASE_URL.rstrip("/") if config.SUPABASE_URL else ""
_SUPABASE_KEY = config.SUPABASE_SERVICE_ROLE_KEY
_SUPABASE_TABLE = config.SUPABASE_TABLE or "processes"
_USE_SUPABASE = bool(_SUPABASE_URL and _SUPABASE_KEY)


def _supabase_request(
    method: str,
    path: str,
    query: Optional[dict[str, str]] = None,
    payload: Optional[object] = None,
    extra_headers: Optional[dict[str, str]] = None,
):
    """Supabase REST API isteği gönder."""
    if not _USE_SUPABASE:
        raise RuntimeError("Supabase yapılandırılmamış")

    base = f"{_SUPABASE_URL}/rest/v1/{path.lstrip('/')}"
    if query:
        qs = urllib.parse.urlencode(query)
        url = f"{base}?{qs}"
    else:
        url = base

    headers = {
        "apikey": _SUPABASE_KEY,
        "Authorization": f"Bearer {_SUPABASE_KEY}",
        "Content-Type": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)

    data = None
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False, default=str).encode("utf-8")

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        if not raw:
            return None
        return json.loads(raw)


# ─── Redis Helper (Upstash REST API — ek paket gerektirmez) ───

_REDIS_URL = config.UPSTASH_REDIS_REST_URL
_REDIS_TOKEN = config.UPSTASH_REDIS_REST_TOKEN
_USE_REDIS = bool(_REDIS_URL and _REDIS_TOKEN)


def get_storage_diagnostics() -> dict:
    """Aktif depolama backend bilgisini döndür."""
    if _USE_SUPABASE:
        backend = "supabase"
    elif _USE_REDIS:
        backend = "redis"
    else:
        backend = "json"
    return {
        "backend": backend,
        "is_vercel": config.IS_VERCEL,
        "is_persistent": bool(_USE_SUPABASE or _USE_REDIS or not config.IS_VERCEL),
        "data_dir": str(_DATA_DIR),
    }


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

_DATA_DIR = (
    Path("/tmp/procurevision_data") if config.IS_VERCEL else (config.BASE_DIR / "data")
)
_DATA_DIR.mkdir(exist_ok=True)


_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _json_path(process_id: str) -> Path:
    if not _ID_RE.match(process_id):
        raise ValueError("Geçersiz süreç kimliği")
    return _DATA_DIR / f"{process_id}.json"


# ─── CRUD (Supabase > Redis > JSON) ───


def _save(process: dict):
    """Süreci kaydet."""
    data = json.dumps(process, ensure_ascii=False, default=str)

    if _USE_SUPABASE:
        try:
            _supabase_request(
                "POST",
                _SUPABASE_TABLE,
                query={"on_conflict": "id"},
                payload=[
                    {
                        "id": process["id"],
                        "data": process,
                    }
                ],
                extra_headers={"Prefer": "resolution=merge-duplicates"},
            )
            return
        except Exception as e:
            logger.warning(f"Supabase UPSERT hatası, sonraki fallback deneniyor: {e}")

    if _USE_REDIS:
        try:
            _redis_cmd("SET", f"process:{process['id']}", data)
            return
        except Exception as e:
            logger.warning(f"Redis SET hatası, JSON fallback: {e}")
    _json_path(process["id"]).write_text(data, encoding="utf-8")


def _load(process_id: str) -> Optional[dict]:
    """Süreci yükle."""
    if _USE_SUPABASE:
        try:
            rows = _supabase_request(
                "GET",
                _SUPABASE_TABLE,
                query={
                    "id": f"eq.{process_id}",
                    "select": "data",
                    "limit": "1",
                },
            )
            if rows:
                return rows[0].get("data")
        except Exception as e:
            logger.warning(f"Supabase GET hatası, sonraki fallback deneniyor: {e}")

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

    if _USE_SUPABASE:
        try:
            rows = _supabase_request(
                "DELETE",
                _SUPABASE_TABLE,
                query={"id": f"eq.{process_id}"},
                extra_headers={"Prefer": "return=representation"},
            )
            deleted = bool(rows)
        except Exception as e:
            logger.warning(f"Supabase DELETE hatası: {e}")

    if _USE_REDIS:
        try:
            result = _redis_cmd("DEL", f"process:{process_id}")
            deleted = deleted or bool(result and int(result) > 0)
        except Exception as e:
            logger.warning(f"Redis DEL hatası: {e}")

    path = _json_path(process_id)
    if path.exists():
        path.unlink()
        deleted = True
    return deleted


def _remove_upload(filepath: str | None):
    """Yüklenen dosyayı diskten sil (yoksa sessizce geç)."""
    if not filepath:
        return
    try:
        Path(filepath).unlink(missing_ok=True)
    except OSError as e:
        logger.warning(f"Yüklenen dosya silinemedi ({filepath}): {e}")


def _list_all() -> list[dict]:
    """Tüm süreçleri yükle."""
    processes = []

    if _USE_SUPABASE:
        try:
            rows = _supabase_request(
                "GET",
                _SUPABASE_TABLE,
                query={
                    "select": "data",
                },
            )
            for row in rows or []:
                data = row.get("data")
                if isinstance(data, dict):
                    processes.append(data)
            return processes
        except Exception as e:
            logger.warning(f"Supabase LIST hatası, sonraki fallback deneniyor: {e}")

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
    description: str = "",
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
    if not _ID_RE.match(process_id):
        return None
    return _load(process_id)


def list_processes() -> list[dict]:
    """Tüm süreçleri listele (özet bilgilerle)."""
    result = []
    for p in _list_all():
        try:
            result.append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "status": p["status"],
                    "deadline": p["deadline"],
                    "budget": p["budget"],
                    "budget_currency": p["budget_currency"],
                    "file_count": len(p.get("files", [])),
                    "created_at": p["created_at"],
                }
            )
        except KeyError:
            continue
    result.sort(key=lambda x: x["created_at"], reverse=True)
    return result


def update_process(process_id: str, **kwargs) -> Optional[dict]:
    """Süreç bilgilerini güncelle."""
    process = get_process(process_id)
    if not process:
        return None

    for key, value in kwargs.items():
        if key in process:
            process[key] = value

    _save(process)
    return process


def add_file_to_process(
    process_id: str, filename: str, filepath: str, content_text: str, char_count: int
) -> Optional[dict]:
    """Sürece dosya bilgisi ekle."""
    process = get_process(process_id)
    if not process:
        return None

    file_info = {
        "id": str(uuid.uuid4())[:8],
        "filename": filename,
        "filepath": filepath,
        "content_preview": (
            content_text[:200] + "..." if len(content_text) > 200 else content_text
        ),
        "full_content": content_text,
        "char_count": char_count,
        "uploaded_at": datetime.now().isoformat(),
    }

    process["files"].append(file_info)
    _save(process)
    return file_info


def delete_file_from_process(process_id: str, file_id: str) -> bool:
    """Süreçten dosya sil."""
    process = get_process(process_id)
    if not process:
        return False

    removed = [f for f in process["files"] if f["id"] == file_id]
    if not removed:
        return False

    process["files"] = [f for f in process["files"] if f["id"] != file_id]
    _save(process)
    for f in removed:
        _remove_upload(f.get("filepath"))
    return True


def delete_process(process_id: str) -> bool:
    """Süreci ve yüklenen dosyalarını sil."""
    if not _ID_RE.match(process_id):
        return False
    process = _load(process_id)
    deleted = _delete_store(process_id)
    if process:
        for f in process.get("files", []):
            _remove_upload(f.get("filepath"))
    return deleted
