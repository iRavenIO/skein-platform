"""An executor of Skein: it decides where a job runs."""

from skein_executors_example.executor import ExampleExecutor

SKEIN_INTERFACE = 1
__version__ = "0.1.0"

__all__ = ["ExampleExecutor", "SKEIN_INTERFACE", "__version__"]
