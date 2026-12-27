"""The live test itself works: it runs here against the server of the tests."""

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

LIVE = Path(__file__).with_name("live")


def live(url: str, *words: str) -> subprocess.CompletedProcess[str]:
    keys = {"SKEIN_S3_TEST_KEY": "test-key", "SKEIN_S3_TEST_SECRET": "test-secret-0123456789"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-m", "live", "-q", "-rs", str(LIVE), *words],
        env={**os.environ, **keys, "SKEIN_S3_TEST_URL": url},
        cwd=LIVE.parents[3],
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(("path", "conditional"), [("", True), ("/ignores/some/place", False)])
def test_the_live_test_with_the_server_of_the_tests(s3: Any, path: str, conditional: bool) -> None:
    buckets = s3.client().list_buckets()["Buckets"]
    done = live(s3.url + path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "skipped" not in done.stdout
    assert f"conditional = {conditional}" in done.stdout
    assert "22 passed" in done.stdout  # the contract, the question, and two runs of the example
    assert s3.client().list_buckets()["Buckets"] == buckets
    assert s3.keys("ignores") == []


def test_the_live_test_says_why_it_is_skipped() -> None:
    done = live("")
    assert done.returncode == 0 and "passed" not in done.stdout
    assert "SKEIN_S3_TEST_URL is not set" in done.stdout.replace("\n", "")
