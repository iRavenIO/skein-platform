"""A stand-in for the commands `docker` and `podman`: it keeps its containers as folders and runs
the command of a container as a process of this machine.

    python fake_docker.py <docker|podman> <arguments of the real command>

FAKE_DOCKER_STATE names the folder of the state:

    calls.jsonl            the arguments of every call
    images/<tag>/          the context of an image that `build` made
    images.json            tag -> {"env": {...}, "path": [folders with modules], "broken": bool,
                                   "volume": bool}
    containers/<name>/     config.json, state.json, out, err, and tmp, the /tmp of the container
    volumes/<name>         the volume without a name that such a container got
    down                   when it is there, no command gets an answer
    no-socket              when it is there, no command finds the socket of the daemon

It takes only the flags that it knows and checks their values as Docker does. A container gets the
variables of its image and those of `-e`, and nothing else of the caller. It cannot give a folder
another path, so a mount must have the same path on both sides."""

from __future__ import annotations

import contextlib
import csv
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

STATE = Path(os.environ["FAKE_DOCKER_STATE"])
FLAGS = {"--detach", "--rm=false"}
VALUES = {
    "--name", "--label", "--mount", "--workdir", "--user", "--userns", "--network", "--cpus",
    "--memory", "--gpus", "-e", "--publish",
}  # fmt: skip
NAME = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+")
MEMORY = re.compile(r"\d+(\.\d+)?([bkmgt]|[kmgt]b|[kmgt]ib)?", re.IGNORECASE)


