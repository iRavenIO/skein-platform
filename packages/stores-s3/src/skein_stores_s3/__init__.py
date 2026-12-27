"""A run store of Skein in an S3 bucket: the plugin for `s3://` URLs."""

from skein_stores_s3.store import S3Root, S3Store

SKEIN_INTERFACE = 1
__version__ = "0.1.3"

__all__ = ["S3Root", "S3Store", "SKEIN_INTERFACE", "__version__"]
