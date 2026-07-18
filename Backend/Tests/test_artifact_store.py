"""Local artifact store: roundtrip, JSON helpers, and path-traversal safety."""
import pytest

from App.Core.errors import NotFoundError, ValidationError
from App.Services.artifact_store import LocalArtifactStore, get_json, put_json


def test_put_get_roundtrip(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = store.put("models/a.json", b"hello")
    assert uri == "local://models/a.json"
    assert store.get(uri) == b"hello"
    assert store.exists(uri)


def test_json_helpers(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    uri = put_json(store, "models/card.json", {"w": [1, 2], "b": 0.5})
    assert get_json(store, uri) == {"w": [1, 2], "b": 0.5}


def test_missing_artifact_raises(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    with pytest.raises(NotFoundError):
        store.get("local://models/nope.json")


def test_path_traversal_rejected(tmp_path):
    store = LocalArtifactStore(str(tmp_path))
    with pytest.raises(ValidationError):
        store.put("../escape.json", b"x")
