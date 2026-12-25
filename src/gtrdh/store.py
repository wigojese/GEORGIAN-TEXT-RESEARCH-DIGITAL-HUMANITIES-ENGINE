"""Write-once store of original files, addressed by SHA-256."""
import hashlib
import os
import re
import tempfile
from pathlib import Path
from typing import NamedTuple


class StoreError(Exception):
    pass


class Stored(NamedTuple):
    sha256: str
    bytes: int
    relative_path: str


class FileStore:
    def __init__(self, root):
        self.root = Path(root)

    def path(self, sha256: str) -> Path:
        if not re.fullmatch("[0-9a-f]{64}", sha256):
            raise StoreError("Not a SHA-256 value")
        return self.root / sha256[:2] / sha256

    def put(self, data: bytes) -> Stored:
        sha = hashlib.sha256(data).hexdigest()
        target = self.path(sha)
        if target.exists():
            self.read(sha)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=target.parent)
            try:
                with os.fdopen(fd, "wb") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                os.chmod(tmp, 0o444)
                os.replace(tmp, target)
            except BaseException:
                Path(tmp).unlink(missing_ok=True)
                raise
        return Stored(sha, len(data), str(target.relative_to(self.root)))

    def read(self, sha256: str) -> bytes:
        try:
            data = self.path(sha256).read_bytes()
        except FileNotFoundError:
            raise StoreError(f"File {sha256} is missing from the store") from None
        if hashlib.sha256(data).hexdigest() != sha256:
            raise StoreError(f"File {sha256} has changed since it was stored")
        return data

    def all(self) -> set[str]:
        return {p.name for p in self.root.glob("??/*") if re.fullmatch("[0-9a-f]{64}", p.name)}
