"""The store with a real S3 (docs/stores-s3.md · Try it with your store). Runs only when
`SKEIN_S3_TEST_URL` is set: the endpoint, and after it a bucket and a prefix if they are given."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import uuid4

import pytest
from skein.testing import store_contract

from skein_stores_s3 import S3Root, S3Store

WHERE = urlsplit(os.environ.get("SKEIN_S3_TEST_URL", ""))
pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not WHERE.netloc, reason="SKEIN_S3_TEST_URL is not set"),
]
NAME = f"skein-live-{uuid4().hex[:12]}"
BUCKET, _, GIVEN = unquote(WHERE.path).strip("/").partition("/")
PREFIX = "/".join(part for part in (GIVEN, NAME) if part)
URL = f"s3://{BUCKET or NAME}/{PREFIX}"
SETTINGS = {
    "endpoint_url": f"{WHERE.scheme}://{WHERE.netloc}",
    "region": os.environ.get("SKEIN_S3_TEST_REGION", "us-east-1"),
    "addressing_style": os.environ.get("SKEIN_S3_TEST_STYLE", "path"),
    "access_key_id": os.environ.get("SKEIN_S3_TEST_KEY", ""),
    "secret_access_key": os.environ.get("SKEIN_S3_TEST_SECRET", ""),
}
EXAMPLE = Path(__file__).parents[1] / "remote_store"
REPORT = "10 words. The longest line:\n\n> A flow began on one machine\n"


def make_root(url: str = URL) -> S3Root:
    return S3Store().open(url, SETTINGS)


@pytest.fixture(scope="module", autouse=True)
def place() -> Iterator[None]:
    """A bucket of its own when none is given. At the end nothing of the test is left."""
    root = make_root()
    if not BUCKET:
        root.client.create_bucket(Bucket=root.bucket)
    yield
    left = root.list("")
    for key in left:
        root.delete(key)
    if not BUCKET:
        root.client.delete_bucket(Bucket=root.bucket)
    assert left == []


TestLive = store_contract(make_root)


def test_whether_the_store_is_conditional(capsys: pytest.CaptureFixture[str]) -> None:
    """Both answers are right. It is printed for the table in docs/stores-s3.md."""
    conditional = make_root().conditional
    assert isinstance(conditional, bool)
    with capsys.disabled():
        print(f"\n{WHERE.netloc}: conditional = {conditional}")


@pytest.fixture
def example_url() -> Iterator[str]:
    """A place for the runs of one test, empty again after it."""
    url = f"{URL}/example-{uuid4().hex[:8]}"
    yield url
    root = make_root(url)
    for key in root.list(""):
        root.delete(key)


def _computer(folder: Path, url: str) -> Path:
    """A copy of the example with the address of the store, as on a computer that has no run."""
    skip = shutil.ignore_patterns("__pycache__", "README.md")
    shutil.copytree(EXAMPLE, folder, ignore=skip)
    config, binding = folder / "skein.toml", '[drivers.storage]\nuse = "skein_drivers_s3:S3Files"\n'
    text = config.read_text()
    assert 'url = "memory://example"' in text
    text = text.replace('url = "memory://example"', f'url = "{url}"\nbinding = "storage"')
    config.write_text(f"{text}\n{binding}")
    return folder


def _skein(folder: Path, *words: str) -> str:
    keys = {f"SKEIN_DRIVERS__STORAGE__{name.upper()}": value for name, value in SETTINGS.items()}
    program = str(Path(sys.executable).with_name("skein"))
    done = subprocess.run(
        [program, *words],
        cwd=folder,
        env={**os.environ, **keys},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    said = done.stdout + done.stderr
    assert done.returncode == 0, said
    assert not SETTINGS["secret_access_key"] or SETTINGS["secret_access_key"] not in said
    return said


@pytest.mark.parametrize("more", [[], ["--on", "far", "--wait"]], ids=["here", "job"])
def test_the_example_of_the_core(tmp_path: Path, example_url: str, more: list[str]) -> None:
    """The engine runs here or as a job, and another computer has the run and its file."""
    first, second = _computer(tmp_path / "first", example_url), tmp_path / "second"
    _skein(first, "run", "flows/count-words.skein", "--input", "text=data/poem.txt", *more)
    _computer(second, example_url)
    assert "passed" in _skein(second, "show", "last")
    _skein(second, "export", "last", "out")
    assert (second / "out/report.md").read_text() == REPORT
