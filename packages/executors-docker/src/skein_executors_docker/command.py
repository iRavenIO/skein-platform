"""The command `docker` or `podman`: one method for each call that the executor makes."""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import IO, Any

RUN_LABEL = "skein.run"  # the id of the run
JOB_LABEL = "skein.job"  # <run id>/<folder of the job>, as in the command of the worker
ANSWER_S = 60.0  # the longest time for an answer
START_S = 1800.0  # `run` also pulls an image that is not there
# Not every "no such" means this: a daemon that is down has "connect: no such file or directory".
_GONE = re.compile(r"no such (container|object)", re.IGNORECASE)


class CommandError(RuntimeError):
    """The command failed, or gave no answer in time."""


class NotInstalled(CommandError):
    """There is no such command on this machine."""


@dataclass(frozen=True)
class Container:
    """What `inspect` says about one container. Its variables, which have secrets, are not read."""

    status: str
    exit_status: int
    out_of_memory: bool
    labels: Mapping[str, str]
    addresses: Mapping[str, str]  # network -> address; only the networks that gave one

    @classmethod
    def read(cls, data: Mapping[str, Any]) -> Container:
        state = data["State"]
        networks = (data.get("NetworkSettings") or {}).get("Networks") or {}
        return cls(
            str(state["Status"]).lower(),
            int(state.get("ExitCode") or 0),
            bool(state.get("OOMKilled")),
            data["Config"].get("Labels") or {},
            {name: item["IPAddress"] for name, item in networks.items() if item.get("IPAddress")},
        )

    @property
    def job(self) -> str | None:
        return self.labels.get(JOB_LABEL)

    @property
    def started(self) -> bool:
        """Whether its process ever ran. `configured` and `initialized` are words of Podman."""
        return self.status not in ("created", "configured", "initialized")

    @property
    def ended(self) -> bool:
        return self.status in ("exited", "dead", "stopped")


class Command:
    def __init__(self, program: str) -> None:
        self.program = program
        self.environment: Mapping[str, str] = {}  # the executor gives it

    def run(self, arguments: Sequence[str], values: Mapping[str, str]) -> None:
        """Start a container. `values` has what `-e NAME` takes from the environment."""
        self._call("run", *arguments, values=values, seconds=START_S)

    def inspect(self, names: Sequence[str]) -> dict[str, Container]:
        """The containers with these names. One that does not exist is left out."""
        done = self._ask("inspect", "--type", "container", *names)
        if done.returncode != 0 and not is_gone(done.stderr):
            raise CommandError(_reason(done.stderr))
        try:
            found = json.loads(done.stdout or "[]")
            # Docker puts a slash in front of the name, Podman does not.
            return {str(item["Name"]).lstrip("/"): Container.read(item) for item in found}
        except (ValueError, KeyError, TypeError) as error:
            raise CommandError(f"cannot read the answer of inspect: {error!r}") from error

    def logs(self, name: str, to: IO[bytes]) -> None:
        """Write the output of a container, stdout and stderr, to an open file."""
        self._call("logs", name, output=to)

    def stop(self, name: str, grace_s: int) -> None:
        """SIGTERM, and SIGKILL after the grace."""
        self._call("stop", "-t", str(grace_s), name, seconds=ANSWER_S + grace_s)

    def remove(self, name: str) -> None:
        """Remove a container with its unnamed volumes, and kill it when it still runs."""
        self._call("rm", "--force", "--volumes", name)

    def port(self, name: str, port: int) -> str | None:
        """Where a published port is reached on this machine."""
        done = self._ask("port", name, f"{port}/tcp")
        for line in done.stdout.split() if done.returncode == 0 else ():
            host, _, number = line.rpartition(":")
            if number.isdigit() and not host.startswith("["):
                return f"{'127.0.0.1' if host == '0.0.0.0' else host}:{number}"
        return None

    def _call(
        self,
        *words: str,
        values: Mapping[str, str] | None = None,
        seconds: float = ANSWER_S,
        output: IO[bytes] | None = None,
    ) -> None:
        done = self._ask(*words, values=values, seconds=seconds, output=output)
        if done.returncode != 0:
            raise CommandError(_reason(done.stderr) or f"exit status {done.returncode}")

    def _ask(
        self,
        *words: str,
        values: Mapping[str, str] | None = None,
        seconds: float = ANSWER_S,
        output: IO[bytes] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        try:
            return subprocess.run(
                [self.program, *words],
                env={**self.environment, **(values or {})},
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE if output is None else output,
                stderr=subprocess.PIPE if output is None else subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                timeout=seconds,
                check=False,
                start_new_session=True,  # Ctrl-C is for the engine, which then stops its jobs
            )
        except FileNotFoundError as error:
            raise NotInstalled(f"{self.program} is not installed, or not on the PATH") from error
        except (OSError, subprocess.SubprocessError) as error:
            raise CommandError(f"{self.program} {words[0]}: {type(error).__name__}") from error


def is_gone(text: str) -> bool:
    """Whether the command says that the container is not there."""
    return _GONE.search(text) is not None


def _reason(text: str | None) -> str:
    """The last lines that say what is wrong, without the hint to read the help."""
    lines = [line.strip() for line in (text or "").splitlines()]
    kept = [line for line in lines if line and not line.startswith(("See '", "Run '"))]
    return "; ".join(kept[-2:])[:500]
