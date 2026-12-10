from __future__ import annotations

import logging
import uuid
from pathlib import Path

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class StorageError(RuntimeError):
    """Raised when a private file cannot be stored or read."""


class LocalStorage:
    """Private local storage keyed by generated identifiers, never user filenames."""

    def __init__(self, root: Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, storage_key: str) -> Path:
        candidate = (self.root / storage_key).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise StorageError("Storage key escaped the storage root")
        return candidate

    def storage_key_for(self, owner_id: uuid.UUID, document_id: uuid.UUID) -> str:
        return f"users/{owner_id}/documents/{document_id}/source.pdf"

    def save_pdf(self, owner_id: uuid.UUID, document_id: uuid.UUID, data: bytes) -> str:
        storage_key = self.storage_key_for(owner_id, document_id)
        path = self._resolve(storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_bytes(data)
        except OSError as exc:
            raise StorageError("The PDF could not be saved.") from exc
        return storage_key

    def read_bytes(self, storage_key: str) -> bytes:
        path = self._resolve(storage_key)
        try:
            return path.read_bytes()
        except OSError as exc:
            raise StorageError("The stored PDF could not be read.") from exc

    def path_for(self, storage_key: str) -> Path:
        path = self._resolve(storage_key)
        if not path.is_file():
            raise StorageError("The stored PDF is missing.")
        return path

    def delete(self, storage_key: str) -> None:
        try:
            path = self._resolve(storage_key)
        except StorageError:
            return
        try:
            path.unlink(missing_ok=True)
            parent = path.parent
            if parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
        except OSError as exc:  # pragma: no cover - filesystem dependent
            logger.warning("Could not delete stored file %s: %s", path, exc)


def get_storage() -> LocalStorage:
    return LocalStorage(get_settings().storage_dir)
