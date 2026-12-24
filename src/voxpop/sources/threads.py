from __future__ import annotations

import re

from ..models import Item, Status
from .base import Capability, Source

API = "https://graph.threads.net/v1.0"
FIELDS = "id,text,username,timestamp,permalink,media_type,has_replies,is_quote_post"
HOWTO = ("set THREADS_ACCESS_TOKEN from a Meta developer app with the Threads API "
         "(https://developers.facebook.com/docs/threads). Searching other people's public posts also needs "
         "the threads_keyword_search permission approved by Meta; without it you only get your own posts.")


class Threads(Source):
    audience = "Meta Threads microblogs, strong in Taiwan (needs THREADS_ACCESS_TOKEN)"
    name = "threads"
    label = "Threads"
    via = "official_api"
    caps = Capability(search=True, thread=True)
    env_vars = ("THREADS_ACCESS_TOKEN",)
    requires_env = True
    hosts = ("threads.net", "threads.com")
    notes = "Official Threads API only. voxpop does not scrape threads.com or use logged-in cookies."

    def _post(self, p: dict) -> Item:
        return Item(source=self.name, id=str(p.get("id")), url=p.get("permalink"), author=p.get("username"),
                    text=p.get("text") or "", created_at=p.get("timestamp"),
                    extra={k: p[k] for k in ("media_type", "has_replies", "is_quote_post") if k in p})

    def _token(self, action):
        tok = self.env("THREADS_ACCESS_TOKEN")
        return tok, (None if tok else self.result(action, Status.NEEDS_CREDENTIALS, note=HOWTO))

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        tok, bad = self._token("search")
        if bad:
            return bad
        resp, bad = self.get("search", f"{API}/keyword_search", params={
            "q": query, "search_type": "RECENT" if sort in ("recent", "new", "latest") else "TOP",
            "fields": FIELDS, "limit": min(limit, 100), "access_token": tok})
        if bad:
            return bad
        items = [self._post(p) for p in resp.json().get("data", [])][:limit]
        return self.result("search", Status.OK if items else Status.EMPTY, items=items, query={"q": query},
                           note=None if items else "no results; if you expected some, check that your app has threads_keyword_search approved")

    def thread(self, ref: str, max_comments: int = 200, **_):
        tok, bad = self._token("thread")
        if bad:
            return bad
        m = re.fullmatch(r"(?:threads:)?(\d+)", ref.strip())
        if not m:
            return self.result("thread", Status.UNSUPPORTED,
                               note="the Threads API needs a post id (from voxpop search), not a web URL")
        pid = m.group(1)
        resp, bad = self.get("thread", f"{API}/{pid}", params={"fields": FIELDS, "access_token": tok})
        if bad:
            return bad
        root = self._post(resp.json())
        resp, bad = self.get("thread", f"{API}/{pid}/conversation",
                             params={"fields": FIELDS + ",replied_to", "reverse": "false", "access_token": tok})
        if bad:
            return self.result("thread", Status.PARTIAL, items=[root], note=f"post only; replies: {bad.note}")
        nodes, kept = {root.id: root}, 0
        data = resp.json().get("data", [])
        for p in data:
            if kept >= max_comments:
                break
            it = self._post(p)
            parent = nodes.get(str((p.get("replied_to") or {}).get("id")), root)
            parent.replies.append(it)
            nodes[it.id] = it
            kept += 1
        truncated = len(data) > kept
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root],
                           truncated=truncated, query={"id": pid})
