"""The core's contract suite, against stores that know the condition and one that does not."""

import os
from collections.abc import Callable

from skein.sdk import RemoteRoot
from skein.testing import store_contract

from skein_stores_s3 import S3Store


def make(url: str) -> Callable[[], RemoteRoot]:
    def root() -> RemoteRoot:
        settings = {
            "endpoint_url": os.environ["SKEIN_S3_FAKE_URL"],
            "region": "us-east-1",
            "addressing_style": "path",
            "access_key_id": "test-key",
            "secret_access_key": "test-secret-0123456789",
        }
        return S3Store().open(url, settings)

    return root


TestKeeps = store_contract(make("s3://keeps/team/runs"))
TestWithoutPrefix = store_contract(make("s3://versioned"))
TestIgnores = store_contract(make("s3://ignores/runs"))
