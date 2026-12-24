"""V2EX (Chinese-language developer forum) through its public v1 API. No login needed for reading."""
from __future__ import annotations

import re

from ..models import Item, Status, ts_to_iso
from .base import Capability, Source

API = "https://www.v2ex.com/api"
_TOPIC = re.compile(r"v2ex\.com/t/(\d+)")


class V2EX(Source):
    audience = "Simplified Chinese, mostly developers in China; tools, jobs, AI, gadgets"
    name = "v2ex"
    label = "V2EX"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    hosts = ("v2ex.com",)
    notes = ("Official public API (about 120 requests an hour per IP). V2EX has no search API, so search "
             "uses the public sov2ex.com index, a third-party site.")

    def _topic(self, t: dict) -> Item:
        node = t.get("node") or {}
        return Item(
            source=self.name, id=str(t.get("id")), url=t.get("url") or f"https://www.v2ex.com/t/{t.get('id')}",
            author=(t.get("member") or {}).get("username"), title=t.get("title"), text=t.get("content"),
            created_at=ts_to_iso(t.get("created")), reply_count=t.get("replies"),
            extra={k: v for k, v in {"node": node.get("name"), "node_title": node.get("title")}.items() if v},
        )

    def feed(self, target: str = "", limit: int = 20, **_):
        t = (target or "hot").strip()
        if t in ("hot", "latest"):
            url, params = f"{API}/topics/{t}.json", None
        else:
            url, params = f"{API}/topics/show.json", {"node_name": t}
        resp, bad = self.get("feed", url, params=params)
        if bad:
            return bad
        data = resp.json()
        if not isinstance(data, list):
            return self.result("feed", Status.NOT_FOUND, note=f"no such V2EX node: {t}")
        items = [self._topic(x) for x in data][:limit]
        return self.result("feed", Status.OK if items else Status.EMPTY, items=items, query={"node": t})

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        resp, bad = self.get("search", "https://www.sov2ex.com/api/search",
                             params={"q": query, "size": min(limit, 50), "sort": "created" if sort == "recent" else "sumup"})
        if bad:
            bad.note = f"{bad.note} (search goes through sov2ex.com; feed and thread still work)"
            return bad
        items = []
        for h in resp.json().get("hits", [])[:limit]:
            s = h.get("_source", {})
            items.append(Item(source=self.name, id=str(s.get("id")), url=f"https://www.v2ex.com/t/{s.get('id')}",
                              author=s.get("member"), title=s.get("title"), text=s.get("content"),
                              created_at=s.get("created"), reply_count=s.get("replies"),
                              extra={"node": s.get("node")} if s.get("node") else {}))
        return self.result("search", Status.OK if items else Status.EMPTY, items=items, via="third_party_index",
                           query={"q": query})

    def thread(self, ref: str, max_comments: int = 100, **_):
        m = _TOPIC.search(ref)
        tid = m.group(1) if m else ref.strip().removeprefix("v2ex:")
        if not tid.isdigit():
            return self.result("thread", Status.UNSUPPORTED, note=f"not a V2EX topic: {ref}")
        resp, bad = self.get("thread", f"{API}/topics/show.json", params={"id": tid})
        if bad:
            return bad
        data = resp.json()
        if not data:
            return self.result("thread", Status.NOT_FOUND, note=f"topic {tid} not found")
        root = self._topic(data[0])
        resp, bad = self.get("thread", f"{API}/replies/show.json", params={"topic_id": tid})
        if bad:
            return self.result("thread", Status.PARTIAL, items=[root], note=f"topic only; replies failed: {bad.note}")
        replies = resp.json() or []
        for i, r in enumerate(replies[:max_comments], 1):  # V2EX replies are flat, numbered floors
            root.replies.append(Item(source=self.name, id=str(r.get("id")), url=f"{root.url}#r_{r.get('id')}",
                                     author=(r.get("member") or {}).get("username"), text=r.get("content"),
                                     created_at=ts_to_iso(r.get("created")), score=r.get("thanks"),
                                     extra={"floor": i}))
        truncated = len(replies) > max_comments
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root], truncated=truncated,
                           query={"id": tid},
                           note=f"{len(replies)} replies; returned {max_comments}" if truncated else None)
