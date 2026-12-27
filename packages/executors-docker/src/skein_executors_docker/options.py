"""The options of an instance and of its tags: read, checked, and turned into arguments of `run`."""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePath
from typing import Any

COMMANDS = ("docker", "podman")
RESOURCES = ("cpu", "memory", "gpus")  # what a tag may set
KNOWN = ("command", "image", "network", "user", *RESOURCES)
_SIZE = re.compile(r"(\d+(?:\.\d+)?) ?([bkmgt]?)(i?)(b?)", re.IGNORECASE)


@dataclass(frozen=True)
class Options:
    image: str
    command: str = "docker"  # or a path that ends in one of COMMANDS
    network: str | None = None
    user: str | None = None
    cpu: str | None = None
    memory: str | None = None
    gpus: str | None = None

    @classmethod
    def read(cls, given: Mapping[str, Any]) -> Options:
        """`ValueError` for an option that is wrong or not known."""
        for name in given:
            if name not in KNOWN:
                raise ValueError(f"options.{name} is not known; there are {', '.join(KNOWN)}")
        if "image" not in given:
            raise ValueError("options.image is missing: the image that has skein")
        command = _text(given, "command") or cls.command
        if PurePath(command).name not in COMMANDS:
            raise ValueError("options.command must be docker or podman, or a path to one of them")
        return cls(
            image=_text(given, "image") or "",
            command=command,
            network=_text(given, "network"),
            user=_text(given, "user"),
            **_resources(given, "options"),
        )

    @property
    def is_podman(self) -> bool:
        return PurePath(self.command).name == "podman"

    def arguments(self) -> list[str]:
        """Those of `run` for the network and the resources."""
        flags = {
            "--network": self.network,
            "--cpus": self.cpu,
            "--memory": self.memory,
            "--gpus": self.gpus,
        }
        return [
            word for flag, value in flags.items() if value is not None for word in (flag, value)
        ]


def check_tag(tag: str, given: Mapping[str, Any]) -> None:
    """`ValueError` for a setting of a tag that is wrong or not known."""
    for name in given:
        if name not in RESOURCES:
            raise ValueError(
                f"tags.{tag}.{name} is not known; a tag sets {', '.join(RESOURCES)}, "
                "and the rest is in options"
            )
    _resources(given, f"tags.{tag}")


def _resources(given: Mapping[str, Any], place: str) -> dict[str, str | None]:
    return {
        "cpu": _cpu(given.get("cpu"), place),
        "memory": _memory(given.get("memory"), place),
        "gpus": _gpus(given.get("gpus"), place),
    }


def _text(given: Mapping[str, Any], name: str) -> str | None:
    value = given.get(name)
    if value is None:
        return None
    # A text with a hyphen in front would be read as a flag.
    if not isinstance(value, str) or not value.strip() or value.startswith("-"):
        raise ValueError(f"options.{name} must be a text that does not start with a hyphen")
    return value


def _cpu(value: Any, place: str) -> str | None:
    if value is None:
        return None
    try:
        number = 0.0 if isinstance(value, bool) else float(value)
    except (TypeError, ValueError):
        number = 0.0
    if not (math.isfinite(number) and number > 0):
        raise ValueError(f'{place}.cpu must be a number of CPUs, such as "4" or 0.5')
    return str(value).strip()


def _memory(value: Any, place: str) -> str | None:
    """Docker reads `16g` as 16 times 1024³ bytes and does not know `16Gi`, which means the same."""
    if value is None:
        return None
    found = _SIZE.fullmatch(value.strip()) if isinstance(value, str) else None
    if found is None or (found[3] and found[2].lower() in ("", "b")):
        raise ValueError(f'{place}.memory must be a size, such as "512m", "16g" or "16Gi"')
    number, unit, _, byte = found.groups()
    return f"{number}{unit}{byte}".lower()


def _gpus(value: Any, place: str) -> str | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | str) or not str(value).strip():
        raise ValueError(f'{place}.gpus must be "all", a number, or a text for --gpus')
    return str(value)
