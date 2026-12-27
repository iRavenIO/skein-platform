"""The live test itself works: it runs here against the receiver of the tests."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

LIVE = Path(__file__).with_name("live")


def live(endpoint: str) -> subprocess.CompletedProcess[str]:
    given = {"SKEIN_OTLP_TEST_ENDPOINT": endpoint, "SKEIN_OTLP_TEST_HEADERS": "x-key=live-9x7"}
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-m", "live", "-q", "-rs", str(LIVE)],
        env={**os.environ, **given},
        cwd=LIVE.parents[3],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_live_test_with_the_receiver_of_the_tests(receiver: Any) -> None:
    done = live(receiver.url)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "skipped" not in done.stdout and "8 passed" in done.stdout
    trace = done.stdout.split("trace ")[1].split()[0]
    assert len([span for span in receiver.spans() if span["traceId"] == trace]) == 6
    assert {got.headers["x-key"] for got in receiver.got} == {"live-9x7"}


def test_the_live_test_says_why_it_is_skipped() -> None:
    done = live("")
    assert done.returncode == 0 and "passed" not in done.stdout
    assert "SKEIN_OTLP_TEST_ENDPOINT is not set" in done.stdout.replace("\n", "")
