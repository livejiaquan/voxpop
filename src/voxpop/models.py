"""Shared result types. Every call returns a Result, never a bare list.

The point of Result.status is that an agent can always tell "nothing was said"
apart from "we were blocked" or "this needs a key". Blocked pages are never
returned as content.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class Status(str, Enum):
    OK = "ok"                          # got what was asked
    PARTIAL = "partial"                # got some of it (e.g. comments cut off)
    EMPTY = "empty"                    # the source answered, and there is nothing
    NOT_FOUND = "not_found"            # the thing does not exist (404)
    NEEDS_CREDENTIALS = "needs_credentials"  # an official API key/token is required and missing
    LOGIN_REQUIRED = "login_required"  # the platform shows a login wall; voxpop never logs in
    BLOCKED = "blocked"                # bot check, Cloudflare, 403
    RATE_LIMITED = "rate_limited"      # 429 or the platform's quota is spent
    UNSUPPORTED = "unsupported"        # this source cannot do this action
    ERROR = "error"                    # network error, 5xx, or a page we could not parse

    @property
    def usable(self) -> bool:
        return self in (Status.OK, Status.PARTIAL, Status.EMPTY)


@dataclass
class Item:
    """A post or a comment. Comments live in `replies`, so a thread is a tree."""

    source: str
    id: str
    url: str | None = None
    author: str | None = None
    text: str = ""
    created_at: str | None = None      # ISO 8601, UTC when known
    title: str | None = None
    score: int | None = None           # likes / points / push minus boo
    reply_count: int | None = None     # as reported by the platform (may exceed len(replies))
    replies: list["Item"] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, compact: bool = True, max_text: int | None = None) -> dict[str, Any]:
        text = self.text or ""  # link posts (Lemmy, HN) often have no body
        if max_text and len(text) > max_text:
            text = text[:max_text].rstrip() + "…"
        d: dict[str, Any] = {
            "id": self.id,
            "ref": f"{self.source}:{self.id}",  # pass this to thread() to open the post
            "author": self.author,
            "created_at": self.created_at,
            "text": text,
        }
        if self.title:
            d["title"] = self.title
        if self.url:
            d["url"] = self.url
        if self.score is not None:
            d["score"] = self.score
        if self.reply_count is not None:
            d["reply_count"] = self.reply_count
        if not compact:
            d["source"] = self.source
            if self.extra:
                d["extra"] = self.extra
        if self.replies:
            d["replies"] = [r.to_dict(compact, max_text) for r in self.replies]
        return d

    def count(self) -> int:
        return 1 + sum(r.count() for r in self.replies)


@dataclass
class Result:
    source: str
    action: str
    status: Status
    items: list[Item] = field(default_factory=list)
    via: str | None = None             # official_api | public_api | public_html
    note: str | None = None            # human-readable reason, next step, or limit hit
    truncated: bool = False
    fetched_at: str = field(default_factory=lambda: now_iso())
    query: dict[str, Any] = field(default_factory=dict)

    def to_dict(self, compact: bool = True, max_text: int | None = None) -> dict[str, Any]:
        d: dict[str, Any] = {
            "source": self.source,
            "action": self.action,
            "status": self.status.value,
            "via": self.via,
            "fetched_at": self.fetched_at,
            "count": len(self.items),
        }
        if self.query:
            d["query"] = self.query
        if self.note:
            d["note"] = self.note
        if self.truncated:
            d["truncated"] = True
        d["items"] = [i.to_dict(compact, max_text) for i in self.items]
        return d


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def ts_to_iso(ts: float | int | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(float(ts), tz=timezone.utc).replace(microsecond=0).isoformat()
