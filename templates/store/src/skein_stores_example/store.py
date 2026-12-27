"""The store: the objects of a run, kept as files in a folder."""

from __future__ import annotations

import builtins
import contextlib
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from skein.sdk import StoreError

PIECE = 200  # a file name has at most 255 characters
OBJECT = ".object"  # so that a file never has the name of a folder


@contextlib.contextmanager
def store_errors(key: str) -> Iterator[None]:
    """What goes wrong becomes the error that the core expects. Its text holds no secret."""
    try:
        yield
    except OSError as error:
        raise StoreError(f"{key}: {type(error).__name__}: {error}") from error


class ExampleRoot:
    """The objects below one URL. A key is a path with `/`, relative to the root.

    The name of a file is its key in hexadecimal: `b` and `B` are two objects also on a disk that
    takes them for one."""

    conditional = True  # os.link fails when the name exists, so `if_absent` is atomic

    def __init__(self, folder: Path) -> None:
        self.objects = folder / "objects"
        self.parts = folder / "parts"  # files that are not complete yet
        self.objects.mkdir(parents=True, exist_ok=True)
        self.parts.mkdir(exist_ok=True)

    def get(self, key: str) -> bytes:
        path = self._path(key)
        with store_errors(key):
            try:
                return path.read_bytes()
            except FileNotFoundError:
                raise KeyError(key) from None

    def put(self, key: str, data: bytes, *, if_absent: bool = False) -> bool:
        path = self._path(key)
        with store_errors(key):
            part = self._part()
            part.write_bytes(data)
            return self._keep(part, path, if_absent)

    def list(self, prefix: str) -> builtins.list[str]:
        with store_errors(prefix):
            names = [path.relative_to(self.objects) for path in self.objects.rglob(f"*{OBJECT}")]
        keys = ["".join(name.parts).removesuffix(OBJECT) for name in names]
        found = [bytes.fromhex(key).decode() for key in keys]
        return sorted(key for key in found if key.startswith(prefix))

    def delete(self, key: str) -> None:
        path = self._path(key)
        with store_errors(key):
            path.unlink(missing_ok=True)

    def download(self, key: str, to: Path) -> None:
        path = self._path(key)
        with store_errors(key):
            if not path.exists():
                raise KeyError(key)
            shutil.copyfile(path, to)

    def upload(self, path: Path, key: str) -> None:
        target = self._path(key)
        with store_errors(key):
            part = self._part()
            shutil.copyfile(path, part)
            self._keep(part, target, if_absent=False)

    def _path(self, key: str) -> Path:
        if not key or any(piece in ("", ".", "..") for piece in key.split("/")):
            raise ValueError(f"not a key: {key!r}")
        name = key.encode().hex()
        pieces = [name[start : start + PIECE] for start in range(0, len(name), PIECE)]
        return self.objects.joinpath(*pieces[:-1], pieces[-1] + OBJECT)

    def _part(self) -> Path:
        handle, name = tempfile.mkstemp(dir=self.parts)
        os.close(handle)
        return Path(name)

    def _keep(self, part: Path, path: Path, if_absent: bool) -> bool:
        """Give the complete file its name in one step, so nobody reads half an object."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not if_absent:
                part.replace(path)
                return True
            os.link(part, path)
            return True
        except FileExistsError:
            return False
        finally:
            part.unlink(missing_ok=True)


class ExampleStore:
    """Keeps the objects of a run as files in a folder, for `example://` URLs."""

    scheme = "example"

    def open(self, url: str, settings: Mapping[str, Any]) -> ExampleRoot:
        parts = urlsplit(url)
        if parts.scheme != self.scheme or parts.netloc or not parts.path.startswith("/"):
            raise ValueError(f"not a URL of the form {self.scheme}:///folder: {url}")
        return ExampleRoot(Path(unquote(parts.path)))
