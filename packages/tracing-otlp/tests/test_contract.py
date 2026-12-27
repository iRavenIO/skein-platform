"""The core's contract for tracers, against the receiver of the tests."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from skein.sdk.tracers import Tracer, config_of, load_tracer
from skein.testing import tracer_contract

from skein_tracing_otlp import Otlp

SETTINGS: dict[str, Any] = {}  # the address is known when the receiver has started


@pytest.fixture(autouse=True)
def address(receiver: Any) -> Iterator[None]:
    SETTINGS["endpoint"] = receiver.url
    yield
    receiver.spans()  # each request fits the schema


TestOtlp = tracer_contract(Otlp, settings=SETTINGS, broken={"endpoint": "http://127.0.0.1:1"})


def test_it_is_registered_as_otlp() -> None:
    tracer, reason = load_tracer("otlp")
    assert isinstance(tracer, Otlp), reason
    made: Tracer = tracer  # mypy compares the methods
    assert made.name == "otlp"
    assert config_of(tracer) is Otlp.Config
