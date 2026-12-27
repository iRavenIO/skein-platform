"""What the contract suite does not ask: containers that do not start, a command that does not
answer, what is left behind, and what must not be seen."""

import dataclasses
import json
import subprocess
import sys
import time
from typing import Any

import pytest
from skein.testing.jobs import Reveal, Sleep, Speak, Vanish

from skein_executors_docker import executor as module

SECRET = "PRIVATE_TOKEN"
VALUE = "s3cr3t-of-the-test"


def with_secret(bench: Any, name: str = SECRET) -> Any:
    bench.environment[name] = VALUE
    job = bench.job(Reveal, name=name)
    return dataclasses.replace(job, env={name: name}, secret_names=[name])


def test_a_secret_is_in_no_argument_and_no_file(bench: Any, docker: Any) -> None:
    executor = bench.executor()
    handle = executor.submit(with_secret(bench))
    assert executor.wait(handle).outputs["length"] == len(VALUE)
    (call,) = docker.calls("run")
    assert [call[place + 1] for place, word in enumerate(call) if word == "-e"][0] == SECRET
    assert VALUE not in json.dumps(docker.calls())
    assert VALUE not in "\n".join(executor.logs(handle))
    files = [path for path in bench.project.rglob("*") if path.is_file()]
    assert files and not [path for path in files if VALUE.encode() in path.read_bytes()]


def test_a_secret_is_not_in_the_message_of_a_failed_start(bench: Any, docker: Any) -> None:
    executor = bench.executor(image="broken:1")
    result = executor.wait(executor.submit(with_secret(bench)))
    assert result.reason == "error" and VALUE not in (result.message or "")


def test_a_variable_that_is_not_set_is_not_passed(bench: Any, docker: Any) -> None:
    job = dataclasses.replace(bench.job(Reveal, name="ABSENT_HERE"), env={"ABSENT_HERE": "ABSENT"})
    executor = bench.executor()
    assert executor.wait(executor.submit(job)).outputs["length"] == 0
    assert "ABSENT" not in docker.calls("run")[0]


def test_the_image_keeps_its_own_path(bench: Any, docker: Any) -> None:
    """The PATH of the engine's machine would hide the programs of the image."""
    job = bench.job(Reveal, name="PATH")
    job = dataclasses.replace(job, env={"PATH": "PATH", "HOME": "HOME"})
    executor = bench.executor()
    result = executor.wait(executor.submit(job))
    assert result.outputs["length"] == len("/usr/bin:/bin")
    assert "PATH" not in docker.calls("run")[0]


def test_the_missing_secrets(bench: Any) -> None:
    bench.environment[SECRET] = VALUE
    assert bench.executor().check_secrets([SECRET, "NOT_THERE"]) == ["NOT_THERE"]


def test_nothing_is_left_after_the_result(bench: Any, docker: Any) -> None:
    executor = bench.executor()
    for job in (bench.job(Speak, text="a"), bench.job(Vanish), bench.job(Sleep, 0.5, seconds=60.0)):
        executor.wait(executor.submit(job))
    executor.cancel(executor.submit(bench.job(Sleep, seconds=60.0)))
    assert docker.containers() == {}


def test_the_volumes_of_an_image_go_with_its_container(bench: Any, docker: Any) -> None:
    docker.images({"skein-test:1": {"volume": True}})
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    assert docker.volumes() == [handle.locator]
    executor.cancel(handle)
    executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert docker.volumes() == []


def test_an_image_that_is_not_there(bench: Any, docker: Any) -> None:
    executor = bench.executor(image="nowhere:1")
    job = bench.job(Speak, text="a")
    result = executor.wait(executor.submit(job))
    assert (result.code, result.reason) == (1, "error")
    assert (
        "did not start" in result.message and "pull access denied for nowhere:1" in result.message
    )
    assert executor.read_result(job) == result


def test_an_image_without_python(bench: Any, docker: Any) -> None:
    executor = bench.executor(image="broken:1")
    result = executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert result.reason == "error" and "executable file not found" in result.message
    assert docker.containers() == {}


