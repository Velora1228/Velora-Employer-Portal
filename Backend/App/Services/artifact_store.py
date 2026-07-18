"""Model-artifact storage behind a small interface.

Artifacts are **JSON scorecards** (weights + metadata), never pickled objects —
so a model is auditable, diffable, and safe to load (no arbitrary-code
deserialization). The interface hides where bytes live; the local filesystem
implementation is used in dev/test, and production swaps in an object-store
implementation without touching callers. Artifact URIs use a ``local://<key>``
scheme so a stored reference is portable across store roots.
"""
import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict

from App.Core.errors import NotFoundError, ValidationError

_SCHEME = "local://"


class ArtifactStore(ABC):
    @abstractmethod
    def put(self, key: str, data: bytes) -> str:
        """Store ``data`` under ``key``; return its artifact URI."""

    @abstractmethod
    def get(self, uri: str) -> bytes:
        """Fetch the bytes for a stored artifact URI."""

    @abstractmethod
    def exists(self, uri: str) -> bool:
        ...


class LocalArtifactStore(ArtifactStore):
    def __init__(self, root: str):
        self.root = Path(root)

    def _resolve(self, key: str) -> Path:
        # Contain everything under root; reject traversal outside it.
        target = (self.root / key.lstrip("/")).resolve()
        root = self.root.resolve()
        if root not in target.parents and target != root:
            raise ValidationError("invalid artifact key")
        return target

    def _key_of(self, uri: str) -> str:
        return uri[len(_SCHEME):] if uri.startswith(_SCHEME) else uri

    def put(self, key: str, data: bytes) -> str:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return _SCHEME + key.lstrip("/")

    def get(self, uri: str) -> bytes:
        path = self._resolve(self._key_of(uri))
        if not path.exists():
            raise NotFoundError("artifact not found: %s" % uri)
        return path.read_bytes()

    def exists(self, uri: str) -> bool:
        return self._resolve(self._key_of(uri)).exists()


# ---- JSON helpers -----------------------------------------------------------
def put_json(store: ArtifactStore, key: str, obj: Dict[str, Any]) -> str:
    return store.put(key, json.dumps(obj, sort_keys=True).encode("utf-8"))


def get_json(store: ArtifactStore, uri: str) -> Dict[str, Any]:
    return json.loads(store.get(uri).decode("utf-8"))


def default_store() -> ArtifactStore:
    from App.Core.config import settings

    return LocalArtifactStore(settings.artifact_store_dir)
