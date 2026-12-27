from pathlib import Path

from skein import Skein
from skein.executors.base import BaseExecutor
from skein.testing import executor_contract

from skein_executors_example import ExampleExecutor

# What the core asks of every executor. An executor with options gets them here:
# `lambda: ExampleExecutor(ExecutorInstance("box", "example", options={...}))`.
TestExample = executor_contract(ExampleExecutor)

STEP = '''from skein import Result, then


@then("a greeting is made for {name}", outputs={"text": str})
def greet(ctx, name):
    """Greet somebody."""
    return Result(0, outputs={"text": f"hello {name}"})
'''

FLOW = """FLOW: Greet

  THEN a greeting is made for {input.name}
    AS [greeting]
  RETURN {greeting.text}
"""


def test_its_type_is_its_name() -> None:
    executor = ExampleExecutor()
    assert isinstance(executor, BaseExecutor)
    assert executor.type_name == executor.name == "example"


def test_a_flow_runs_on_it(tmp_path: Path) -> None:
    for name, text in {
        "skein.toml": "",
        "steps/greet.py": STEP,
        "flows/greet.skein": FLOW,
    }.items():
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    executor = ExampleExecutor()
    run = Skein(tmp_path).run("flows/greet.skein", {"name": "Ada"}, executor=executor)
    assert (run.status, run.outputs("greeting")) == ("passed", {"text": "hello Ada"}), run
    assert len(executor.handles) == 1
