"""What `S3Store` promises beside the contract: URLs, the condition, large files, errors."""

from collections.abc import Callable
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any

import pytest
from skein.sdk import RemoteStore, StoreError

from skein_stores_s3 import S3Root, S3Store
from skein_stores_s3 import store as module

Open = Callable[..., S3Root]
SECRET = "test-secret-0123456789"


@pytest.fixture(autouse=True)
def quick(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(module, "PATIENCE_S", 0.5)
    monkeypatch.setattr(module, "FIRST_PAUSE_S", 0.01)


# ---- the plugin and its URLs -----------------------------------------------------------------


def test_it_is_a_plugin_of_the_core() -> None:
    store: RemoteStore = S3Store()  # mypy compares the methods
    assert isinstance(store, RemoteStore) and store.scheme == "s3"
    [entry] = entry_points(group="skein.stores", name="s3")
    assert entry.load() is S3Store


@pytest.mark.parametrize(
    ("url", "key"),
    [
        ("s3://keeps", "run/a"),
        ("s3://keeps/", "run/a"),
        ("s3://keeps/team/shop", "team/shop/run/a"),
        ("s3://keeps/team/shop/", "team/shop/run/a"),
        ("s3://keeps/what?#50%", "what?#50%/run/a"),
    ],
)
def test_keys_are_below_the_prefix(s3: Any, open_root: Open, url: str, key: str) -> None:
    root = open_root(url)
    root.put("run/a", b"")
    assert s3.keys("keeps") == [key]
    assert root.list("run") == ["run/a"] == root.list("")


def test_a_prefix_is_a_folder(open_root: Open) -> None:
    open_root("s3://keeps/shop-2").put("run/a", b"")
    assert open_root("s3://keeps/shop").list("") == []


def test_the_folder_object_of_a_console_is_no_key(s3: Any, open_root: Open) -> None:
    s3.client().put_object(Bucket="keeps", Key="runs/", Body=b"")
    assert open_root().list("") == []


@pytest.mark.parametrize(
    "url", ["s3://", "s3:///runs", "file:///a", "s3:a", "s3://keeps/a//b", "s3://keeps/../b"]
)
def test_a_wrong_url(url: str) -> None:
    with pytest.raises(StoreError, match="s3://bucket/prefix"):
        S3Store().open(url, {})


@pytest.mark.parametrize("key", ["", "../a", "a/../../b", "/a", "a/", "a//b", "./a"])
def test_a_key_cannot_leave_the_prefix(open_root: Open, tmp_path: Path, key: str) -> None:
    root = open_root()
    (tmp_path / "a").write_bytes(b"")
    calls: list[Callable[[], object]] = [
        lambda: root.put(key, b""),
        lambda: root.get(key),
        lambda: root.delete(key),
        lambda: root.download(key, tmp_path / "b"),
        lambda: root.upload(tmp_path / "a", key),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="not a key"):
            call()


# ---- the condition ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("bucket", "conditional"),
    [("keeps", True), ("versioned", True), ("ignores", False), ("refuses", False)],
)
def test_whether_a_store_is_conditional(
    s3: Any, open_root: Open, bucket: str, conditional: bool
) -> None:
    root = open_root(f"s3://{bucket}/runs")
    assert s3.calls == []  # to open it costs no request
    assert root.conditional is conditional
    assert root.put("run/lock", b"one", if_absent=True) is True
    assert root.put("run/lock", b"two", if_absent=True) is False
    assert root.get("run/lock") == b"one"
    probes = [call for call in s3.calls if ".skein-probe-" in call[1]]
    assert [method for method, *_ in probes] == ["PUT", "PUT", "DELETE"]  # found once
    assert s3.keys(bucket) == ["runs/run/lock"]


def test_the_probe_does_not_guess(s3: Any, open_root: Open) -> None:
    root = open_root()
    s3.fail("PUT", 403, "AccessDenied")
    with pytest.raises(StoreError, match="AccessDenied"):
        _ = root.conditional
    s3.client().delete_bucket(Bucket="refuses")
    try:
        with pytest.raises(StoreError, match="no such bucket"):
            _ = open_root("s3://refuses/runs").conditional
    finally:
        s3.client().create_bucket(Bucket="refuses")
    assert root.conditional is True


@pytest.mark.parametrize("theirs", [False, True])
def test_a_put_whose_answer_was_lost(s3: Any, open_root: Open, theirs: bool) -> None:
    """The second request finds an object. It is ours when it has our bytes."""
    root = open_root()
    assert root.conditional
    if theirs:
        root.put("run/lock", b"theirs")
    s3.fail("PUT", 500, "InternalError", done=True)
    assert root.put("run/lock", b"ours", if_absent=True) is not theirs
    assert root.get("run/lock") == (b"theirs" if theirs else b"ours")


def test_the_same_bytes_of_another_writer(open_root: Open) -> None:
    root = open_root()
    assert root.put("run/lock", b"same", if_absent=True) is True
    assert root.put("run/lock", b"same", if_absent=True) is False


def test_two_writers_at_one_moment(s3: Any, open_root: Open) -> None:
    """AWS answers 409 when another request on the key is not decided yet: ask again."""
    root = open_root()
    assert root.conditional
    s3.fail("PUT", 409, "ConditionalRequestConflict")
    assert root.put("run/lock", b"one", if_absent=True) is True


# ---- large files -----------------------------------------------------------------------------


