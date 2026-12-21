import json

import httpx
import pytest

from voxpop.http import Fetcher
from voxpop.sources import registry


class Router:
    """Maps URL substrings to (status, body). Records the requests it saw."""

    def __init__(self):
        self.routes = []
        self.seen = []

    def add(self, needle, body, status=200, headers=None):
        self.routes.append((needle, body, status, headers or {}))
        return self

    def __call__(self, request: httpx.Request):
        url = str(request.url)
        self.seen.append(request)
        for needle, body, status, headers in self.routes:
            if needle in url:
                if not isinstance(body, str):
                    body = json.dumps(body)
                return httpx.Response(status, text=body, headers=headers)
        return httpx.Response(404, text="not routed: " + url)


@pytest.fixture
def router():
    return Router()


@pytest.fixture
def reg(router, monkeypatch):
    for k in ("BLUESKY_HANDLE", "BLUESKY_APP_PASSWORD", "MASTODON_INSTANCE", "MASTODON_ACCESS_TOKEN",
              "YOUTUBE_API_KEY", "THREADS_ACCESS_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    f = Fetcher(min_interval=0, transport=httpx.MockTransport(router))
    import voxpop.core as core
    core.reg(f)
    return core.reg()
