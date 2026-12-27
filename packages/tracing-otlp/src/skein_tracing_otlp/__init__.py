"""A tracer of Skein: it sends the spans of a run to an OpenTelemetry backend."""

from skein_tracing_otlp.tracer import Otlp, OtlpError

SKEIN_INTERFACE = 1
__version__ = "0.1.3"

__all__ = ["Otlp", "OtlpError", "SKEIN_INTERFACE", "__version__"]
