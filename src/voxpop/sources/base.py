from __future__ import annotations

import os
from dataclasses import dataclass

import httpx

from ..http import Fetcher, classify, default_fetcher
from ..models import Result, Status


@dataclass
class Capability:
    search: bool = False
    thread: bool = False
    feed: bool = False


class Source:
    name: str = ""
    label: str = ""
    via: str = "public_api"
    caps = Capability()
    env_vars: tuple[str, ...] = ()        # credentials this source can use
    requires_env: bool = False            # True if it cannot work at all without them
    experimental: bool = False
    hosts: tuple[str, ...] = ()           # URL hosts that belong to this source
    notes: str = ""
    audience: str = ""                    # who posts there, so an agent can pick sources

    def __init__(self, fetcher: Fetcher | None = None):
        self.fetcher = fetcher or default_fetcher()

    # ---- helpers -------------------------------------------------------
    def env(self, key: str) -> str | None:
        v = os.environ.get(key)
        return v.strip() if v and v.strip() else None

    def missing_credentials(self) -> list[str]:
        return [k for k in self.env_vars if not self.env(k)]

    def result(self, action: str, status: Status, **kw) -> Result:
        kw.setdefault("via", self.via)
        return Result(source=self.name, action=action, status=status, **kw)

    def get(self, action: str, url: str, **kw):
        """GET and classify. Returns (Response, None) or (None, Result-with-problem)."""
        try:
            resp = self.fetcher.get(url, **kw)
        except httpx.TimeoutException:
            return None, self.result(action, Status.ERROR, note=f"timed out: {url}")
        except httpx.HTTPError as e:
            return None, self.result(action, Status.ERROR, note=f"network error: {type(e).__name__}: {e}")
        problem = classify(resp)
        if problem:
            status, note = problem
            return None, self.result(action, status, note=note)
        return resp, None

    def owns(self, url: str) -> bool:
        from urllib.parse import urlparse

        host = urlparse(url).netloc.lower()
        return any(host == h or host.endswith("." + h) for h in self.hosts)

    def default_search_skip(self) -> str | None:
        """Reason to leave this source out of a default multi-source search, or None."""
        return None

    # ---- actions -------------------------------------------------------
    def search(self, query: str, limit: int = 10, **opts) -> Result:
        return self.result("search", Status.UNSUPPORTED, note=f"{self.name} has no search")

    def thread(self, ref: str, max_comments: int = 200, **opts) -> Result:
        return self.result("thread", Status.UNSUPPORTED, note=f"{self.name} cannot read threads")

    def feed(self, target: str, limit: int = 20, **opts) -> Result:
        return self.result("feed", Status.UNSUPPORTED, note=f"{self.name} has no feed")

    def info(self) -> dict:
        missing = self.missing_credentials()
        return {
            "name": self.name,
            "label": self.label,
            "audience": self.audience,
            "via": self.via,
            "can": [k for k, v in vars(self.caps).items() if v],
            "credentials": list(self.env_vars),
            "credentials_missing": missing,
            "ready": not (self.requires_env and missing),
            "experimental": self.experimental,
            "notes": self.notes,
        }
