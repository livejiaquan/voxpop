"""Lemmy (the federated Reddit-like network) through its public HTTP API. No login needed for reading."""
from __future__ import annotations

import re

from ..models import Item, Status
from .base import Capability, Source

_KNOWN = ("lemmy.world", "lemmy.ml", "sh.itjust.works", "lemmy.zip", "programming.dev", "lemmy.dbzer0.com",
          "lemmy.ca", "feddit.org", "lemmy.blahaj.zone", "beehaw.org")
_POST_URL = re.compile(r"^https?://([^/]+)/post/(\d+)")


class Lemmy(Source):
    audience = "English, federated Reddit-like communities; technology, linux, selfhosted, privacy, open source"
    name = "lemmy"
    label = "Lemmy"
    via = "public_api"
    caps = Capability(search=True, thread=True, feed=True)
    env_vars = ("LEMMY_INSTANCE",)
    notes = ("Public API of a Lemmy instance (default lemmy.world, change with LEMMY_INSTANCE). "
             "Search sees posts from every community that instance federates with.")

    @property
    def instance(self) -> str:
        return (self.env("LEMMY_INSTANCE") or "lemmy.world").removeprefix("https://").strip("/")

    def owns(self, url: str) -> bool:
        m = _POST_URL.match(url)
        return bool(m) and (m.group(1) in _KNOWN or m.group(1) == self.instance)

    def _api(self, host: str, action: str, path: str, params: dict):
        return self.get(action, f"https://{host}/api/v3/{path}", params=params)

    def _post(self, pv: dict) -> Item:
        p, c, comm, counts = pv.get("post", {}), pv.get("creator", {}), pv.get("community", {}), pv.get("counts", {})
        return Item(
            source=self.name, id=str(p.get("id")), url=p.get("ap_id"), author=c.get("name"),
            title=p.get("name"), text=p.get("body"), created_at=p.get("published"),
            score=counts.get("score"), reply_count=counts.get("comments"),
            extra={k: v for k, v in {"community": comm.get("name"), "link": p.get("url"),
                                      "instance": (comm.get("actor_id") or "").split("/")[2:3] and
                                      comm["actor_id"].split("/")[2]}.items() if v},
        )

    def _comment(self, cv: dict) -> Item:
        cm, c, counts = cv.get("comment", {}), cv.get("creator", {}), cv.get("counts", {})
        return Item(source=self.name, id=str(cm.get("id")), url=cm.get("ap_id"), author=c.get("name"),
                    text=cm.get("content"), created_at=cm.get("published"), score=counts.get("score"),
                    extra={"path": cm.get("path")})

    def _posts(self, action: str, path: str, params: dict, limit: int, query: dict):
        resp, bad = self._api(self.instance, action, path, params)
        if bad:
            return bad
        items = [self._post(pv) for pv in resp.json().get("posts", [])][:limit]
        return self.result(action, Status.OK if items else Status.EMPTY, items=items,
                           query={**query, "instance": self.instance})

    def search(self, query: str, limit: int = 10, sort: str = "top", **_):
        words = [w.lower() for w in query.split() if len(w) > 1]
        params = {"q": query, "type_": "Posts", "listing_type": "All",
                  "limit": min(limit * (4 if len(words) > 1 else 1), 50),
                  "sort": "New" if sort in ("recent", "new", "latest") else "TopAll"}
        r = self._posts("search", "search", params, 50, {"q": query, "sort": params["sort"]})
        if len(words) > 1 and r.items:
            # Lemmy matches any word, so "cursor pricing" returns popular posts about pricing in general;
            # keep posts that mention every word.
            r.items = [it for it in r.items if all(w in f"{it.title or ''} {it.text or ''}".lower() for w in words)]
            if not r.items:
                r.status = Status.EMPTY
        r.items = r.items[:limit]
        return r

    def feed(self, target: str = "", limit: int = 20, **_):
        params = {"sort": "Hot", "limit": min(limit, 50), "type_": "All"}
        t = (target or "").strip().lstrip("!")
        if t:
            params["community_name"] = t
        return self._posts("feed", "post/list", params, limit, {"community": t or "all"})

    def thread(self, ref: str, max_comments: int = 100, **_):
        m = _POST_URL.match(ref)
        host, pid = (m.group(1), m.group(2)) if m else (self.instance, ref.strip().removeprefix("lemmy:"))
        if not pid.isdigit():
            return self.result("thread", Status.UNSUPPORTED, note=f"not a Lemmy post: {ref}")
        resp, bad = self._api(host, "thread", "post", {"id": pid})
        if bad:
            return bad
        root = self._post(resp.json().get("post_view") or {})
        comments, page = [], 1
        while len(comments) < max_comments + 1 and page <= 10:
            resp, bad = self._api(host, "thread", "comment/list",
                                  {"post_id": pid, "sort": "Top", "type_": "All", "max_depth": 8,
                                   "limit": 50, "page": page})
            if bad:
                return self.result("thread", Status.PARTIAL, items=[root], note=f"post only; comments failed: {bad.note}")
            batch = resp.json().get("comments", [])
            comments += batch
            if len(batch) < 50:
                break
            page += 1
        items = [self._comment(cv) for cv in comments]
        items.sort(key=lambda it: (len((it.extra.get("path") or "").split(".")), -(it.score or 0)))
        nodes, kept = {"0": root}, 0
        for it in items:  # closest to the post first, so the budget never starves top-level replies
            if kept >= max_comments:
                break
            parts = (it.extra.pop("path", None) or "0").split(".")
            parent = nodes.get(parts[-2] if len(parts) > 1 else "0")
            if parent is None:
                continue
            parent.replies.append(it)
            nodes[it.id] = it
            kept += 1
        total = root.reply_count or len(items)
        truncated = kept < total
        return self.result("thread", Status.PARTIAL if truncated else Status.OK, items=[root], truncated=truncated,
                           query={"id": pid, "instance": host},
                           note=f"{total} comments; returned {kept}" if truncated else None)
