"""A tracer of Skein: it sends the spans of a run to a backend."""

from skein_tracing_example.tracer import ExampleTracer

SKEIN_INTERFACE = 1
__version__ = "0.1.0"

__all__ = ["ExampleTracer", "SKEIN_INTERFACE", "__version__"]
