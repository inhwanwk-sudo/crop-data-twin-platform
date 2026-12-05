"""Local-volume storage (ADR-0084). The root comes from ``UPLOAD_ROOT``; the default is ``<repo>/data/uploads``
(git-ignored, outside the source tree). Nothing here is ever served directly: files leave only through
``GET /files/{file_id}``, which checks the parent record's permission first.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

# yyyy/mm/<name>.<ext>-style keys: segments of safe characters only, no empty/dot segments, no drive letters.
_SEGMENT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class StorageError(Exception):
    """Unsafe key, missing file or refused overwrite. Never carries absolute paths in its message."""


def default_upload_root() -> Path:
    raw = os.environ.get("UPLOAD_ROOT")
    if raw:
        p = Path(raw)
        return (p if p.is_absolute() else REPO_ROOT / p).resolve()
    return (REPO_ROOT / "data" / "uploads").resolve()


def validate_key(key: str) -> list[str]:
    """Return the key's path segments or raise ``StorageError`` (traversal, absolute, backslash, NUL, empty)."""
    if not isinstance(key, str) or not key or "\x00" in key or "\\" in key or key.startswith("/"):
        raise StorageError("invalid storage key")
    parts = key.split("/")
    for seg in parts:
        if seg in ("", ".", "..") or ":" in seg or not _SEGMENT_RE.fullmatch(seg):
            raise StorageError("invalid storage key")
    return parts


class LocalStorage:
    def __init__(self, root: str | os.PathLike[str] | None = None) -> None:
        self.root = (Path(root) if root is not None else default_upload_root()).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root.joinpath(*validate_key(key))).resolve()
        if self.root not in path.parents:  # symlink or odd-name escape
            raise StorageError("invalid storage key")
        return path

    def exists(self, key: str) -> bool:
        try:
            return self._path(key).is_file()
        except StorageError:
            return False

    def read(self, key: str) -> bytes:
        path = self._path(key)
        try:
            return path.read_bytes()
        except OSError:
            raise StorageError("file not found") from None

    def write(self, key: str, data: bytes) -> None:
        """Atomic create. An existing key is never overwritten (keys are unique per upload)."""
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
        try:
            tmp.write_bytes(data)
            try:
                os.link(tmp, path)  # fails if *path* exists: no silent overwrite, and the final name appears whole
            except FileExistsError:
                raise StorageError("key already exists") from None
            except OSError:  # filesystems without hard links
                if path.exists():
                    raise StorageError("key already exists") from None
                os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
