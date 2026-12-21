from __future__ import annotations

import re

from ..models import Item, Status, ts_to_iso
from ..text import html_to_text
from .base import Capability, Source

API = "https://hn.algolia.com/api/v1"
_FEEDS = {"front": ("search", "front_page"), "new": ("search_by_date", "story"),
          "ask": ("search", "ask_hn"), "show": ("search", "show_hn")}


class HackerNews(Source):
    name = "hn"
    label = "Hacker News"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    hosts = ("news.ycombinator.com",)
    notes = "Official public Algolia API. No key. Feeds: front, new, ask, show."

    def _story(self, h: dict) -> Item:
        oid = str(h.get("objectID") or h.get("id"))
        return Item(
            source=self.name, id=oid,
            url=f"https://news.ycombinator.com/item?id={oid}",
            author=h.get("author"), title=h.get("title"),
            text=html_to_text(h.get("story_text") or h.get("text") or ""),
            created_at=ts_to_iso(h.get("created_at_i")),
            score=h.get("points"), reply_count=h.get("num_comments"),
            extra={"link": h["url"]} if h.get("url") else {},
        )

    def _list(self, action: str, endpoint: str, params: dict, limit: int):
        resp, bad = self.get(action, f"{API}/{endpoint}", params=params)
        if bad:
            return bad
        hits = resp.json().get("hits", [])[:limit]
        items = [self._story(h) for h in hits]
        return self.result(action, Status.OK if items else Status.EMPTY, items=items)

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        endpoint = "search_by_date" if sort in ("recent", "new", "latest") else "search"
        r = self._list("search", endpoint, {"query": query, "tags": "story", "hitsPerPage": min(limit, 50)}, limit)
        r.query = {"q": query, "sort": sort}
        return r

    def feed(self, target: str = "front", limit: int = 20, **_):
        endpoint, tag = _FEEDS.get(target or "front", (None, None))
        if not endpoint:
            return self.result("feed", Status.UNSUPPORTED, note=f"HN feeds are: {', '.join(_FEEDS)}")
        r = self._list("feed", endpoint, {"tags": tag, "hitsPerPage": min(limit, 50)}, limit)
        r.query = {"target": target}
        return r

    @staticmethod
    def parse_ref(ref: str) -> str | None:
        m = re.search(r"[?&]id=(\d+)", ref) or re.fullmatch(r"(?:hn:)?(\d+)", ref.strip())
        return m.group(1) if m else None

    def thread(self, ref: str, max_comments: int = 200, **_):
        sid = self.parse_ref(ref)
        if not sid:
            return self.result("thread", Status.ERROR, note=f"not a Hacker News item: {ref}")
        resp, bad = self.get("thread", f"{API}/items/{sid}")
        if bad:
            return bad
        data = resp.json()
        budget = [max_comments]

        def build(node: dict) -> Item | None:
            if node.get("type") == "comment" and not node.get("text") and not node.get("children"):
                return None  # deleted with no replies
            it = Item(
                source=self.name, id=str(node["id"]),
                url=f"https://news.ycombinator.com/item?id={node['id']}",
                author=node.get("author"), title=node.get("title"),
                text=html_to_text(node.get("text")), created_at=ts_to_iso(node.get("created_at_i")),
                score=node.get("points"),
            )
            for ch in node.get("children") or []:
                if budget[0] <= 0:
                    break
                budget[0] -= 1
                c = build(ch)
                if c:
                    it.replies.append(c)
            return it

        root = build(data)
        if data.get("url"):
            root.extra["link"] = data["url"]
        root.reply_count = root.count() - 1
        truncated = budget[0] <= 0
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root],
                           truncated=truncated, query={"id": sid},
                           note=f"stopped at max_comments={max_comments}" if truncated else None)
