"""An S3 server of this process, on 127.0.0.1: no network, and no key of anyone."""

from __future__ import annotations

import io
import os
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Any

import boto3
import pytest
from moto.moto_server.werkzeug_app import DomainDispatcherApplication, create_backend_app
from werkzeug.serving import WSGIRequestHandler, make_server

from skein_stores_s3 import S3Root, S3Store

KEYS = {"access_key_id": "test-key", "secret_access_key": "test-secret-0123456789"}
# The bucket says what kind of store it is in.
BUCKETS = ("keeps", "ignores", "refuses", "versioned")


@dataclass
class Fault:
    """The next request with this method gets an error as its answer."""

    method: str
    status: int
    code: str
    done: bool = False  # the store did the work, and only its answer was lost


class Quiet(WSGIRequestHandler):
    def log(self, type: str, message: str, *args: Any) -> None: ...


class FakeS3:
    """`moto`, one request at a time, so that a condition decides as in a real store. In the
    bucket `ignores` it does not see the condition, in `refuses` it answers that it has none."""

    def __init__(self) -> None:
        self.app = DomainDispatcherApplication(create_backend_app)
        self.faults: list[Fault] = []
        self.calls: list[tuple[str, str, str]] = []  # method, path, query
        self.lock = threading.Lock()
        self.server = make_server("127.0.0.1", 0, self.answer, threaded=True, request_handler=Quiet)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def answer(self, environ: dict[str, Any], start: Callable[..., Any]) -> Iterable[bytes]:
        method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
        bucket = path.strip("/").split("/")[0]
        # Before the lock: a client that gives up in the middle of a body must not keep it.
        body = environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0))
        environ["wsgi.input"] = io.BytesIO(body)
        with self.lock:
            self.calls.append((method, path, environ.get("QUERY_STRING", "")))
            fault = next((f for f in self.faults if f.method == method), None)
            if fault is not None:
                self.faults.remove(fault)
                if fault.done:
                    list(self.app(environ, lambda *_: None))
                return self.refuse(start, fault.status, fault.code)
            if "HTTP_IF_NONE_MATCH" in environ:
                if bucket == "refuses":
                    return self.refuse(start, 501, "NotImplemented")
                if bucket == "ignores":
                    del environ["HTTP_IF_NONE_MATCH"]
            return list(self.app(environ, start))

    def fail(self, method: str, status: int, code: str, done: bool = False) -> None:
        self.faults.append(Fault(method, status, code, done))

    @staticmethod
    def refuse(start: Callable[..., Any], status: int, code: str) -> list[bytes]:
        body = f"<Error><Code>{code}</Code><Message>why</Message></Error>".encode()
        start(f"{status} x", [("Content-Type", "text/xml"), ("Content-Length", str(len(body)))])
        return [body]

    @property
    def settings(self) -> dict[str, Any]:
        """What the core gives the store: the settings of a binding of `S3Files`."""
        return {
            "endpoint_url": self.url,
            "region": "us-east-1",
            "addressing_style": "path",
            "checksums": "when_required",
            "multipart_chunk_mb": 16,
            "timeout_s": 60.0,
            "encoding": "utf-8",  # a setting for local files, which means nothing here
            **KEYS,
        }

    def client(self) -> Any:
        return boto3.session.Session().client(
            "s3",
            endpoint_url=self.url,
            region_name="us-east-1",
            aws_access_key_id=KEYS["access_key_id"],
            aws_secret_access_key=KEYS["secret_access_key"],
        )

    def keys(self, bucket: str) -> list[str]:
        pages = self.client().get_paginator("list_objects_v2").paginate(Bucket=bucket)
        return [item["Key"] for page in pages for item in page.get("Contents", ())]


@pytest.fixture(scope="session", autouse=True)
def running() -> Iterator[FakeS3]:
    for name in [name for name in os.environ if name.startswith("AWS_")]:
        del os.environ[name]
    os.environ["AWS_CONFIG_FILE"] = os.environ["AWS_SHARED_CREDENTIALS_FILE"] = os.devnull
    os.environ["AWS_EC2_METADATA_DISABLED"] = "true"
    fake = FakeS3()
    client = fake.client()
    for bucket in BUCKETS:
        client.create_bucket(Bucket=bucket)
    client.put_bucket_versioning(Bucket="versioned", VersioningConfiguration={"Status": "Enabled"})
    os.environ["SKEIN_S3_FAKE_URL"] = fake.url
    yield fake
    fake.server.shutdown()


@pytest.fixture
def s3(running: FakeS3) -> Iterator[FakeS3]:
    """The server with empty buckets, no faults and no calls."""
    client = running.client()
    for bucket in BUCKETS:
        for key in running.keys(bucket):
            client.delete_object(Bucket=bucket, Key=key)
    running.calls.clear()
    yield running
    assert running.faults == []


@pytest.fixture
def open_root(s3: FakeS3) -> Callable[..., S3Root]:
    def build(url: str = "s3://keeps/runs", **settings: Any) -> S3Root:
        return S3Store().open(url, {**s3.settings, **settings})

    return build
