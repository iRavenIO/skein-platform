"""The records of `ONCE` when an answer was lost or a line was skipped. Each test does the same
runs twice, with the runs in a folder and in the bucket: the records must be the same."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from skein import Skein

DRIVER = '''from pathlib import Path

from skein import Driver, capability
from skein.sdk import DriverError


class Mail(Driver):
    """Sends messages, and never hears whether they arrived."""

    @capability()
    def send(self, text: str) -> str:
        """Send a message."""
        with Path("sent.txt").open("a") as stream:
            stream.write(text + "\\n")
        raise DriverError("no answer in time", kind="timeout")
'''
STEPS = '''from pathlib import Path

from skein import Result, Skip, otherwise, then


@then("a mail goes to {who}", drivers={"mail": ["send"]}, outputs={"id": str})
def mail(ctx, who):
    """Send a message."""
    return Result(0, outputs={"id": ctx.drivers.mail.send(who)})


@otherwise("the mail is looked up", outputs={"id": str}, retry=None)
def looked_up(ctx):
    """Do what the file `answer` says."""
    answer = Path("answer").read_text()
    if answer == "skip":
        return Skip("nobody needs it")
    if answer == "missing":
        return Result.fail("not found")
    return Result(0, outputs={"id": answer})
'''
FLOW = """FLOW: Send one mail

  THEN a mail goes to {input.who}
    AS [sent]
    ONCE for the customer {input.who}
    OTHERWISE the mail is looked up
"""
CONFIG = '[project]\nname = "post"\n\n[drivers.mail]\nuse = "mails:Mail"\n'
STORE = """
[drivers.storage]
use = "skein_drivers_s3:S3Files"

[store]
url = "s3://keeps/post"
binding = "storage"
"""
CHANGES = ("at", "run", "job")  # other in each run
PLACES = ("folder", "bucket")

Record = dict[str, Any]


class Post:
    """One project whose runs are in a folder or in the bucket."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def send(self, answer: str) -> str:
        """Run the flow, with this answer to the look-up. The status of the run."""
        (self.root / "answer").write_text(answer)
        run = Skein(self.root).run("flows/mail.skein", {"who": "ann"}, executor="inline")
        return str(run.status)

    def record(self) -> Record:
        [found] = Skein(self.root).once_records()
        return {name: value for name, value in found.items() if name not in CHANGES}

    @property
    def sent(self) -> list[str]:
        return (self.root / "sent.txt").read_text().splitlines()


@pytest.fixture
def post(tmp_path: Path, s3: Any, monkeypatch: pytest.MonkeyPatch) -> Callable[[str], Post]:
    for name in ("endpoint_url", "region", "addressing_style", "access_key_id"):
        monkeypatch.setenv(f"SKEIN_DRIVERS__STORAGE__{name.upper()}", s3.settings[name])
    secret = s3.settings["secret_access_key"]
    monkeypatch.setenv("SKEIN_DRIVERS__STORAGE__SECRET_ACCESS_KEY", secret)

    def build(place: str) -> Post:
        root = tmp_path / place
        files = {"mails.py": DRIVER, "steps/post.py": STEPS, "flows/mail.skein": FLOW}
        files["skein.toml"] = CONFIG + (STORE if place == "bucket" else "")
        for name, text in files.items():
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        monkeypatch.chdir(root)
        return Post(root)

    return build


def in_bucket(s3: Any) -> Record:
    """The one record, as it is in the bucket."""
    [key] = [key for key in s3.keys("keeps") if key.startswith("post/once/")]
    found: Record = json.loads(s3.client().get_object(Bucket="keeps", Key=key)["Body"].read())
    return found


def test_a_lost_answer_stays_lost_until_it_is_found(post: Callable[[str], Post], s3: Any) -> None:
    seen = []
    for place in PLACES:
        one = post(place)
        assert [one.send("missing"), one.send("missing")] == ["failed", "failed"]
        lost = one.record()
        assert (lost["state"], lost["lost"], lost["outputs"]) == ("started", True, {})
        if place == "bucket":
            assert in_bucket(s3)["lost"] is True
        assert one.send("id-7") == "passed"
        found = one.record()
        assert (found["state"], found["outputs"]) == ("done", {"id": "id-7"})
        assert "lost" not in found
        assert one.sent == ["ann"]  # no later run sent it again
        seen.append((lost, found))
    assert seen[0] == seen[1]


def test_a_skipped_line_stays_skipped(post: Callable[[str], Post], s3: Any) -> None:
    seen = []
    for place in PLACES:
        one = post(place)
        # The second run would fail if it did the line or its `OTHERWISE` again.
        assert [one.send("skip"), one.send("missing")] == ["passed", "passed"]
        assert one.sent == ["ann"]
        seen.append(one.record())
    assert (seen[0]["state"], seen[0]["skipped"], seen[0]["outputs"]) == ("done", True, {})
    assert seen[0] == seen[1]
    assert in_bucket(s3)["skipped"] is True


def test_a_person_says_that_it_was_done(post: Callable[[str], Post], s3: Any) -> None:
    seen = []
    for place in PLACES:
        one = post(place)
        assert one.send("missing") == "failed"
        [said] = Skein(one.root).done_once(one.record()["hash"])
        assert (said["state"], said["skipped"]) == ("done", True)
        assert "lost" not in one.record()
        assert one.send("missing") == "passed" and one.sent == ["ann"]
        seen.append(one.record())
    assert seen[0] == seen[1]
    assert in_bucket(s3)["skipped"] is True
