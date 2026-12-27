"""The tracer: where the spans of a run go."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Any

from skein import Settings, setting
from skein.sdk.tracers import Span


class ExampleTracer:
    """Appends each span to the file of the setting `path`, as one line of JSON."""

    name = "example"

    class Config(Settings):
        path: str = setting(doc="The file that gets the spans.")

    def export(self, spans: Sequence[Span], settings: Mapping[str, Any]) -> None:
        lines = [json.dumps(asdict(span), ensure_ascii=False) + "\n" for span in spans]
        with Path(settings["path"]).open("a", encoding="utf-8") as file:
            file.writelines(lines)
