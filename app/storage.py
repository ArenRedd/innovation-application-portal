"""Server-side file validation and private storage outside the public/static folder."""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Optional, Set, Tuple

from fastapi import HTTPException, UploadFile

from app.config import settings

ALLOWED_PPT_EXTS: Set[str] = {".ppt", ".pptx", ".pdf"}
ALLOWED_CONSENT_EXTS: Set[str] = {".pdf", ".doc", ".docx", ".jpg", ".jpeg", ".png"}


def _ensure_private_storage() -> Path:
    storage_dir = settings.storage_dir.resolve()
    static_dir = settings.static_dir.resolve()
    if storage_dir == static_dir or static_dir in storage_dir.parents:
        raise RuntimeError("STORAGE_DIR must be located outside the public static directory.")
    storage_dir.mkdir(parents=True, exist_ok=True)
    return storage_dir


def sanitize_display_filename(name: str) -> str:
    base = Path(name or "upload").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:180] or "upload"


async def validate_and_store_upload(
    upload: UploadFile,
    *,
    allowed_exts: Set[str],
    max_bytes: int,
    label: str,
) -> Tuple[str, str, int, Optional[str]]:
    """Validate extension and byte size, rename with UUID, store outside static/.

    Returns: (original_filename, stored_filename, size_bytes, content_type)
    """
    original_name = sanitize_display_filename(upload.filename or f"{label}")
    ext = Path(upload.filename or "").suffix.lower()
    if ext not in allowed_exts:
        allowed_str = ", ".join(sorted(allowed_exts))
        raise HTTPException(
            status_code=400,
            detail=f"{label}: unsupported file type '{ext or 'none'}'. Allowed: {allowed_str}.",
        )

    # Read up to max_bytes + 1 so oversized uploads are rejected without buffering gigabytes
    chunks = []
    total = 0
    chunk_size = 1024 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            max_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=413,
                detail=f"{label}: file exceeds the maximum allowed size of {max_mb} MB.",
            )
        chunks.append(chunk)

    if total == 0:
        raise HTTPException(status_code=400, detail=f"{label}: uploaded file is empty.")

    storage_dir = _ensure_private_storage()
    stored_filename = f"{uuid.uuid4().hex}{ext}"
    dest = (storage_dir / stored_filename).resolve()
    if storage_dir not in dest.parents:
        raise HTTPException(status_code=400, detail="Invalid storage path.")

    dest.write_bytes(b"".join(chunks))
    return original_name, stored_filename, total, upload.content_type


def resolve_stored_file(stored_filename: str) -> Path:
    storage_dir = _ensure_private_storage()
    safe_name = Path(stored_filename).name
    candidate = (storage_dir / safe_name).resolve()
    if storage_dir not in candidate.parents or not candidate.is_file():
        raise HTTPException(status_code=404, detail="Stored file not found.")
    return candidate


def delete_stored_file(stored_filename: str) -> None:
    try:
        storage_dir = _ensure_private_storage()
        safe_name = Path(stored_filename).name
        candidate = (storage_dir / safe_name).resolve()
        if storage_dir in candidate.parents and candidate.is_file():
            candidate.unlink()
    except OSError:
        pass