class Refused(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def folder(name: str) -> Path:
    return STATE / "containers" / name


def read(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text())
    return data


def write(path: Path, data: dict[str, Any]) -> None:
    part = path.with_name(f"{path.name}.{os.getpid()}")
    part.write_text(json.dumps(data))
    part.replace(path)


def options(arguments: list[str]) -> tuple[dict[str, list[str]], list[str]]:
    """The flags of `run`, and what follows them: the image and its command."""
    found: dict[str, list[str]] = {}
    rest = list(arguments)
    while rest and rest[0].startswith("-"):
        flag = rest.pop(0)
        if flag in VALUES:
            found.setdefault(flag, []).append(rest.pop(0))
        elif flag in FLAGS:
            found[flag] = []
        else:
            raise Refused(125, f"unknown flag: {flag}")
    return found, rest


def check(flavour: str, given: dict[str, list[str]]) -> None:
    if not NAME.fullmatch(given["--name"][0]):
        raise Refused(125, f"Invalid container name ({given['--name'][0]})")
    for text in given.get("--memory", []):
        if not MEMORY.fullmatch(text):
            raise Refused(125, f"invalid size: '{text}'")
    for text in given.get("--cpus", []):
        float(text)
    if "--userns" in given and flavour != "podman":
        raise Refused(125, "--userns: invalid USER mode")
    for text in given.get("--mount", []):
        fields = dict(part.split("=", 1) for part in next(csv.reader([text])))
        if fields.keys() != {"type", "source", "target"} or fields["type"] != "bind":
            raise Refused(125, f"invalid argument for --mount: {text}")
        if not Path(fields["source"]).exists():
            raise Refused(125, f"bind source path does not exist: {fields['source']}")
        if fields["source"] != fields["target"]:
            raise Refused(125, "this stand-in gives a folder no other path")


def environment(given: dict[str, list[str]], image: dict[str, Any], tmp: Path) -> dict[str, str]:
    env = {"PATH": "/usr/bin:/bin", "HOME": "/", "TMPDIR": str(tmp), **image.get("env", {})}
    env["PYTHONPATH"] = os.pathsep.join(image.get("path", []))
    for text in given.get("-e", []):
        name, equals, value = text.partition("=")
        if equals:
            env[name] = value
        elif name in os.environ:
            env[name] = os.environ[name]
    return env


def run(flavour: str, arguments: list[str]) -> None:
    given, rest = options(arguments)
    check(flavour, given)
    images, name = read(STATE / "images.json"), given["--name"][0]
    if rest[0] not in images:
        print(f"Unable to find image '{rest[0]}' locally", file=sys.stderr)
        raise Refused(125, f"Error response from daemon: pull access denied for {rest[0]}")
    here = folder(name)
    try:
        here.mkdir(parents=True)
    except FileExistsError:
        raise Refused(125, f'Conflict. The container name "/{name}" is already in use') from None
    (here / "tmp").mkdir()
    env = environment(given, images[rest[0]], here / "tmp")
    network = given.get("--network", ["bridge" if flavour == "docker" else "podman"])[0]
    config = {
        "labels": dict(text.split("=", 1) for text in given.get("--label", [])),
        "env": [f"{key}={value}" for key, value in env.items()],
        "image": rest[0],
        "command": rest[1:],
        "network": network,
        "address": "" if (STATE / "no-address").exists() else "172.17.0.5",
        "ports": {t.split(":")[-1]: t.split(":")[-2] for t in given.get("--publish", [])},
        "workdir": given.get("--workdir", ["/"])[0],
    }
    write(here / "config.json", config)
    if images[rest[0]].get("volume"):  # VOLUME in its Dockerfile
        (STATE / "volumes" / name).mkdir(parents=True)
    write(here / "state.json", {"Status": "created", "ExitCode": 0, "Pid": 0})
    if images[rest[0]].get("broken") or rest[1] != "python":
        raise Refused(127, f'exec: "{rest[1]}": executable file not found in $PATH')
    subprocess.Popen(
        [sys.executable, __file__, flavour, "supervise", str(STATE), name],
        env={**env, "FAKE_DOCKER_STATE": str(STATE)},
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    while read(here / "state.json")["Status"] == "created":
        time.sleep(0.01)
    if (STATE / "lose-the-answer").exists():  # the container runs, and the caller sees an error
        raise Refused(125, "error during connect: EOF")
    print("4f1c" * 16)


def supervise(name: str) -> None:
    """What the daemon does: start the process of a container and write how it ended."""
    here = folder(name)
    config = read(here / "config.json")
    env = {key: value for key, value in os.environ.items() if key != "FAKE_DOCKER_STATE"}
    with (here / "out").open("wb") as out, (here / "err").open("wb") as err:
        process = subprocess.Popen(
            [sys.executable, *config["command"][1:]],
            cwd=config["workdir"],
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=err,
            start_new_session=True,
        )
        write(here / "state.json", {"Status": "running", "ExitCode": 0, "Pid": process.pid})
        status = process.wait()
    code = 128 - status if status < 0 else status
    if here.exists():
        write(here / "state.json", {"Status": "exited", "ExitCode": code, "Pid": 0})


def known(flavour: str, name: str) -> Path:
    if not (folder(name) / "state.json").exists():
        text = f"No such container: {name}"
        raise Refused(1, text) if flavour == "docker" else Refused(125, f'no such object: "{name}"')
    return folder(name)


def inspect(flavour: str, names: list[str]) -> None:
    found, missing = [], None
    for name in names:
        try:
            here = known(flavour, name)
        except Refused as error:
            missing = error
            continue
        config, state = read(here / "config.json"), read(here / "state.json")
        networks = {config["network"]: {"IPAddress": config["address"]}}
        found.append(
            {
                "Id": "4f1c" * 16,
                "Name": f"/{name}" if flavour == "docker" else name,
                "State": {
                    **state,
                    "Running": state["Status"] == "running",
                    "OOMKilled": (STATE / "out-of-memory").exists(),
                },
                "Config": {"Env": config["env"], "Labels": config["labels"] or None},
                "NetworkSettings": {"Networks": networks},
            }
        )
    print(json.dumps(found))
    if missing is not None:
        raise missing


def end(here: Path, grace: float) -> None:
    state = read(here / "state.json")
    if state["Status"] != "running":
        return
    for number, seconds in ((signal.SIGTERM, grace), (signal.SIGKILL, 10.0)):
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(state["Pid"], number)
        until = time.monotonic() + seconds
        while time.monotonic() < until:
            if read(here / "state.json")["Status"] != "running":
                return
            time.sleep(0.02)


def remove(flavour: str, arguments: list[str]) -> None:
    force = "--force" in arguments
    here = known(flavour, arguments[-1])
    if read(here / "state.json")["Status"] == "running":
        if not force:
            raise Refused(1, "cannot remove container: container is running")
        end(here, 0)
    shutil.rmtree(here, ignore_errors=True)
    if "--volumes" in arguments:
        shutil.rmtree(STATE / "volumes" / here.name, ignore_errors=True)


def port(flavour: str, name: str, wanted: str) -> None:
    ports = read(known(flavour, name) / "config.json")["ports"]
    if wanted.removesuffix("/tcp") not in ports:
        raise Refused(1, f"no public port '{wanted}' published for {name}")
    print(f"0.0.0.0:{ports[wanted.removesuffix('/tcp')]}\n[::]:49153")


def logs(flavour: str, name: str) -> None:
    here = known(flavour, name)
    sys.stdout.buffer.write((here / "out").read_bytes() if (here / "out").exists() else b"")
    sys.stderr.buffer.write((here / "err").read_bytes() if (here / "err").exists() else b"")


def build(tag: str, context: str) -> None:
    """Of a Dockerfile only COPY, ENV, and FROM with an image that is there: a copied folder keeps
    its place in a copy of the context, and a variable that names one names that place."""
    inside = STATE / "images" / tag
    shutil.copytree(context, inside)
    images = read(STATE / "images.json")
    places: dict[str, str] = {}
    env: dict[str, str] = {}
    for line in (inside / "Dockerfile").read_text().splitlines():
        word, _, rest = line.partition(" ")
        if word == "FROM":
            env = dict(images.get(rest, {}).get("env", {}))
        elif word == "COPY":
            source, target = rest.split()
            places[target] = str(inside / source)
        elif word == "ENV":
            name, value = rest.split("=", 1)
            env[name] = places.get(value, value)
    # Nothing outside this machine shall reach what a test starts.
    env["SKEIN_LIVE_HOST"] = "127.0.0.1"
    image = {"path": [env.pop("PYTHONPATH")], "env": env}
    write(STATE / "images.json", {**images, tag: image})


def listed(wanted: str) -> None:
    for path in sorted(STATE.glob("containers/*/config.json")):
        if f"network={read(path)['network']}" == wanted:
            print(path.parent.name)


def main(flavour: str, command: str, arguments: list[str]) -> None:
    if command == "supervise":
        return supervise(arguments[1])
    with (STATE / "calls.jsonl").open("a") as stream:
        stream.write(json.dumps([command, *arguments]) + "\n")
    if (STATE / "down").exists():
        raise Refused(1, "Cannot connect to the Docker daemon. Is the docker daemon running?")
    if (STATE / "no-socket").exists():
        text = "dial unix /var/run/docker.sock: connect: no such file or directory"
        raise Refused(1, text)
    if command == "run":
        run(flavour, arguments)
    elif command == "inspect" and arguments[:2] == ["--type", "container"]:
        inspect(flavour, arguments[2:])
    elif command == "logs":
        logs(flavour, *arguments)
    elif command == "stop" and arguments[0] == "-t":
        end(known(flavour, arguments[2]), float(arguments[1]))
    elif command == "rm":
        remove(flavour, arguments)
    elif command == "version" or (command in ("network", "image") and len(arguments) == 2):
        print(flavour)  # there is nothing to make or to remove
    elif command == "build" and arguments[0] == "--tag":
        build(arguments[1], arguments[2])
    elif command == "ps" and arguments[:2] == ["--all", "--filter"]:
        listed(arguments[2])
    elif command == "port":
        port(flavour, *arguments)
    else:
        raise Refused(125, f"unknown command: {flavour} {command} {arguments}")


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2], sys.argv[3:])
    except Refused as error:
        print(f"{sys.argv[1]}: {error}", file=sys.stderr)
        sys.exit(error.status)
