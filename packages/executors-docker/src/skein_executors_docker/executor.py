"""The executor: each job is one container."""

from __future__ import annotations

import contextlib
import csv
import io
import json
import os
import re
import tempfile
import time
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from skein.env.config import ExecutorInstance
from skein.executors.base import BaseExecutor
from skein.model.job import RunInfo, StepJob
from skein.model.protocols import Handle
from skein.model.result import Result
from skein.model.serialize import from_json

from skein_executors_docker.command import (
    JOB_LABEL,
    RUN_LABEL,
    Command,
    CommandError,
    Container,
    NotInstalled,
    is_gone,
)
from skein_executors_docker.options import Options, check_tag

POLL_S = (0.1, 1.0)  # how often `wait_any` asks: at first, and at most
SILENCE_S = 30.0  # how long the command may fail to answer before its jobs are given up
STOP_GRACE_S = 5
WORKER_LOG = "worker.log"  # the output of a worker with access `sync`, on this machine only
# The image has its own. Those of the engine's machine would hide its programs and folders.
OF_THE_IMAGE = frozenset({"PATH", "HOME", "TMPDIR", "PYTHONPATH"})


def container_name(job_id: str) -> str:
    """The id of the job with a dot for each slash, and a hyphen for what a name cannot have."""
    return re.sub(r"[^a-zA-Z0-9_.-]", "-", job_id.replace("/", "."))


@dataclass
class ContainerHandle:
    job: StepJob
    name: str
    started: float = field(default_factory=time.monotonic)
    result: Result | None = None

    @property
    def job_id(self) -> str:
        return self.job.job_id

    @property
    def locator(self) -> str | None:
        return self.name


