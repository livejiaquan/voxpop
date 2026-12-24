from __future__ import annotations

import re
from urllib.parse import urlparse

from ..models import Item, Status
from ..text import html_to_text
from .base import Capability, Source

_STATUS_URL = re.compile(r"^https?://([^/]+)/@[^/]+/(\d+)")


class Mastodon(Source):
    audience = "Multilingual fediverse microblogs; best searched by #hashtag"
    name = "mastodon"
    label = "Mastodon"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    env_vars = ("MASTODON_INSTANCE", "MASTODON_ACCESS_TOKEN")
    notes = ("Public API of any instance (default mastodon.social, change with MASTODON_INSTANCE). "
             "Anonymous search works for #hashtags; full-text search needs a token on most instances.")

    @property
    def instance(self) -> str:
        return (self.env("MASTODON_INSTANCE") or "mastodon.social").removeprefix("https://").strip("/")

    def owns(self, url: str) -> bool:
        return bool(_STATUS_URL.match(url))

    def _headers(self):
        tok = self.env("MASTODON_ACCESS_TOKEN")
        return {"Authorization": f"Bearer {tok}"} if tok else None

    def _status(self, s: dict) -> Item:
        s = s.get("reblog") or s
        acct = (s.get("account") or {}).get("acct")
        text = html_to_text(s.get("content"))
        if s.get("spoiler_text"):
            text = f"[CW: {s['spoiler_text']}] {text}"
        return Item(
            source=self.name, id=str(s.get("id")), url=s.get("url") or s.get("uri"), author=acct,
            text=text, created_at=s.get("created_at"), score=s.get("favourites_count"),
            reply_count=s.get("replies_count"),
            extra={"in_reply_to_id": s.get("in_reply_to_id"), "reblogs": s.get("reblogs_count"),
                   "language": s.get("language")},
        )

    def _tag(self, action: str, tag: str, limit: int):
        resp, bad = self.get(action, f"https://{self.instance}/api/v1/timelines/tag/{tag}",
                             params={"limit": min(limit, 40)}, headers=self._headers())
        if bad:
            return bad
        items = [self._status(s) for s in resp.json()][:limit]
        return self.result(action, Status.OK if items else Status.EMPTY, items=items,
                           query={"tag": tag, "instance": self.instance},
                           note=None if items else f"no recent posts tagged #{tag} visible from {self.instance}")

    def search(self, query: str, limit: int = 10, **_):
        q = query.strip()
        if q.startswith("#") or (" " not in q and self._headers() is None):
            return self._tag("search", q.lstrip("#"), limit)
        resp, bad = self.get("search", f"https://{self.instance}/api/v2/search",
                             params={"q": q, "type": "statuses", "limit": min(limit, 40)}, headers=self._headers())
        if bad:
            return bad
        items = [self._status(s) for s in resp.json().get("statuses", [])][:limit]
        if not items and not self._headers():
            return self.result("search", Status.NEEDS_CREDENTIALS, query={"q": q},
                               note=(f"{self.instance} only does full-text post search for logged-in tokens. "
                                     "Search a #hashtag instead, or set MASTODON_ACCESS_TOKEN"))
        return self.result("search", Status.OK if items else Status.EMPTY, items=items, query={"q": q})

    def feed(self, target: str, limit: int = 20, **_):
        t = (target or "").strip()
        if t.startswith("#"):
            r = self._tag("feed", t[1:], limit)
            r.action = "feed"
            return r
        acct = t.lstrip("@")
        if not acct:
            return self.result("feed", Status.UNSUPPORTED, note="give '#tag' or '@user@instance'")
        resp, bad = self.get("feed", f"https://{self.instance}/api/v1/accounts/lookup", params={"acct": acct})
        if bad:
            return bad
        aid = resp.json().get("id")
        resp, bad = self.get("feed", f"https://{self.instance}/api/v1/accounts/{aid}/statuses",
                             params={"limit": min(limit, 40), "exclude_replies": "true"})
        if bad:
            return bad
        items = [self._status(s) for s in resp.json()][:limit]
        return self.result("feed", Status.OK if items else Status.EMPTY, items=items, query={"acct": acct})

    def thread(self, ref: str, max_comments: int = 200, **_):
        m = _STATUS_URL.match(ref)
        bare = re.fullmatch(r"(?:mastodon:)?(\d+)", ref.strip())  # an id from voxpop search on this instance
        if m:
            host, sid = m.group(1), m.group(2)
        elif bare:
            host, sid = self.instance, bare.group(1)
        else:
            return self.result("thread", Status.UNSUPPORTED, note=f"not a Mastodon post URL or id: {ref}")
        resp, bad = self.get("thread", f"https://{host}/api/v1/statuses/{sid}")
        if bad:
            return bad
        root = self._status(resp.json())
        resp, bad = self.get("thread", f"https://{host}/api/v1/statuses/{sid}/context")
        if bad:
            return self.result("thread", Status.PARTIAL, items=[root], note=f"post only; replies failed: {bad.note}")
        desc = resp.json().get("descendants", [])
        nodes = {root.id: root}
        kept = 0
        for s in desc:
            if kept >= max_comments:
                break
            it = self._status(s)
            parent = nodes.get(str(it.extra.get("in_reply_to_id")))
            if parent is None:
                continue
            parent.replies.append(it)
            nodes[it.id] = it
            kept += 1
        truncated = len(desc) > kept
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root],
                           truncated=truncated, query={"url": ref, "instance": host},
                           note=f"{len(desc)} replies; returned {kept}" if truncated else None)