def test_a_command_that_is_not_installed(bench: Any, tmp_path: Any) -> None:
    executor = bench.executor(command=str(tmp_path / "nowhere" / "docker"))
    result = executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert result.reason == "error" and "is not installed" in result.message


def test_a_start_whose_answer_is_lost(bench: Any, docker: Any) -> None:
    """The container runs although `run` failed. It must not run twice."""
    docker.switch("lose-the-answer")
    executor = bench.executor()
    result = executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert result.code == 0 and len(docker.calls("run")) == 1


def test_a_start_of_which_nothing_is_known(bench: Any, docker: Any) -> None:
    docker.switch("down")
    executor = bench.executor()
    result = executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert result.reason == "crashed" and "Is the docker daemon running?" in result.message


def test_a_job_that_another_engine_started(bench: Any, docker: Any) -> None:
    job = bench.job(Sleep, seconds=1.0)
    bench.executor().submit(job)
    again = bench.executor()
    assert again.wait(again.submit(job)).outputs == {"slept": 1.0}
    assert docker.containers() == {}
    log = (bench.store.root / "steps/0001-sleep/attempt-1/result.json").read_text()
    assert '"code": 0' in log


def test_an_attempt_that_runs_again(bench: Any, docker: Any) -> None:
    """After a resume the same attempt has a new folder, and the name of the old container."""
    first = bench.job(Vanish)
    bench.executor().submit(first)
    name = "20261223-101112-ab12.1.run.1"
    while docker.containers() != {name: "exited"}:
        time.sleep(0.02)
    second = dataclasses.replace(
        bench.job(Speak, text="again"),
        job_id=first.job_id,
        options={"logdir": "steps/0001-vanish/attempt-1-r1"},
    )
    executor = bench.executor()
    assert executor.wait(executor.submit(second)).outputs["text"] == "again"


def test_a_container_of_somebody_else_with_that_name(bench: Any, docker: Any) -> None:
    name = "20261223-101112-ab12.1.run.1"
    words = [docker.command, "run", "--detach", "--name", name, "skein-test:1", "python", "-c"]
    subprocess.run([*words, "import time; time.sleep(60)"], check=True, capture_output=True)
    executor = bench.executor()
    result = executor.wait(executor.submit(bench.job(Speak, text="a")))
    assert result.reason == "error" and "already in use" in result.message
    assert docker.containers() == {name: "running"}
    assert executor.find(f"{bench.info.run_id}/1/run/1") is None


def test_the_same_id_with_other_data(bench: Any) -> None:
    executor, job = bench.executor(), bench.job(Speak, text="a")
    handle = executor.submit(job)
    with pytest.raises(ValueError, match="different data"):
        executor.submit(dataclasses.replace(job, params={"text": "b"}))
    executor.wait(handle)
    with pytest.raises(ValueError, match="another run"):
        executor.submit(dataclasses.replace(job, run_id="other"))


def test_a_container_that_somebody_removed(bench: Any, docker: Any) -> None:
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    subprocess.run([docker.command, "rm", "--force", handle.locator], check=True)
    result = executor.wait(handle)
    assert result.reason == "crashed" and "is gone" in result.message


def test_a_container_that_was_killed(bench: Any, docker: Any) -> None:
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    docker.kill(handle.locator)
    result = executor.wait(handle)
    assert result.reason == "crashed" and "exit status 137" in result.message
    docker.switch("out-of-memory")
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    docker.kill(handle.locator)
    assert "memory" in executor.wait(handle).message


def test_a_command_that_stops_to_answer(
    bench: Any, docker: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=1.0))
    docker.switch("down")
    assert executor.wait_any([handle], 0.3) is None
    docker.switch("down", on=False)
    assert executor.wait(handle).code == 0  # a short silence changes nothing

    monkeypatch.setattr(module, "SILENCE_S", 0.3)
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    docker.switch("down")
    result = executor.wait(handle)
    assert result.reason == "crashed" and "does not answer" in result.message
    assert handle.locator in result.message


