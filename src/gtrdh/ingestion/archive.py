"""Zip containers with a limit on what they may unpack to. Nothing is written to disk."""
import io
import zipfile

from .model import ImportRefused


class Archive:
    def __init__(self, data: bytes, max_bytes: int):
        try:
            self.zip = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ImportRefused("The container is damaged") from None
        self.left = max_bytes
        self.names = set(self.zip.namelist())

    def read(self, name: str) -> bytes | None:
        """The part, or None. Counts real bytes, because the sizes written in a zip can lie."""
        if name not in self.names:
            return None
        try:
            with self.zip.open(name) as f:
                data = f.read(self.left + 1)
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
            raise ImportRefused(f"Cannot read '{name}' in the container: {e}") from None
        if len(data) > self.left:
            raise ImportRefused("The container unpacks to more than the size limit")
        self.left -= len(data)
        return data
