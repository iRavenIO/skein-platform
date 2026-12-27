import pytest
from skein.sdk.triggers import Trigger

from skein_triggers_example import ExampleTrigger


def test_it_is_a_plugin_of_the_core() -> None:
    trigger: Trigger = ExampleTrigger()  # mypy compares the methods
    assert isinstance(trigger, Trigger)


def test_without_start_lines_there_is_no_file() -> None:
    assert ExampleTrigger().write([], None) == {}


def test_a_line_it_does_not_accept_is_refused() -> None:
    trigger = ExampleTrigger()
    assert trigger.accepts("START every 5 minutes") is False
    with pytest.raises(ValueError, match="START every 5 minutes"):
        trigger.write(["START every 5 minutes"], None)