def test_find_says_when_it_cannot_know(bench: Any, docker: Any) -> None:
    """`None` would say that the job does not run, and the engine would start it again."""
    docker.switch("down")
    with pytest.raises(RuntimeError, match="Is the docker daemon running"):
        bench.executor().find(f"{bench.info.run_id}/1/run/1")


def test_a_socket_that_is_not_there_is_not_a_container_that_is_gone(
    bench: Any, docker: Any
) -> None:
    """The error has "no such file or directory", and the job may still run."""
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=1.0))
    docker.switch("no-socket")
    with pytest.raises(RuntimeError, match="no such file or directory"):
        bench.executor().find(handle.job_id)
    assert executor.wait_any([handle], 0.3) is None
    docker.switch("no-socket", on=False)
    assert executor.wait(handle).code == 0


def test_a_job_that_ended_while_no_engine_ran(bench: Any, docker: Any) -> None:
    job = bench.job(Vanish)
    handle = bench.executor().submit(job)
    while docker.containers() != {handle.locator: "exited"}:
        time.sleep(0.02)
    again = bench.executor()
    found = again.find(job.job_id)
    assert found is not None and again.wait(found).reason == "crashed"
    assert docker.containers() == {} and again.find(job.job_id) is None


def test_the_output_is_in_the_log_of_the_step(bench: Any) -> None:
    executor = bench.executor()
    handle = executor.submit(bench.job(Speak, text="hello from the step"))
    executor.wait(handle)
    log = bench.store.root / "steps/0001-speak/attempt-1/step.log"
    assert "hello from the step" in log.read_text()


def test_the_log_of_a_job_that_runs(bench: Any, docker: Any) -> None:
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    path = docker.state / "containers" / handle.locator / "out"
    path.write_text("one\ntwo\n")
    assert list(executor.logs(handle)) == ["one", "two"]
    executor.cancel(handle)


def test_the_address(bench: Any, docker: Any) -> None:
    def address(**options: Any) -> str | None:
        executor = bench.executor(**options)
        handle = executor.submit(bench.job(Sleep, seconds=60.0))
        found: str | None = executor.address(handle, 8080)
        executor.cancel(handle)
        assert executor.address(handle, 8080) is None
        return found

    assert address() == "172.17.0.5:8080"
    assert address(network="tools") == "172.17.0.5:8080"
    assert address(network="host") == "127.0.0.1:8080"
    assert address(network="none") is None
    docker.switch("no-address")
    assert address() is None


def test_the_address_is_the_published_port(bench: Any, docker: Any) -> None:
    """Where a container has no address, as with Podman without root."""
    docker.switch("no-address")
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    path = docker.state / "containers" / handle.locator / "config.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "ports": {"8080": "49153"}}))
    assert executor.address(handle, 8080) == "127.0.0.1:49153"
    executor.cancel(handle)


def test_ctrl_c_does_not_reach_the_command(bench: Any, docker: Any) -> None:
    """The engine stops its jobs itself after Ctrl-C: `docker stop` must not die with it."""
    code = "import os, sys; sys.stderr.write(str(os.getsid(0) == os.getpid())); sys.exit(1)"
    program = docker.state.parent / "session" / "docker"
    program.parent.mkdir()
    program.write_text(f"#!/bin/sh\nexec {sys.executable} -c '{code}'\n")
    program.chmod(0o755)
    result = bench.executor(command=str(program)).submit(bench.job(Speak, text="a")).result
    assert "True" in result.message


def test_two_failures_far_apart_are_no_long_silence(
    bench: Any, docker: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(module, "SILENCE_S", 0.3)
    monkeypatch.setattr(module, "POLL_S", (0.01, 0.05))
    executor = bench.executor()
    handle = executor.submit(bench.job(Sleep, seconds=60.0))
    docker.switch("down")
    assert executor.wait_any([handle], 0) is None
    time.sleep(0.5)  # nobody asks in this time, so nothing is known of it
    assert executor.wait_any([handle], 0) is None
    docker.switch("down", on=False)
    executor.cancel(handle)
