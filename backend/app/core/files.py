"""Upload processing and file delivery (WO-007; ADR-0084, ADR-0087, ADR-0150, ADR-0157 section 2, NFR-09).

Upload service (``store_upload``)
    * allowed input formats are JPEG (incl. multi-picture MPO: first frame only), PNG and HEIC, decided from the BYTES
      (the declared type / file name is not trusted); anything else is 415, more than 10 MiB is 413 (checked before
      decoding);
    * more than ``MAX_IMAGE_PIXELS`` (50 million) declared pixels is 413, decided from the header BEFORE any pixel is
      decoded, so a small "decompression bomb" file cannot exhaust memory (ADR-0163 section 3, QA-D-011);
    * every metadata block is dropped (EXIF incl. GPS, XMP, PNG text chunks, JPEG COM comments) and the orientation is
      baked into the pixels;
    * HEIC is converted to JPEG so any browser can show it (assumption, see RESULT-WO-007 / PENDING_DECISIONS);
    * the file is written to ``{UPLOAD_ROOT}/{yyyy}/{mm}/{uuid}.{ext}`` and ONLY the relative key is returned. The
      caller (the work-log / observation / evidence upload endpoints of later WOs) stores that key in ``file_url``.

Delivery (``GET /files/{file_id}``)
    ``file_id`` is the photo row's primary key (ADR-0157): ``work_log_photo.photo_id`` ->
    ``observation_photo.photo_id`` -> ``evidence_photo.evidence_photo_id``, looked up in that order. A cancelled photo
    is 404 before any permission check. The parent record's permission/data scope is checked by a function the
    owning domain registers with ``register_file_owner_check``; with none registered the file is NOT served
    (fail closed). The relative key never appears in a response, and no static path to the volume exists.
"""
from __future__ import annotations

import io
import logging
import uuid
import warnings
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pillow_heif
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import HTTP_ERROR, NOT_FOUND, PERMISSION_DENIED, AppError
from app.integrations.storage import LocalStorage, StorageError
from app.modules.auth.deps import AuthUser, auth_db, current_user

pillow_heif.register_heif_opener()
log = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_IMAGE_PIXELS = 50_000_000  # ADR-0163 section 3; checked on the header before decoding
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS  # Pillow's own guard (warning above it, error above 2x), made explicit
JPEG_QUALITY = 90
KST = ZoneInfo("Asia/Seoul")

# Pillow format name -> (content type, extension of the STORED file)
_STORED: dict[str, tuple[str, str]] = {
    "JPEG": ("image/jpeg", "jpg"),
    "PNG": ("image/png", "png"),
    "HEIF": ("image/jpeg", "jpg"),  # HEIC is stored as JPEG
}
_ALIASES = {"MPO": "JPEG"}  # multi-picture JPEG: Pillow names it MPO; the first frame is a normal JPEG (QA-D-010)
_CONTENT_TYPE_BY_EXT = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}

# ADR-0157 section 2: lookup order and primary-key names.
FILE_TABLES: tuple[tuple[str, str], ...] = (
    ("work_log_photo", "photo_id"),
    ("observation_photo", "photo_id"),
    ("evidence_photo", "evidence_photo_id"),
)
_SELECT = {t: text(f"SELECT * FROM {t} WHERE {pk} = :id") for t, pk in FILE_TABLES}  # constants, not user input

FileOwnerCheck = Callable[[Connection, uuid.UUID, Mapping[str, Any]], bool]
_checks: dict[str, FileOwnerCheck] = {}


# ---- upload service --------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class ProcessedImage:
    data: bytes
    content_type: str
    extension: str


@dataclass(frozen=True)
class StoredFile:
    relative_key: str
    content_type: str
    size_bytes: int


def _unsupported() -> AppError:
    return AppError(HTTP_ERROR, "허용되지 않는 파일 형식입니다(jpeg, png, heic만 가능)", status_code=415)


def check_size(data: bytes) -> None:
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError(HTTP_ERROR, "파일은 10MB 이하여야 합니다", status_code=413)


def _too_many_pixels() -> AppError:
    return AppError(HTTP_ERROR, "이미지 해상도가 너무 큽니다(5천만 화소 이하)", status_code=413)


