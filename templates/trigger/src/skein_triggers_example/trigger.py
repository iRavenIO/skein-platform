"""The trigger writer: the configuration of a platform, made from `START` lines."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any


class ExampleTrigger:
    """Accepts no start line until `accepts` and `write` say what the platform can do."""

    name = "example"

    def accepts(self, start: Any) -> bool:
        return False

    def write(self, starts: Sequence[Any], project: Any) -> dict[str, str]:
        refused = [start for start in starts if not self.accepts(start)]
        if refused:
            raise ValueError(f"start lines that {self.name} cannot express: {refused}")
        return {}

    def listen(self, starts: Sequence[Any], on_event: Callable[[dict[str, Any]], None]) -> None:
        raise NotImplementedError("the core does not use listen yet")
