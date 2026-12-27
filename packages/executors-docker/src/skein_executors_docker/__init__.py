"""An executor of Skein: each job is a container of Docker or Podman."""

from skein_executors_docker.executor import DockerExecutor

SKEIN_INTERFACE = 1
__version__ = "0.1.2"

__all__ = ["DockerExecutor", "SKEIN_INTERFACE", "__version__"]
