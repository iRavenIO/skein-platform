"""The core's contract suite, for each way in which a container gets the project."""

import os
from collections.abc import Callable

from skein.env.config import ExecutorInstance
from skein.testing import executor_contract

from skein_executors_docker import DockerExecutor


def make(store: str, project: str, command: str = "docker") -> Callable[[], DockerExecutor]:
    def executor() -> DockerExecutor:
        folder = os.path.dirname(os.environ["SKEIN_DOCKER_TEST_COMMAND"])
        options = {"command": f"{folder}/{command}", "image": "skein-test:1"}
        return DockerExecutor(
            ExecutorInstance("box", "docker", options=options, store=store, project=project)
        )

    return executor


TestMounted = executor_contract(make("direct", "mounted"))
TestSnapshot = executor_contract(make("sync", "snapshot"))
TestImage = executor_contract(make("sync", "image"))
TestPodman = executor_contract(make("direct", "mounted", "podman"))
