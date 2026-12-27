"""Each option becomes the right argument, and a wrong one is a problem of the configuration."""

import os
from pathlib import Path
from typing import Any

import pytest
from skein import Skein
from skein.env.config import ExecutorInstance
from skein.testing.jobs import Speak

from skein_executors_docker import DockerExecutor


def command_of(bench: Any, docker: Any, executor: Any) -> list[str]:
    """The arguments of `run` for one job."""
    result = executor.wait(executor.submit(bench.job(Speak, text="hello")))
    assert result.code == 0, result.message
    (call,) = docker.calls("run")
    assert isinstance(call, list)
    return call


def values(call: list[str], flag: str) -> list[str]:
    return [call[place + 1] for place, word in enumerate(call) if word == flag]


def test_the_command_of_a_job(bench: Any, docker: Any) -> None:
    call = command_of(bench, docker, bench.executor())
    project, runs = str(bench.project.resolve()), str(bench.runs.resolve())
    assert call[:5] == ["run", "--detach", "--rm=false", "--name", "20261223-101112-ab12.1.run.1"]
    folder = "20261223-101112-ab12/steps/0001-speak/attempt-1"
    assert values(call, "--label") == ["skein.run=20261223-101112-ab12", f"skein.job={folder}"]
    assert values(call, "--mount") == [
        f"type=bind,source={runs},target={runs}",
        f"type=bind,source={project},target={project}",
    ]
    assert values(call, "--workdir") == [project]
    assert values(call, "-e") == ["SKEIN_PROJECT_ROOT"]
    worker = ["python", "-m", "skein.worker", "--store", f"file://{runs}", "--access", "direct"]
    assert call[call.index("skein-test:1") :] == ["skein-test:1", *worker, "--job", folder]


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        ({"network": "tools"}, ["--network", "tools"]),
        ({"user": "1000:1000"}, ["--user", "1000:1000"]),
        ({"cpu": "1.5"}, ["--cpus", "1.5"]),
        ({"cpu": 2}, ["--cpus", "2"]),
        ({"memory": "512m"}, ["--memory", "512m"]),
        ({"memory": "16Gi"}, ["--memory", "16g"]),
        ({"memory": "1.5 GB"}, ["--memory", "1.5gb"]),
        ({"gpus": "all"}, ["--gpus", "all"]),
        ({"gpus": 1}, ["--gpus", "1"]),
        ({"gpus": '"device=0,2"'}, ["--gpus", '"device=0,2"']),
    ],
)
def test_an_option_becomes_an_argument(
    bench: Any, docker: Any, options: dict[str, Any], expected: list[str]
) -> None:
    call = command_of(bench, docker, bench.executor(**options))
    place = call.index(expected[0])
    assert call[place : place + 2] == expected
    assert call.count(expected[0]) == 1


def test_the_settings_of_a_job_replace_the_options(bench: Any, docker: Any) -> None:
    """The core puts the options and then the settings of the line's tags into the job."""
    executor = bench.executor(cpu=1, memory="1g", network="tools")
    tagged = {**executor.config.options, "cpu": "4", "memory": "16Gi", "gpus": "all"}
    for settings in (executor.config.options, tagged, None):  # None: a job of an older core
        job = bench.job(Speak, text="hello")
        if settings is not None:
            job.options["settings"] = settings
        assert executor.wait(executor.submit(job)).code == 0
    flags = ("--network", "--cpus", "--memory", "--gpus")
    plain = [["tools"], ["1"], ["1g"], []]
    assert [[values(call, flag) for flag in flags] for call in docker.calls("run")] == [
        plain,
        [["tools"], ["4"], ["16g"], ["all"]],
        plain,
    ]


def test_no_option_no_argument(bench: Any, docker: Any) -> None:
    call = command_of(bench, docker, bench.executor())
    assert not {"--network", "--cpus", "--memory", "--gpus"} & set(call)


def test_the_files_of_a_shared_folder_belong_to_the_user_of_the_engine(
    bench: Any, docker: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 1234)
    monkeypatch.setattr(os, "getgid", lambda: 99)
    call = command_of(bench, docker, bench.executor())
    assert values(call, "--user") == ["1234:99"] and "--userns" not in call