def process_image(
    data: bytes, *, declared_content_type: str | None = None, filename: str | None = None
) -> ProcessedImage:
    """Validate, normalise orientation and drop all metadata. ``declared_content_type``/``filename`` are ignored on
    purpose: the decoded format decides (a renamed PDF is still 415)."""
    check_size(data)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)  # Pillow warns between 1x and 2x its limit
            src_cm = Image.open(io.BytesIO(data))
        with src_cm as src:
            fmt = _ALIASES.get(src.format or "", src.format or "")
            if fmt not in _STORED:
                raise _unsupported()
            if src.size[0] * src.size[1] > MAX_IMAGE_PIXELS:  # header only, nothing decoded yet
                raise _too_many_pixels()
            src.load()  # decode fully now: truncated/corrupt files fail here, not later
            image = ImageOps.exif_transpose(src)  # bake orientation into pixels; returns a copy
            icc = image.info.get("icc_profile")
            image.info.pop("comment", None)  # JPEG COM segment: free text, can hold GPS/owner names (QA-D-012)
            image.load()
    except AppError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise _too_many_pixels() from None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, EOFError):
        raise _unsupported() from None
    content_type, ext = _STORED[fmt]
    out = io.BytesIO()
    if ext == "jpg":
        rgb = image.convert("RGB") if image.mode not in ("RGB", "L") else image
        kwargs: dict[str, Any] = {"quality": JPEG_QUALITY}
        if icc:
            kwargs["icc_profile"] = icc
        rgb.save(out, "JPEG", **kwargs)  # no exif= argument: nothing of the original metadata is carried over
    else:
        clean = Image.new(image.mode, image.size)  # a fresh image has no info/text chunks and no EXIF
        clean.paste(image)
        palette = image.getpalette() if image.mode == "P" else None
        if palette:
            clean.putpalette(palette)
        clean.save(out, "PNG")
    return ProcessedImage(out.getvalue(), content_type, ext)


def make_relative_key(extension: str, now: datetime | None = None) -> str:
    local = (now or datetime.now(UTC)).astimezone(KST)
    return f"{local:%Y}/{local:%m}/{uuid.uuid4()}.{extension}"


def store_upload(
    data: bytes,
    *,
    storage: LocalStorage | None = None,
    now: datetime | None = None,
    declared_content_type: str | None = None,
    filename: str | None = None,
) -> StoredFile:
    """Validate + clean + save. Raises 413/415 before anything is written. Returns the RELATIVE key only."""
    processed = process_image(data, declared_content_type=declared_content_type, filename=filename)
    store = storage if storage is not None else LocalStorage()
    key = make_relative_key(processed.extension, now)
    store.write(key, processed.data)
    return StoredFile(key, processed.content_type, len(processed.data))


# ---- owner checks ----------------------------------------------------------------------------------------------

def register_file_owner_check(table: str, fn: FileOwnerCheck) -> None:
    """Register the parent-record permission check for one photo table.

    ``fn(conn, user_id, photo_row) -> bool``: True allows, False means 403; it may also raise ``AppError`` (e.g. 403).
    ``photo_row`` is the whole photo row (with the parent FK such as ``work_log_id``); call
    ``permissions.authorize`` / ``ensure_field_access`` inside to apply role, scope and data-scope rules.
    One check per table; registering twice is a programming error.
    """
    if table not in dict(FILE_TABLES):
        raise ValueError(f"not a served photo table: {table}")
    if table in _checks:
        raise ValueError(f"a file owner check is already registered for {table}")
    _checks[table] = fn


def clear_file_owner_checks() -> None:
    """Test helper: forget every registered check."""
    _checks.clear()


# ---- GET /files/{file_id} --------------------------------------------------------------------------------------

router = APIRouter(tags=["files"])


def get_storage(request: Request) -> LocalStorage:
    storage: LocalStorage | None = getattr(request.app.state, "file_storage", None)
    if storage is None:
        root = request.app.state.settings.upload_root
        storage = request.app.state.file_storage = LocalStorage(root) if root else LocalStorage()
    return storage


def _not_found() -> AppError:
    return AppError(NOT_FOUND, "파일을 찾을 수 없습니다")


def _denied() -> AppError:
    return AppError(PERMISSION_DENIED, "접근 권한이 없습니다")


def _find_photo(conn: Connection, file_id: uuid.UUID) -> tuple[str, Mapping[str, Any]] | None:
    for table, _pk in FILE_TABLES:
        row = conn.execute(_SELECT[table], {"id": file_id}).mappings().first()
        if row is not None:
            return table, dict(row)
    return None


@router.get("/files/{file_id}")
def get_file(
    file_id: uuid.UUID,
    user: AuthUser = Depends(current_user),
    conn: Connection = Depends(auth_db),
    storage: LocalStorage = Depends(get_storage),
) -> Response:
    found = _find_photo(conn, file_id)
    if found is None:
        raise _not_found()
    table, row = found
    if row.get("cancelled_at") is not None:  # ADR-0087/ADR-0157: a cancelled photo is 404 for everyone
        raise _not_found()
    check = _checks.get(table)
    if check is None:  # no domain has registered its permission rule yet: fail closed
        raise _denied()
    if not check(conn, user.app_user_id, row):
        raise _denied()
    key = str(row["file_url"])
    try:
        data = storage.read(key)
    except StorageError:
        log.warning("photo file missing or key invalid: table=%s id=%s", table, file_id)  # the key is not logged
        raise _not_found() from None
    ext = key.rsplit(".", 1)[-1].lower() if "." in key else ""
    return Response(
        content=data,
        media_type=_CONTENT_TYPE_BY_EXT.get(ext, "application/octet-stream"),
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )
