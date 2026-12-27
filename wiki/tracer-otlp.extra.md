```toml
# skein.toml
[tracing]
use = "otlp"
endpoint = "http://localhost:4318"
service_name = "pet-shop"
```

What is sent, the address and the headers for Langfuse, and what happens when the receiver fails: [docs/tracing-otlp.md](../docs/tracing-otlp.md).