def test_podman_keeps_the_user(bench: Any, docker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 1234)
    call = command_of(bench, docker, bench.executor(command=docker.podman))
    assert values(call, "--userns") == ["keep-id"] and "--user" not in call


def test_root_needs_no_user(bench: Any, docker: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(os, "getuid", lambda: 0)
    call = command_of(bench, docker, bench.executor())
    assert not {"--user", "--userns"} & set(call)


def test_an_image_with_the_project_and_a_shared_store(bench: Any, docker: Any) -> None:
    """`project = "image"` alone: the store is a folder, so the container must see it."""
    call = command_of(bench, docker, bench.executor(mode="image"))
    runs = str(bench.runs.resolve())
    assert values(call, "--mount") == [f"type=bind,source={runs},target={runs}"]
    assert "--workdir" not in call and values(call, "-e") == []


def test_a_folder_with_a_comma_in_its_name(tmp_path: Path, bench: Any, docker: Any) -> None:
    odd = type(bench)(tmp_path / 'a, "b": c')
    assert '"source=' in values(command_of(odd, docker, odd.executor()), "--mount")[0]


@pytest.mark.parametrize(
    ("options", "message"),
    [
        ({}, "options.image is missing"),
        ({"image": ""}, "options.image must be a text"),
        ({"image": "a", "command": "kubectl"}, "options.command must be docker or podman"),
        ({"image": "a", "command": "docker --debug"}, "options.command must be docker or podman"),
        ({"image": "-v"}, "options.image must be a text"),
        ({"image": "a", "network": 1}, "options.network must be a text"),
        ({"image": "a", "volumes": ["/:/host"]}, "options.volumes is not known"),
        ({"image": "a", "cpu": "500m"}, "options.cpu must be a number of CPUs"),
        ({"image": "a", "cpu": 0}, "options.cpu must be a number of CPUs"),
        ({"image": "a", "cpu": True}, "options.cpu must be a number of CPUs"),
        ({"image": "a", "cpu": "nan"}, "options.cpu must be a number of CPUs"),
        ({"image": "a", "memory": "much"}, "options.memory must be a size"),
        ({"image": "a", "gpus": 1.5}, "options.gpus must be"),
        ({"image": "a", "gpus": ""}, "options.gpus must be"),
    ],
)
def test_an_option_that_is_wrong(options: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        DockerExecutor(ExecutorInstance("box", "docker", options=options))


def test_what_the_type_cannot_keep_is_refused() -> None:
    options = {"image": "a"}
    with pytest.raises(ValueError, match="secrets: .* environment of the engine"):
        DockerExecutor(ExecutorInstance("box", "docker", options=options, secrets={"KEY": "a/b"}))


def test_the_settings_of_tags() -> None:
    tags: dict[str, dict[str, Any]]
    tags = {"gpu": {"gpus": 1}, "size:large": {"cpu": 4, "memory": "16g"}, "container": {}}
    DockerExecutor(ExecutorInstance("box", "docker", options={"image": "a"}, tag_settings=tags))


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"cpu": "500m"}, r"tags\.size:large\.cpu must be a number of CPUs"),
        ({"memory": "much"}, r"tags\.size:large\.memory must be a size"),
        ({"gpus": 1.5}, r"tags\.size:large\.gpus must be"),
        ({"image": "b"}, r"tags\.size:large\.image is not known; a tag sets cpu, memory, gpus"),
        ({"node_selector": {}}, r"tags\.size:large\.node_selector is not known"),
    ],
)
def test_a_setting_of_a_tag_that_is_wrong(settings: dict[str, Any], message: str) -> None:
    tags = {"size:large": settings}
    with pytest.raises(ValueError, match=message):
        DockerExecutor(ExecutorInstance("box", "docker", options={"image": "a"}, tag_settings=tags))


def test_a_project_with_a_wrong_option(tmp_path: Path) -> None:
    text = '[executors.box]\ntype = "docker"\noffers = ["container"]\n'
    (tmp_path / "skein.toml").write_text(text)
    (tmp_path / "flows").mkdir()
    (problem,) = Skein(tmp_path).registry.problems
    assert problem.code == "R005" and "executors.box: options.image is missing" in problem.message


def test_its_type_and_the_tag_it_enforces() -> None:
    assert DockerExecutor.type_name == "docker"
    assert DockerExecutor.enforces == {"container"}
