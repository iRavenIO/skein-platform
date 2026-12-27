import tempfile
from pathlib import Path

import pytest
from skein.sdk import RemoteStore, StoreError
from skein.testing import store_contract

from skein_stores_example import ExampleRoot, ExampleStore

PLACE = tempfile.TemporaryDirectory(prefix="skein-store-")

# What the core asks of every store. Each call opens the same place.
TestExample = store_contract(lambda: ExampleStore().open(f"example://{PLACE.name}", {}))


@pytest.fixture
def root(tmp_path: Path) -> ExampleRoot:
    return ExampleStore().open(f"example://{tmp_path}/store", {})


def test_an_object_is_put_read_and_deleted(root: ExampleRoot) -> None:
    assert root.put("run/job.json", b"one")
    assert root.put("run/job.json", b"two")
    assert root.get("run/job.json") == b"two"
    root.delete("run/job.json")
    root.delete("run/job.json")
    with pytest.raises(KeyError):
        root.get("run/job.json")


def test_if_absent_writes_only_a_new_object(root: ExampleRoot) -> None:
    assert root.conditional
    assert root.put("run/engine.lock", b"first", if_absent=True)
    assert not root.put("run/engine.lock", b"second", if_absent=True)
    assert root.get("run/engine.lock") == b"first"


def test_keys_are_listed_in_order(root: ExampleRoot) -> None:
    for key in ("run/journal/00000002.jsonl", "run/journal/00000001.jsonl", "other/a"):
        root.put(key, b"")
    assert root.list("run/journal/") == ["run/journal/00000001.jsonl", "run/journal/00000002.jsonl"]
    assert root.list("missing/") == []


def test_files_are_uploaded_and_downloaded(root: ExampleRoot, tmp_path: Path) -> None:
    source, target = tmp_path / "source", tmp_path / "target"
    source.write_bytes(b"data")
    root.upload(source, "inputs/a")
    root.download("inputs/a", target)
    assert target.read_bytes() == b"data"
    with pytest.raises(KeyError):
        root.download("inputs/b", target)


@pytest.mark.parametrize("key", ["", "../a", "a/../../b", "/a"])
def test_a_key_cannot_leave_the_root(root: ExampleRoot, key: str) -> None:
    with pytest.raises(ValueError):
        root.put(key, b"")
    with pytest.raises(ValueError):
        root.get(key)


@pytest.mark.parametrize("url", ["file:///a", "example://host/a", "example:a"])
def test_another_url_is_refused(url: str) -> None:
    with pytest.raises(ValueError):
        ExampleStore().open(url, {})


def test_it_is_a_plugin_of_the_core() -> None:
    store: RemoteStore = ExampleStore()  # mypy compares the methods
    assert isinstance(store, RemoteStore)


def test_a_disk_that_refuses_is_a_store_error(root: ExampleRoot) -> None:
    root.parts.rmdir()
    with pytest.raises(StoreError, match="run/job.json"):
        root.put("run/job.json", b"one")
