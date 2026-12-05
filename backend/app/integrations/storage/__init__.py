"""File storage adapter (ADR-0084, PD-12). Only a local volume exists; no external object store is wired in MVP.

Keys are always RELATIVE (``yyyy/mm/<uuid>.<ext>``). The database stores the key, never a URL or an absolute path.
"""
from __future__ import annotations

from app.integrations.storage.local import LocalStorage, StorageError, default_upload_root

__all__ = ["LocalStorage", "StorageError", "default_upload_root"]
