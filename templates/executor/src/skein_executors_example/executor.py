"""The executor: where a job runs."""

from __future__ import annotations

from skein.executors.local import LocalExecutor


class ExampleExecutor(LocalExecutor):
    """Runs each job as a process on this machine, as the core's `local` does.

    An executor that runs jobs elsewhere derives from `skein.executors.base.BaseExecutor` and
    has its own `submit`, `wait`, `wait_any`, `logs`, `cancel` and `find`."""

    type_name = "example"
