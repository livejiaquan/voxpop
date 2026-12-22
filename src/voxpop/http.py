"""One polite HTTP client for every source.

- identifies itself honestly (no browser user agent spoofing)
- waits between requests to the same host
- turns bot walls, login walls and rate limits into a Status instead of content
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from urllib.parse import urlparse

import httpx

from . import __version__
from .models import Status

USER_AGENT = f"voxpop/{__version__} (+https://github.com/livejiaquan/voxpop)"

# Text that only appears on bot checks / challenge pages.
_CHALLENGE_MARKERS = (
    "cf-chl-",
    "just a moment...",
    "attention required! | cloudflare",
    "checking your browser",
    "captcha-delivery",
    "px-captcha",
    "verify you are human",
)
# Cloudflare also injects a passive "challenge-platform" script into normal pages, so this one
# only counts when the response is an error or too small to be a real page.
_WEAK_CHALLENGE_MARKERS = ("challenge-platform",)
_LOGIN_MARKERS = (
    "log in to continue",
    "login to continue",
    "sign in to continue",
    "please log in",
    "請先登入",
)


@dataclass
class Response:
    status_code: int
    text: str
    url: str
    headers: dict[str, str]

    def json(self):
        import json

        return json.loads(self.text)


class Fetcher:
    def __init__(self, min_interval: float = 1.0, timeout: float = 20.0,
                 transport: httpx.BaseTransport | None = None):
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8"},
            timeout=timeout,
            follow_redirects=True,
            transport=transport,
        )

    def _wait(self, host: str) -> None:
        if self.min_interval <= 0:
            return
        with self._lock:
            last = self._last.get(host, 0.0)
            delay = self.min_interval - (time.monotonic() - last)
            if delay > 0:
                time.sleep(delay)
            self._last[host] = time.monotonic()

    def get(self, url: str, *, params=None, headers=None, cookies=None) -> Response:
        self._wait(urlparse(url).netloc)
        r = self._client.get(url, params=params, headers=headers, cookies=cookies)
        return Response(r.status_code, r.text, str(r.url), {k.lower(): v for k, v in r.headers.items()})

    def post(self, url: str, *, json=None, headers=None) -> Response:
        self._wait(urlparse(url).netloc)
        r = self._client.post(url, json=json, headers=headers)
        return Response(r.status_code, r.text, str(r.url), {k.lower(): v for k, v in r.headers.items()})


def classify(resp: Response) -> tuple[Status, str] | None:
    """Return (status, note) when the response is not usable content, else None."""
    code = resp.status_code
    low = resp.text[:20000].lower() if resp.text else ""
    if code == 429:
        retry = resp.headers.get("retry-after")
        return Status.RATE_LIMITED, f"HTTP 429 rate limited{f'; retry after {retry}s' if retry else ''}"
    # A real page that merely *mentions* "just a moment..." or 請先登入 must not count as a wall,
    # so text markers are only trusted on error responses or pages too short to be real content.
    suspicious = code >= 400 or len(resp.text or "") < 15000
    hit = next((m for m in _CHALLENGE_MARKERS if m in low), None) if suspicious else None
    if not hit and (code >= 400 or len(resp.text or "") < 6000):
        hit = next((m for m in _WEAK_CHALLENGE_MARKERS if m in low), None)
    if hit or resp.headers.get("cf-mitigated") == "challenge":
        why = f"'{hit}'" if hit else "cf-mitigated header"
        return Status.BLOCKED, f"bot check page (HTTP {code}, matched {why}); voxpop does not solve or bypass these"
    if code in (401, 403):
        if any(m in low for m in _LOGIN_MARKERS):
            return Status.LOGIN_REQUIRED, f"HTTP {code}: the platform asks for a login"
        return Status.BLOCKED, f"HTTP {code}: access refused"
    if code == 404:
        return Status.NOT_FOUND, "HTTP 404"
    if code >= 500:
        return Status.ERROR, f"HTTP {code} from the platform"
    if code >= 400:
        return Status.ERROR, f"HTTP {code}"
    if any(m in low for m in _LOGIN_MARKERS) and len(resp.text or "") < 3000:
        return Status.LOGIN_REQUIRED, "the page is a login wall"
    return None


_default: Fetcher | None = None


def default_fetcher() -> Fetcher:
    global _default
    if _default is None:
        _default = Fetcher()
    return _default
