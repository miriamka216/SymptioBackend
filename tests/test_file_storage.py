
import hashlib
import runpy

from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]

LocalFileStorage = runpy.run_path(
    str(ROOT / "services" / "file-service" / "file_storage.py")
)["LocalFileStorage"]


def test_save_and_read(tmp_path):
    storage = LocalFileStorage(tmp_path)
    content = b'{"examples": []}'

    result = storage.save(content)

    assert result.file_id.startswith("file_")
    assert result.storage_path == result.file_id
    assert result.size_bytes == len(content)
    assert result.sha256 == hashlib.sha256(content).hexdigest()

    path = storage.get_path(result.storage_path)

    assert path.read_bytes() == content


def test_unique_identifiers(tmp_path):
    storage = LocalFileStorage(tmp_path)

    first = storage.save(b"same content")
    second = storage.save(b"same content")

    assert first.file_id != second.file_id
    assert first.sha256 == second.sha256


def test_delete_file(tmp_path):
    storage = LocalFileStorage(tmp_path)
    result = storage.save(b"test")

    storage.delete(result.storage_path)

    with pytest.raises(FileNotFoundError):
        storage.get_path(result.storage_path)


def test_invalid_storage_path(tmp_path):
    storage = LocalFileStorage(tmp_path)

    with pytest.raises(ValueError):
        storage.get_path("../outside.txt")
