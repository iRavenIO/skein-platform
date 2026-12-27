"""Whole runs with the store: `project/`, with one line that shares only the bucket."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from skein import Skein

PROJECT = Path(__file__).with_name("project")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(PROJECT, tmp_path / "bakery", ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path / "bakery"


def settings(s3: Any) -> dict[str, str]:
    start = "SKEIN_DRIVERS__STORAGE__"
    return {
        f"{start}ENDPOINT_URL": s3.url,
        f"{start}REGION": "us-east-1",
        f"{start}ADDRESSING_STYLE": "path",
        f"{start}ACCESS_KEY_ID": s3.settings["access_key_id"],
        f"{start}SECRET_ACCESS_KEY": s3.settings["secret_access_key"],
    }


def bake(root: Path, s3: Any) -> subprocess.CompletedProcess[str]:
    program = str(Path(sys.executable).with_name("skein"))
    return subprocess.run(
        [program, "run", "flows/bake.skein", "--input", "count=4", "--input", "order=A1"],
        cwd=root,
        env={**os.environ, **settings(s3)},
        capture_output=True,
        text=True,
        timeout=100,
        check=False,
    )


def read(s3: Any, key: str) -> bytes:
    data: bytes = s3.client().get_object(Bucket="keeps", Key=key)["Body"].read()
    return data


def test_a_run_is_in_the_bucket(root: Path, s3: Any) -> None:
    done = bake(root, s3)
    assert done.returncode == 0, done.stdout + done.stderr
    keys = s3.keys("keeps")
    assert all(key.startswith("bakery/") for key in keys)
    [run_key] = [key for key in keys if key.endswith("/run.json")]
    run = run_key.removesuffix("/run.json")
    summary = json.loads(read(s3, run_key))
    assert (summary["status"], summary["returned"]) == ("passed", {"value": 12})

    segments = [key for key in keys if key.startswith(f"{run}/journal/")]
    assert segments[0] == f"{run}/journal/00000001.jsonl"
    local = root / ".runs" / Path(run).name / "journal.jsonl"
    assert b"".join(read(s3, key) for key in segments) == local.read_bytes()
    assert f"{run}/engine.lock" not in keys  # removed when the engine ended
    assert sum(key.startswith("bakery/snapshots/") for key in keys) == 1
    assert not [key for key in keys if ".skein-probe-" in key]
    assert "no conditional writes" not in done.stdout + done.stderr
    secret = s3.settings["secret_access_key"].encode()
    assert not [key for key in keys if secret in read(s3, key)]


def test_once_holds_over_two_runs(root: Path, s3: Any) -> None:
    for _ in range(2):
        done = bake(root, s3)
        assert done.returncode == 0, done.stdout + done.stderr
    keys = s3.keys("keeps")
    [record] = [key for key in keys if key.startswith("bakery/once/") and key.endswith(".json")]
    first, second = sorted(key.split("/")[1] for key in keys if key.endswith("/run.json"))
    assert json.loads(read(s3, record))["run"] == first
    assert json.loads(read(s3, f"bakery/{second}/run.json"))["returned"] == {"value": 12}


def test_a_store_without_the_condition_says_so(root: Path, s3: Any) -> None:
    config = root / "skein.toml"
    config.write_text(config.read_text().replace("s3://keeps/", "s3://ignores/"))
    done = bake(root, s3)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "no conditional writes" in done.stdout + done.stderr


def test_a_wrong_bucket_stops_the_run_before_its_first_line(
    root: Path, s3: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    config = root / "skein.toml"
    config.write_text(config.read_text().replace("s3://keeps/", "s3://nowhere/"))
    for name, value in settings(s3).items():
        monkeypatch.setenv(name, value)
    monkeypatch.chdir(root)
    run = Skein(root).run("flows/bake.skein", {"count": "4", "order": "A1"})
    assert run.exit_status == 4 and run.failure is not None
    assert "s3://nowhere/bakery/" in run.failure.message
    assert "no such bucket" in run.failure.message
