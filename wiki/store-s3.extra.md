```toml
# skein.toml
[store]
url = "s3://<your-bucket>/pet-shop"
binding = "storage"

[drivers.storage]
use = "skein_drivers_s3:S3Files"
```

The endpoint, the region and the key are settings of the binding. They, the keys in the bucket, and stores without conditional writes: [docs/stores-s3.md](../docs/stores-s3.md).

The package is not on PyPI yet. [Install it from this repository](../README.md#install).
