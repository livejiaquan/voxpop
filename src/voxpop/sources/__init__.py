from __future__ import annotations

from ..http import Fetcher
from .base import Source
from .bluesky import Bluesky
from .dcard import Dcard
from .hn import HackerNews
from .mastodon import Mastodon
from .ptt import PTT
from .threads import Threads
from .youtube import YouTube

ALL: tuple[type[Source], ...] = (PTT, HackerNews, Bluesky, Mastodon, YouTube, Threads, Dcard)


def registry(fetcher: Fetcher | None = None) -> dict[str, Source]:
    return {cls.name: cls(fetcher) for cls in ALL}


def source_for_url(url: str, reg: dict[str, Source]) -> Source | None:
    for s in reg.values():
        if s.owns(url):
            return s
    return None