class DockerExecutor(BaseExecutor):
    """Runs each job as a container of Docker or Podman, with the command of that name."""

    type_name = "docker"
    enforces = frozenset({"container"})

    def __init__(self, config: ExecutorInstance | None = None) -> None:
        super().__init__(config)
        self.options = Options.read(self.config.options)
        for tag, settings in self.config.tag_settings.items():
            check_tag(tag, settings)
        if self.config.secrets:
            raise ValueError(
                "secrets: this type takes them from the environment of the engine; "
                "remove the table and set the variables there"
            )
        self.command = Command(self.options.command)
        self.handles: dict[str, ContainerHandle] = {}
        self.silent_since: float | None = None
        self.failed_at = 0.0  # when the command last failed to answer

    def prepare(self, run: RunInfo) -> None:
        super().prepare(run)
        self.command.environment = self.environment

    def check_secrets(self, names: Sequence[str]) -> list[str]:
        return self.absent_here(names)

    # Start

    def submit(self, job: StepJob) -> ContainerHandle:
        if self.run is None or self.store is None:
            raise RuntimeError("prepare the executor before submitting a job")
        if job.run_id != self.run.run_id:
            raise ValueError("job belongs to another run")
        known = self.handles.get(job.job_id)
        if known is not None:
            if known.job != job:
                raise ValueError("job id was already submitted with different data")
            return known
        self.write_job(job)
        handle = ContainerHandle(job, container_name(job.job_id), result=self.read_result(job))
        self.handles[job.job_id] = handle
        if handle.result is None:
            self._start(handle)
            handle.started = time.monotonic()  # the time to pull an image is not the job's
        return handle

    def _start(self, handle: ContainerHandle) -> None:
        """Start the container, or finish the handle with the reason why it did not start."""
        values = self._values(handle.job)
        arguments = self._arguments(handle, values)
        message = ""
        for _ in range(2):  # again when an old container had the name
            try:
                self.command.run(arguments, values)
                return
            except NotInstalled as error:
                message = str(error)
                break
            except CommandError as error:
                message = str(error)
            try:
                there = self.command.inspect([handle.name]).get(handle.name)
                if there is None:
                    break
                if there.job == self._folder(handle.job) and there.started:
                    return  # it runs, or ran, all the same: never a second time
                if there.labels.get(RUN_LABEL) != handle.job.run_id:
                    break  # not ours
                self.command.remove(handle.name)
            except CommandError as error:
                text = f"cannot tell whether the container {handle.name} started: {error}"
                self._finish(handle, Result(1, reason="crashed", message=text))
                return
        text = f"the container did not start: {message}"
        self._finish(handle, Result(1, reason="error", message=text))

    def _folder(self, job: StepJob) -> str:
        return f"{job.run_id}/{self.job_dir(job)}"

    def _values(self, job: StepJob) -> dict[str, str]:
        """The variables of the container with their values. The command gets the values in its
        environment and only the names as arguments."""
        assert self.run is not None
        found = {
            name: self.environment[name]
            for name in self.worker_variables(job)
            if name in self.environment and name not in OF_THE_IMAGE
        }
        found.update(self.worker_env(job))
        if self.project == "mounted":
            found["SKEIN_PROJECT_ROOT"] = str(Path(self.run.project_root).resolve())
        return found

    def _arguments(self, handle: ContainerHandle, values: Mapping[str, str]) -> list[str]:
        assert self.run is not None and self.store is not None
        words = ["--detach", "--rm=false", "--name", handle.name]
        words += ["--label", f"{RUN_LABEL}={handle.job.run_id}"]
        words += ["--label", f"{JOB_LABEL}={self._folder(handle.job)}"]
        address = None
        if self.access == "direct":
            # The same path on both sides, so that a path in a log or a message is right on both.
            words += ["--mount", _mount(self.store.root.parent)]
            address = f"file://{self.store.root.parent}"
        if self.project == "mounted":
            folder = Path(self.run.project_root).resolve()
            words += ["--mount", _mount(folder), "--workdir", str(folder)]
        # The options, then the settings of the line's tags. A job without them has the options.
        settings = handle.job.options.get("settings", self.config.options)
        words += [*self._user(), *Options.read(settings).arguments()]
        for name in values:
            words += ["-e", name]
        return [*words, self.options.image, *self.worker_command(handle.job, address)]

    def _user(self) -> list[str]:
        """Files in a shared folder must belong to the user of the engine, which reads them."""
        if self.options.user is not None:
            return ["--user", self.options.user]
        if self.access != "direct" or os.getuid() == 0:
            return []
        if self.options.is_podman:  # without root, Podman gives the numbers of users a new meaning
            return ["--userns", "keep-id"]
        return ["--user", f"{os.getuid()}:{os.getgid()}"]

    # Wait

    def wait(self, handle: Handle) -> Result:
        found = self.wait_any([handle])
        assert found is not None  # there is no time limit
        return found[1]

    def wait_any(
        self, handles: Sequence[Handle], timeout_s: float | None = None
    ) -> tuple[Handle, Result] | None:
        active = [self._handle(handle) for handle in handles]
        deadline = None if timeout_s is None else time.monotonic() + timeout_s
        pause, longest = POLL_S
        while True:
            if all(item.result is None for item in active):
                self._look(active)
            for item in active:
                if item.result is not None:
                    return item, item.result
            left = longest if deadline is None else deadline - time.monotonic()
            if left <= 0:
                return None
            time.sleep(min(pause, left))
            pause = min(pause * 2, longest)

    def _look(self, handles: Sequence[ContainerHandle]) -> None:
        """Ask for all of these at once, and finish the first that is over."""
        asked = time.monotonic()
        try:
            there = self.command.inspect([handle.name for handle in handles])
        except CommandError as error:
            # A long time in which nothing was asked is not a long silence.
            if asked - self.failed_at > max(SILENCE_S, 2 * POLL_S[1]):
                self.silent_since = None
            now = self.failed_at = time.monotonic()
            self.silent_since = self.silent_since or now
            if now - self.silent_since >= SILENCE_S:
                text = f"{self.options.command} does not answer, so nothing is known of the "
                text += f"container {handles[0].name}, which may still run: {error}"
                self._finish(handles[0], Result(1, reason="crashed", message=text))
            return
        self.silent_since = None
        for handle in handles:
            container = there.get(handle.name)
            if container is None or container.ended:
                return self._collect(handle, container)
            if time.monotonic() - handle.started >= handle.job.timeout_s:
                text = f"stopped after {handle.job.timeout_s:g} s"
                return self._end(handle, Result(1, reason="timeout", message=text))

    def _collect(self, handle: ContainerHandle, container: Container | None) -> None:
        """Take the result of a container that ended, and remove the container."""
        self._keep_log(handle)
        try:
            saved = self.read_result(handle.job)
        except (OSError, ValueError, TypeError):
            saved = None
        if saved is not None:
            handle.result = saved
        else:
            text = f"the container {handle.name} is gone, and there is no result"
            if container is not None:
                text = f"the container ended with exit status {container.exit_status}"
                text += " and wrote no result"
                if container.out_of_memory:
                    text += "; it used more memory than it may"
            self._finish(handle, Result(1, reason="crashed", message=text))
        with contextlib.suppress(CommandError):
            self.command.remove(handle.name)

    def cancel(self, handle: Handle) -> None:
        active = self._handle(handle)
        if active.result is None:
            self._end(active, Result(1, reason="interrupted", message="cancelled"))

    def _end(self, handle: ContainerHandle, result: Result) -> None:
        """Stop a container that runs, and give it this result."""
        with contextlib.suppress(CommandError):  # `remove` kills what did not stop
            self.command.stop(handle.name, STOP_GRACE_S)
        self._keep_log(handle)
        try:
            self.command.remove(handle.name)
        except CommandError as error:
            if not is_gone(str(error)):
                text = f"{result.message}; the container {handle.name} may still run: {error}"
                result = Result(1, reason=result.reason, message=text)
        self._finish(handle, result)

    def _finish(self, handle: ContainerHandle, result: Result) -> None:
        self.write_result(handle.job, result)
        handle.result = result

    def _handle(self, handle: Handle) -> ContainerHandle:
        if not isinstance(handle, ContainerHandle) or self.handles.get(handle.job_id) is not handle:
            raise ValueError("handle does not belong to this executor")
        return handle

    # Look

    def _log_path(self, job: StepJob) -> str:
        # A worker that shares no folder sends its own step.log, with the same text.
        return f"{self.job_dir(job)}/{WORKER_LOG if self.access == 'sync' else 'step.log'}"

    def _keep_log(self, handle: ContainerHandle) -> None:
        assert self.store is not None
        path = self.store.root / self._log_path(handle.job)
        with contextlib.suppress(CommandError, OSError):
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("ab") as stream:
                self.command.logs(handle.name, stream)

    def logs(self, handle: Handle) -> Iterator[str]:
        active = self._handle(handle)
        assert self.store is not None
        if active.result is None:
            with tempfile.TemporaryFile() as stream:
                self.command.logs(active.name, stream)
                stream.seek(0)
                return iter(stream.read().decode(errors="replace").splitlines())
        path = f"{self.job_dir(active.job)}/step.log"
        if self.store.exists(path):
            data = self.store.read_bytes(path)
        else:
            kept = self.store.root / self._log_path(active.job)
            data = kept.read_bytes() if kept.exists() else b""
        return iter(data.decode(errors="replace").splitlines())

    def find(self, job_id: str) -> ContainerHandle | None:
        """A job whose container is there. When the container ended while no engine looked, `wait`
        says how. A command that does not answer is an error: `None` would mean that the job does
        not run, and the engine could start it again."""
        known = self.handles.get(job_id)
        if known is not None:
            return known if known.result is None else None
        if self.run is None or self.store is None:
            return None
        name = container_name(job_id)
        there = self.command.inspect([name]).get(name)
        if there is None or not there.started:
            return None
        run_id, _, folder = (there.job or "").partition("/")
        if run_id != self.run.run_id:
            return None
        job = from_json(StepJob, json.loads(self.store.read_bytes(f"{folder}/job.json")))
        if job.job_id != job_id:
            return None
        self.handles[job_id] = handle = ContainerHandle(job, name)
        return handle

    def address(self, handle: Handle, port: int) -> str | None:
        """The address of the container on its network, else the port that it publishes here."""
        active, network = self._handle(handle), self.options.network
        if active.result is not None or network == "none":
            return None
        if network == "host":
            return f"127.0.0.1:{port}"
        there = self.command.inspect([active.name]).get(active.name)
        if there is None:
            return None
        found = there.addresses.get(network or "") or next(iter(there.addresses.values()), None)
        return f"{found}:{port}" if found else self.command.port(active.name, port)


def _mount(folder: Path) -> str:
    """The value of `--mount`: fields with commas between them, in quotes where that is needed."""
    text = io.StringIO()
    fields = ["type=bind", f"source={folder}", f"target={folder}"]
    csv.writer(text, lineterminator="").writerow(fields)
    return text.getvalue()
