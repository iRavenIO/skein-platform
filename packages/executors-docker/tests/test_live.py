"""The live test itself works: its flows run here with the stand-in in place of Docker."""

import hashlib
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

LIVE = Path(__file__).with_name("live")


def live(command: str, *words: str, **variables: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-m", "live", "-q", "-rs", str(LIVE), *words],
        env={**os.environ, "SKEIN_DOCKER_LIVE_COMMAND": command, **variables},
        cwd=LIVE.parents[3],
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_live_flows_with_the_stand_in(docker: Any) -> None:
    done = live(docker.command, "-k", "test_the_flow_of_the_tickets or first_of_three")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "6 passed" in done.stdout
    assert docker.containers() == {}
    assert [call[:2] for call in docker.calls("network")] == [
        ["network", "create"],
        ["network", "rm"],
    ]


def test_the_live_flows_with_an_image_that_was_built_for_a_project(
    docker: Any, tmp_path: Path
) -> None:
    lock = b"version = 1\n"
    (tmp_path / "uv.lock").write_bytes(lock)
    (tmp_path / "skein.toml").write_text(
        '[executors]\norder = ["box"]\n\n[executors.box]\ntype = "docker"\n'
        'options = { image = "shop:1" }\n'
    )
    docker.images({"shop:1": {"env": {"SKEIN_LOCK_HASH": hashlib.sha256(lock).hexdigest()}}})
    done = live(
        docker.command,
        "-k",
        "test_the_flow_of_the_tickets or first_of_three",
        SKEIN_DOCKER_LIVE_PROJECT=str(tmp_path),
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "6 passed" in done.stdout
    assert docker.containers() == {}
    made = [call[call.index("--name") + 1] for call in docker.calls("run")]
    assert made and all(name.startswith("skein-test-") for name in made)


def test_the_live_test_says_why_it_is_skipped(docker: Any) -> None:
    docker.switch("down")
    done = live(docker.command)
    assert done.returncode == 0 and "passed" not in done.stdout
    assert f"no answer from {docker.command}" in done.stdout.replace("\n", "")