@pytest.mark.parametrize(("size", "parts"), [(5 << 20, 0), ((5 << 20) + 1, 2), (11 << 20, 3)])
def test_a_large_file_goes_in_parts(
    s3: Any, open_root: Open, tmp_path: Path, size: int, parts: int
) -> None:
    root, path = open_root(multipart_chunk_mb=5), tmp_path / "large"
    path.write_bytes(b"x" * size)
    root.upload(path, "run/large")
    assert sum("partNumber" in query for _, _, query in s3.calls) == parts
    root.download("run/large", tmp_path / "copy")
    assert (tmp_path / "copy").stat().st_size == size


def test_an_upload_that_fails_leaves_no_parts(s3: Any, open_root: Open, tmp_path: Path) -> None:
    root, path = open_root(multipart_chunk_mb=5), tmp_path / "large"
    path.write_bytes(b"x" * (6 << 20))
    s3.fail("PUT", 403, "AccessDenied")
    with pytest.raises(StoreError, match="AccessDenied"):
        root.upload(path, "run/large")
    assert "Uploads" not in s3.client().list_multipart_uploads(Bucket="keeps")
    assert s3.keys("keeps") == []


def test_a_file_that_is_gone_is_no_store_error(open_root: Open, tmp_path: Path) -> None:
    """The core asks for exactly this: a file may be there for a moment only."""
    with pytest.raises(FileNotFoundError):
        open_root().upload(tmp_path / "none", "run/a")


def test_a_download_that_finds_nothing_changes_nothing(open_root: Open, tmp_path: Path) -> None:
    (tmp_path / "a").write_bytes(b"before")
    with pytest.raises(KeyError):
        open_root().download("run/none", tmp_path / "a")
    assert (tmp_path / "a").read_bytes() == b"before"


def test_a_download_that_breaks_off_leaves_nothing(
    open_root: Open, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken:
        def __enter__(self) -> None: ...

        def __exit__(self, *_: object) -> None: ...

        def iter_chunks(self, size: int) -> Any:
            yield b"half"
            raise OSError("the connection broke")

    root = open_root()
    monkeypatch.setattr(root.client, "get_object", lambda **_: {"Body": Broken()})
    (tmp_path / "a").write_bytes(b"before")
    with pytest.raises(OSError, match="broke"):
        root.download("run/big", tmp_path / "a")
    assert (tmp_path / "a").read_bytes() == b"before"
    assert [path.name for path in tmp_path.iterdir()] == ["a"]


def test_a_probe_that_cannot_be_removed_still_answers(s3: Any, open_root: Open) -> None:
    s3.fail("DELETE", 403, "AccessDenied")
    assert open_root().conditional is True


# ---- errors ----------------------------------------------------------------------------------


def every_call(root: S3Root, folder: Path) -> list[tuple[str, Callable[[], object]]]:
    (folder / "a").write_bytes(b"data")
    return [
        ("GET", lambda: root.get("run/a")),
        ("PUT", lambda: root.put("run/a", b"data")),
        ("GET", lambda: root.list("run/")),
        ("DELETE", lambda: root.delete("run/b")),
        ("GET", lambda: root.download("run/a", folder / "b")),
        ("PUT", lambda: root.upload(folder / "a", "run/a")),
    ]


@pytest.mark.parametrize(
    ("status", "code"), [(503, "SlowDown"), (500, "InternalError"), (400, "RequestTimeout")]
)
def test_a_store_that_is_busy_is_asked_again(
    s3: Any,
    open_root: Open,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    status: int,
    code: str,
) -> None:
    monkeypatch.setattr(module, "PATIENCE_S", 15.0)  # a slow machine must not end the tries
    root = open_root()
    root.put("run/a", b"data")
    for method, call in every_call(root, tmp_path):
        s3.fail(method, status, code)
        s3.fail(method, status, code)
        call()
        assert s3.faults == []
    assert root.get("run/a") == b"data" == (tmp_path / "b").read_bytes()


def test_a_refusal_is_a_store_error_at_once(s3: Any, open_root: Open, tmp_path: Path) -> None:
    root = open_root()
    root.put("run/a", b"data")
    for method, call in every_call(root, tmp_path):
        s3.fail(method, 403, "AccessDenied")
        s3.calls.clear()
        with pytest.raises(StoreError, match="s3://keeps/runs/run/.*AccessDenied: why") as error:
            call()
        assert len(s3.calls) == 1
        assert SECRET not in str(error.value)


def test_no_such_bucket_is_not_a_missing_object(open_root: Open, tmp_path: Path) -> None:
    for _, call in every_call(open_root("s3://nowhere/runs"), tmp_path):
        with pytest.raises(StoreError, match="s3://nowhere/runs/.*no such bucket"):
            call()


def test_a_store_that_is_away(open_root: Open, tmp_path: Path) -> None:
    for _, call in every_call(open_root(endpoint_url="http://127.0.0.1:9"), tmp_path):
        with pytest.raises(StoreError, match="the connection failed"):
            call()


def test_wrong_settings(open_root: Open) -> None:
    with pytest.raises(StoreError, match="s3://keeps/runs: the S3 settings are wrong"):
        open_root(endpoint_url="no address")


def test_without_a_key(s3: Any) -> None:
    root = S3Store().open("s3://keeps/runs", {"endpoint_url": s3.url})
    with pytest.raises(StoreError, match="no key: set access_key_id"):
        root.get("run/a")
