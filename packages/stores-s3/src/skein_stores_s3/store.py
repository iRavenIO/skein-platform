"""The store: the objects of a run, kept in a bucket (docs/stores-s3.md)."""

from __future__ import annotations

import builtins
import time
from collections.abc import Callable, Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any, TypeVar
from uuid import uuid4

from boto3.s3.transfer import TransferConfig
from botocore import exceptions as aws
from skein.sdk import StoreError
from skein.sdk.driver import DriverError
from skein_drivers_s3.client import SCHEME, fail, make_client

PATIENCE_S = 15.0  # how long a request is sent again while the store is busy or away
FIRST_PAUSE_S = 0.2  # before the second try; each later pause is twice as long
BLOCK = 1 << 20
CONFLICT = {"ConditionalRequestConflict", "OperationAborted", "409"}  # not decided yet: ask again
UNKNOWN = {"NotImplemented", "InvalidArgument", "InvalidRequest", "501"}  # no such condition

T = TypeVar("T")


def _code(error: aws.ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code"))


def _exists(error: aws.ClientError) -> bool:
    """Whether this is the answer to `If-None-Match: *` for a key that has an object."""
    status = error.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return status == 412 or _code(error) in ("PreconditionFailed", "412")


def _is_path(text: str) -> bool:
    return all(piece not in ("", ".", "..") for piece in text.split("/"))


class S3Root:
    """The objects below one URL. A key is a path with `/`, relative to the URL's prefix."""

    def __init__(self, client: Any, bucket: str, prefix: str, part_size: int) -> None:
        self.client, self.bucket = client, bucket
        self.prefix = f"{prefix}/" if prefix else ""
        self.part_size = part_size
        self._conditional: bool | None = None  # not known yet

    @property
    def conditional(self) -> bool:
        """Whether the store obeys `If-None-Match`. Asked once, when it is first needed."""
        if self._conditional is None:
            self._conditional = self._probe()
        return self._conditional

    @conditional.setter  # the core's `RemoteRoot` has a plain attribute
    def conditional(self, value: bool) -> None:
        self._conditional = value

    def _probe(self) -> bool:
        """Whether a second put, on a key that exists, is refused."""
        key = f".skein-probe-{uuid4().hex}"
        self.put(key, b"probe")

        def again() -> bool:
            try:
                self._put(key, b"probe", IfNoneMatch="*")
            except aws.ClientError as error:
                if _exists(error):
                    return True
                if _code(error) not in UNKNOWN:
                    raise
            return False

        try:
            return self._request(key, again)
        finally:
            with suppress(StoreError):  # an object that stays is less than a lost answer
                self.delete(key)

    def get(self, key: str) -> bytes:
        name = self._name(key)

        def read() -> bytes:
            data: bytes = self.client.get_object(Bucket=self.bucket, Key=name)["Body"].read()
            return data

        return self._request(key, read)

    def put(self, key: str, data: bytes, *, if_absent: bool = False) -> bool:
        self._name(key)
        if if_absent and self.conditional:
            return self._put_new(key, data)
        if if_absent and self._read(key) is not None:  # the best that such a store can do
            return False
        self._request(key, lambda: self._put(key, data))
        return True

    def list(self, prefix: str) -> builtins.list[str]:
        start = self.prefix + prefix

        def pages() -> builtins.list[str]:
            found = self.client.get_paginator("list_objects_v2")
            return [
                str(item["Key"])[len(self.prefix) :]
                for page in found.paginate(Bucket=self.bucket, Prefix=start)
                for item in page.get("Contents", ())
            ]

        # an object with the name of the prefix itself is a folder that some console made
        return sorted(key for key in self._request(prefix, pages) if key)

    def delete(self, key: str) -> None:
        name = self._name(key)
        self._request(key, lambda: self.client.delete_object(Bucket=self.bucket, Key=name))

    def download(self, key: str, to: Path) -> None:
        name = self._name(key)

        def fetch() -> None:
            body = self.client.get_object(Bucket=self.bucket, Key=name)["Body"]
            # Beside the target and then renamed: a download that breaks off leaves nothing.
            part = Path(to).with_name(f".skein-{uuid4().hex}.part")
            try:
                with body, part.open("xb") as target:
                    for block in body.iter_chunks(BLOCK):
                        target.write(block)
                part.replace(to)
            finally:
                part.unlink(missing_ok=True)

        self._request(key, fetch)

    def upload(self, path: Path, key: str) -> None:
        name = self._name(key)
        parts = TransferConfig(
            multipart_threshold=self.part_size + 1, multipart_chunksize=self.part_size
        )

        def send() -> None:
            with Path(path).open("rb") as source:
                self.client.upload_fileobj(source, self.bucket, name, Config=parts)

        self._request(key, send)

    def _name(self, key: str) -> str:
        """The key in the bucket."""
        if not _is_path(key):
            raise ValueError(f"not a key: {key!r}")
        return self.prefix + key

    def _put(self, key: str, data: bytes, **condition: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=self._name(key), Body=data, **condition)

    def _put_new(self, key: str, data: bytes) -> bool:
        tries = 0

        def send() -> bool:
            nonlocal tries
            tries += 1
            try:
                self._put(key, data, IfNoneMatch="*")
            except aws.ClientError as error:
                if _exists(error):
                    return False
                raise
            return True

        if self._request(key, send):
            return True
        # an earlier try may have written the object although its answer was an error
        return tries > 1 and self._read(key) == data

    def _read(self, key: str) -> bytes | None:
        try:
            return self.get(key)
        except KeyError:
            return None

    def _request(self, key: str, send: Callable[[], T]) -> T:
        """The answer of the store. A failure that may pass is tried again for `PATIENCE_S`: the
        client sends each request once, and a run must not end because the store was busy."""
        started, pause = time.monotonic(), FIRST_PAUSE_S
        while True:
            try:
                return send()
            except (aws.ClientError, aws.BotoCoreError) as error:
                code = _code(error) if isinstance(error, aws.ClientError) else ""
                if code in ("NoSuchKey", "404"):
                    raise KeyError(key) from None
                found = fail(error, f"{SCHEME}{self.bucket}/{self.prefix}{key}")
                waited = time.monotonic() - started + pause
                if not (found.retryable or code in CONFLICT) or waited > PATIENCE_S:
                    raise StoreError(found.message) from None
            time.sleep(pause)
            pause *= 2


class S3Store:
    """Keeps the runs of a project in an S3 bucket, for `s3://` URLs."""

    scheme = "s3"

    def open(self, url: str, settings: Mapping[str, Any]) -> S3Root:
        """The root of `s3://bucket/prefix`. `settings` are those of the driver `S3Files`. It
        sends no request: every worker that needs the store opens it."""
        bucket, _, prefix = url.removeprefix(SCHEME).partition("/")
        prefix = prefix.removesuffix("/")
        if not url.startswith(SCHEME) or not bucket or (prefix and not _is_path(prefix)):
            raise StoreError(f"{url}: the URL of this store is s3://bucket/prefix")
        try:
            client = make_client(settings)
        except DriverError as error:
            raise StoreError(f"{url}: {error.message}") from None
        return S3Root(client, bucket, prefix, int(settings.get("multipart_chunk_mb") or 16) << 20)
