from __future__ import annotations

import re

from ..models import Item, Status
from .base import Capability, Source

API = "https://www.dcard.tw/service/api/v2"


class Dcard(Source):
    audience = "Taiwanese students and young adults (experimental, usually blocked by a bot check)"
    name = "dcard"
    label = "Dcard"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    hosts = ("dcard.tw",)
    experimental = True
    notes = ("Experimental. Uses the JSON the public website loads, without logging in. Dcard often puts a "
             "bot check in front of it; when that happens voxpop reports 'blocked' and does not try to get around it.")

    def _post(self, p: dict) -> Item:
        forum = p.get("forumAlias") or ""
        return Item(source=self.name, id=str(p.get("id")),
                    url=f"https://www.dcard.tw/f/{forum}/p/{p.get('id')}" if forum else None,
                    author=p.get("school") or ("匿名" if p.get("anonymousSchool") else None),
                    title=p.get("title"), text=p.get("content") or p.get("excerpt") or "",
                    created_at=p.get("createdAt"), score=p.get("likeCount"), reply_count=p.get("commentCount"),
                    extra={"forum": forum} if forum else {})

    def _list(self, action, url, params, limit, query):
        resp, bad = self.get(action, url, params=params)
        if bad:
            bad.query = query
            return bad
        data = resp.json()
        data = data.get("items", data) if isinstance(data, dict) else data
        items = [self._post(p.get("post", p) if isinstance(p, dict) else p) for p in data][:limit]
        return self.result(action, Status.OK if items else Status.EMPTY, items=items, query=query)

    def search(self, query: str, limit: int = 10, **_):
        return self._list("search", f"{API}/search/posts", {"query": query, "limit": min(limit, 30)}, limit, {"q": query})

    def feed(self, target: str, limit: int = 20, **_):
        forum = (target or "").strip()
        if not forum:
            return self.result("feed", Status.UNSUPPORTED, note="give a forum alias, e.g. 'talk' or 'mood'")
        return self._list("feed", f"{API}/forums/{forum}/posts", {"popular": "true", "limit": min(limit, 30)},
                          limit, {"forum": forum})

    def thread(self, ref: str, max_comments: int = 200, **_):
        m = re.search(r"/p/(\d+)", ref) or re.fullmatch(r"(?:dcard:)?(\d+)", ref.strip())
        if not m:
            return self.result("thread", Status.UNSUPPORTED, note=f"not a Dcard post: {ref}")
        pid = m.group(1)
        resp, bad = self.get("thread", f"{API}/posts/{pid}")
        if bad:
            return bad
        root = self._post(resp.json())
        resp, bad = self.get("thread", f"{API}/posts/{pid}/comments", params={"limit": min(max_comments, 100)})
        if bad:
            return self.result("thread", Status.PARTIAL, items=[root], note=f"post only; comments: {bad.note}")
        for c in resp.json()[:max_comments]:
            if c.get("hidden") or c.get("deleted"):
                continue
            root.replies.append(Item(source=self.name, id=str(c.get("id")), author=c.get("school") or f"B{c.get('floor')}",
                                     text=c.get("content", ""), created_at=c.get("createdAt"), score=c.get("likeCount"),
                                     extra={"floor": c.get("floor")}))
        return self.result("thread", Status.OK, items=[root], query={"id": pid})
