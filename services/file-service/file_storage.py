
import hashlib
import os
import re
import tempfile

from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4


@dataclass(frozen=True)
class StoredFile:
    file_id: str
    storage_path: str
    size_bytes: int
    sha256: str


class LocalFileStorage:

    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_environment(cls):
        return cls(os.environ["FILE_STORE_PATH"])

    def _path(self, storage_path: str) -> Path:
        if not re.fullmatch(r"file_[0-9a-f]{32}", storage_path):
            raise ValueError("Invalid storage path")

        return self.root / storage_path

    def save(self, content: bytes) -> StoredFile:
        file_id = f"file_{uuid4().hex}"
        destination = self._path(file_id)
        checksum = hashlib.sha256(content).hexdigest()

        temporary_path = None

        try:
            with tempfile.NamedTemporaryFile(
                dir=self.root,
                prefix=".upload-",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(content)

            os.replace(temporary_path, destination)

        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

        return StoredFile(
            file_id=file_id,
            storage_path=file_id,
            size_bytes=len(content),
            sha256=checksum,
        )

    def get_path(self, storage_path: str) -> Path:
        path = self._path(storage_path)

        if not path.is_file():
            raise FileNotFoundError(storage_path)

        return path

    def delete(self, storage_path: str) -> None:
        self._path(storage_path).unlink(missing_ok=True)
